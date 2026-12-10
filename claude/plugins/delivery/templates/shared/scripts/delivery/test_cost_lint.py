#!/usr/bin/env python3
"""DL494: lint for expensive test patterns. No model, standard library only.

Rules (one output line per finding: `file:line: TC-n message`):
  TC-1  a test()/it()/t.Run(/parametrize call nested inside two or more loops (a cross product).
        Put the loop inside one test instead.
  TC-2  a time wait in a test: waitForTimeout, a setTimeout sleep, sleep(, time.Sleep, networkidle.  # test-cost: allow the docstring names the rule, it is not a wait
  TC-0  a `test-cost: allow` comment with no reason (see below).
  TC-3  a test job with no time limit: a workflow job that runs tests without timeout-minutes,
        `go test` without -timeout, a vitest config without testTimeout (best effort text checks).

  TC-4  a workflow step with a silent `|| <fallback>` that prints no `delivery-cache: fallback` marker (DL515).
        A cache or install that quietly falls back looks like a hit. Print the marker, or use `|| exit`.
  TC-5  an upload-artifact name that no download-artifact step in any workflow fetches (DL515).

Files come from `.delivery/config.json` stack.test_globs and stack.e2e_spec_globs when present, else
*.spec.ts, *.test.ts, *_test.go and test_*.py under the root. Workflow files (.github/workflows) and
vitest configs are read for TC-3. A file that cannot be read is skipped with a NOTE line.
Allow comment (DL498): `test-cost: allow <reason>` in any comment style (#, //, /* */) on a line, or on the
line above it, exempts that line from every rule. The reason must not be empty, else the lint reports
`TC-0 allow comment without a reason` and the line is not exempt.

Config key `test_cost.lint`: "strict" (default, DL498), "warn" or "off".

Baseline (DL545). The installer writes `scripts/delivery/test-cost-baseline.json` once, when it brings the lint into
a project that already has findings: {"schema": 1, "date", "plugin_version", "findings": [{"file", "rule",
"fingerprint"}]}. The fingerprint is the first 16 hex of the sha256 of the offending line's text with runs of white
space made one space, so it does not depend on line numbers. A finding that matches an entry (file, rule and
fingerprint; each entry covers one finding) is covered: it prints in one NOTE count line and never fails. A finding
on a line the change touched loses its cover. The changed lines come from `git diff -U0` against the merge base of
--base REF (or of origin/$GITHUB_BASE_REF), else against HEAD, and include uncommitted edits. Only the installer
adds entries. A full run names the entries that match nothing as removable; --prune-baseline drops them (the
installer's update does too), so the baseline only shrinks.

  test_cost_lint.py [--root DIR] [--strict] [--file PATH ...] [--base REF] [--prune-baseline]

--file lints only the given test files (used by the write-time hook); a path that is not a test file is ignored.
Exit 1 on any finding the baseline does not cover when strict (the default, or --strict); in warn mode findings
print and exit is 0.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_PATTERNS = ("*.spec.ts", "*.test.ts", "*_test.go", "test_*.py")
SKIP_DIRS = {".git", "node_modules", "vendor", ".venv", "venv", "__pycache__", "dist", "build", "_site"}

TEST_CALL = re.compile(r"(?<![\w.])(?:test|it)(?:\.\w+)?\s*\(|\bt\.Run\(|\bparametrize\(")
LOOP = re.compile(r"^\s*(?:for\b|.*\.forEach\()")
COMMENT = re.compile(r"^\s*(?://|#|\*|/\*)")
WAIT_FIX = "wait on the page's ready signal or a condition, never on time or networkidle"  # test-cost: allow the hint text names the pattern, it is not a wait
WAITS = (
    (re.compile(r"\bwaitForTimeout\s*\("), "waitForTimeout is a fixed wait; " + WAIT_FIX),
    (re.compile(r"setTimeout\s*\(", re.I), "setTimeout sleep; " + WAIT_FIX),
    (re.compile(r"(?<![\w])(?:time\.)?[sS]leep\s*\("), "sleep in a test; " + WAIT_FIX),
    (re.compile(r"networkidle"), "networkidle waits for a quiet network; " + WAIT_FIX),  # test-cost: allow the pattern string that detects the wait, it is not a wait
)
ALLOW = re.compile(r"test-cost:\s*allow\b(.*)", re.I)
TEST_RUN = re.compile(r"\b(?:npm (?:run )?test|pnpm (?:run )?test|yarn test|go test|pytest|vitest|playwright test|"
                      r"cypress run|cargo test|dotnet test|jest)\b")


def read(path, notes, root):
    try:
        return Path(path).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError, ValueError) as e:
        notes.append("NOTE %s: skipped, cannot read (%s)" % (rel_of(root, Path(path)), type(e).__name__))
        return None


def indent(line):
    return len(line) - len(line.lstrip())


def apply_allow(rel, lines, findings):
    """Drop findings on a line that has a `test-cost: allow <reason>` comment, or whose line above has one.
    An allow with no reason exempts nothing and is reported as TC-0."""
    ok, bad = set(), []
    for i, line in enumerate(lines):
        m = ALLOW.search(line)
        if not m:
            continue
        reason = re.sub(r"(\*/|-->)\s*$", "", m.group(1)).strip(" :-")
        if reason:
            ok.update((i + 1, i + 2))
        else:
            bad.append("%s:%d: TC-0 allow comment without a reason; write `test-cost: allow <reason>`" % (rel, i + 1))
    kept = []
    for f in findings:
        m = re.match(r"[^:]*:(\d+):", f[len(rel):] if f.startswith(rel) else f)
        if m and int(m.group(1)) in ok:
            continue
        kept.append(f)
    return kept + bad


def check_loops(rel, lines):
    out = []
    for i, line in enumerate(lines):
        if COMMENT.match(line) or not TEST_CALL.search(line):
            continue
        floor, loops = indent(line), 0
        for j in range(i - 1, -1, -1):
            prev = lines[j]
            if not prev.strip() or indent(prev) >= floor:
                continue
            floor = indent(prev)
            if LOOP.match(prev) and not COMMENT.match(prev):
                loops += 1
        if loops >= 2:
            out.append("%s:%d: TC-1 test call inside %d nested loops (cross product); put the loop inside one test"
                       % (rel, i + 1, loops))
    return out


def check_waits(rel, lines):
    out = []
    for i, line in enumerate(lines):
        if COMMENT.match(line):
            continue
        for rx, msg in WAITS:
            if rx.search(line):
                out.append("%s:%d: TC-2 %s" % (rel, i + 1, msg))
                break
    return out


def check_limits(rel, lines):
    out = []
    name = Path(rel).name
    if re.match(r"vitest\.(?:config|workspace)\.\w+$", name) and not any("testTimeout" in l for l in lines):
        out.append("%s:1: TC-3 vitest config without testTimeout; add `test: { testTimeout: 30000 }` (key testTimeout)" % rel)
    for i, line in enumerate(lines):
        if COMMENT.match(line):
            continue
        if re.search(r"\bgo test\b", line) and "-timeout" not in line:
            out.append("%s:%d: TC-3 go test without -timeout; add the flag `-timeout 10m`" % (rel, i + 1))
    if ".github/workflows/" in rel.replace("\\", "/"):
        out.extend(check_jobs(rel, lines))
    return out


def check_jobs(rel, lines):
    out, jobs, in_jobs = [], [], False
    for i, line in enumerate(lines):
        if re.match(r"^jobs:\s*$", line):
            in_jobs = True
        elif in_jobs and re.match(r"^\S", line) and line.strip():
            in_jobs = False
        elif in_jobs and re.match(r"^  [\w-]+:\s*$", line):
            jobs.append(i)
    for n, start in enumerate(jobs):
        end = jobs[n + 1] if n + 1 < len(jobs) else len(lines)
        body = [l for l in lines[start + 1:end] if not COMMENT.match(l)]
        text = "\n".join(body)
        if TEST_RUN.search(text) and "timeout-minutes" not in text:
            out.append("%s:%d: TC-3 job %s runs tests without timeout-minutes; add `timeout-minutes: 15` to the job"
                       % (rel, start + 1, lines[start].strip().rstrip(":")))
    return out


FALLBACK_MARKER = "delivery-cache: fallback"
FALLBACK = re.compile(r"\|\|\s*(?!exit\b|return\b|\(?\s*exit\b|\{\s*(?:echo|printf)[^}]*exit)(\S)")
DASH = re.compile(r"^(\s*)-\s+\S")


def _step_bounds(lines, i):
    """Line range [start, end) of the workflow step that holds line i (text based, no YAML parser)."""
    start, ind = 0, indent(lines[i])
    for j in range(i, -1, -1):
        m = DASH.match(lines[j])
        if m and (len(m.group(1)) < ind or (j == i and len(m.group(1)) == ind)):
            start, ind = j, len(m.group(1))
            break
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if lines[j].strip() and indent(lines[j]) <= ind:
            end = j
            break
    return start, end


def check_fallbacks(rel, lines):
    """TC-4: a `|| <fallback>` on a run line, in a step that never prints the fallback marker."""
    out, in_run, key = [], False, 0
    for i, line in enumerate(lines):
        st = line.strip()
        m = re.match(r"^(\s*)(?:-\s+)?run:\s*(.*)$", line)
        if m:
            in_run, key = True, len(m.group(1)) + (2 if st.startswith("-") else 0)
            text = m.group(2)
        elif in_run and (not st or indent(line) > key):
            text = line
        else:
            in_run, text = False, ""
        if not in_run or not text.strip() or text.strip().startswith("#"):
            continue
        code = re.sub(r"\$\{\{.*?\}\}", "", text.split(" #", 1)[0])
        if not FALLBACK.search(code):
            continue
        a, b = _step_bounds(lines, i)
        if FALLBACK_MARKER not in "\n".join(lines[a:b]):
            out.append("%s:%d: TC-4 silent `||` fallback; print `%s` in this step (echo \"::warning::%s\") so a miss is counted"
                       % (rel, i + 1, FALLBACK_MARKER, FALLBACK_MARKER))
    return out


def artifact_names(lines, action):
    """(line_no, name or None) for each `uses: actions/<action>` step; None means no name (all artifacts)."""
    out = []
    for i, line in enumerate(lines):
        if not re.search(r"uses:\s*actions/%s@" % action, line):
            continue
        key = indent(line) + (2 if line.lstrip().startswith("-") else 0)
        a, b = _step_bounds(lines, i)
        name = None
        for ln in lines[a:b]:
            m = re.match(r"^\s*(name|pattern):\s*[\"']?([^\"'#]+?)[\"']?\s*(?:#.*)?$", ln)
            if m and indent(ln) > key:
                name = "*" if m.group(1) == "pattern" else m.group(2).strip()
        out.append((i + 1, name))
    return out


def check_orphan_uploads(texts):
    """TC-5 over {rel: lines}: an upload whose name no download takes. A download without a name takes all."""
    ups, downs = [], []
    for rel, lines in texts.items():
        ups += [(rel, n, name) for n, name in artifact_names(lines, "upload-artifact")]
        downs += [name for _n, name in artifact_names(lines, "download-artifact")]
    if any(d is None or d == "*" for d in downs):
        return []
    out = []
    for rel, n, name in ups:
        if not name:
            continue
        stem = name.split("${{", 1)[0]
        if not any((d.split("${{", 1)[0] and (stem.startswith(d.split("${{", 1)[0]) or d.split("${{", 1)[0].startswith(stem)))
                   or d == name for d in downs):
            out.append("%s:%d: TC-5 artifact `%s` is uploaded but no job downloads it; add a download-artifact step or drop the upload"
                       % (rel, n, name))
    return out


def load_config(root):
    try:
        data = json.loads((root / ".delivery" / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def walk(root, patterns):
    found = set()
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS]
        for f in files:
            if any(Path(f).match(p) for p in patterns):
                found.add(Path(d) / f)
    return found


def test_files(root, cfg):
    stack = cfg.get("stack") if isinstance(cfg.get("stack"), dict) else {}
    globs = [g for k in ("test_globs", "e2e_spec_globs") for g in (stack.get(k) or []) if isinstance(g, str) and g.strip()]
    if not globs:
        return walk(root, DEFAULT_PATTERNS)
    found = set()
    for g in globs:
        try:
            found.update(p for p in root.glob(g) if p.is_file())
        except (OSError, ValueError, NotImplementedError):
            continue
    return found


def config_files(root):
    found = {p for p in (root / ".github" / "workflows").glob("*.y*ml")} if (root / ".github" / "workflows").is_dir() else set()
    found |= walk(root, ("vitest.config.*", "vitest.workspace.*"))
    return found


def rel_of(root, p):
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return p.as_posix()


BASELINE = "scripts/delivery/test-cost-baseline.json"
FINDING = re.compile(r"^(.*?):(\d+): (TC-\d+) ")
HUNK = re.compile(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@")


def fingerprint(text):
    """DL545: a stable key for the offending line, independent of its line number and indentation."""
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()[:16]


def keyed(findings, texts):
    """[(finding line, (file, rule, fingerprint), line number)] for each finding the baseline can key."""
    out = []
    for f in findings:
        m = FINDING.match(f)
        if not m:
            out.append((f, None, 0))
            continue
        rel, n, rule = m.group(1), int(m.group(2)), m.group(3)
        lines = texts.get(rel) or []
        text = lines[n - 1] if 0 < n <= len(lines) else ""
        out.append((f, (rel, rule, fingerprint(text)), n))
    return out


def load_baseline(root):
    """The baseline dict, or None when there is none or it cannot be read."""
    try:
        data = json.loads((root / BASELINE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("findings"), list):
        return None
    data["findings"] = [e for e in data["findings"] if isinstance(e, dict)
                        and all(isinstance(e.get(k), str) for k in ("file", "rule", "fingerprint"))]
    return data


def write_baseline(root, entries, version="", date=None):
    data = {"schema": 1, "date": date or datetime.date.today().isoformat(), "plugin_version": version,
            "note": "Test cost findings that existed when the delivery installer brought in test_cost_lint.py (DL545). "
                    "Strict mode does not fail on them until their line changes. Only the installer adds entries; "
                    "fixed ones are dropped.",
            "findings": sorted(entries, key=lambda e: (e["file"], e["rule"], e["fingerprint"]))}
    path = root / BASELINE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    return data


def _git(root, args):
    try:
        p = subprocess.run(["git", "-C", str(root)] + args, capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.decode("utf-8", "replace") if p.returncode == 0 else None


def changed_lines(root, base=None):
    """{rel: set of new-side line numbers} the change touched: committed since the merge base of `base` (or of
    origin/$GITHUB_BASE_REF) plus uncommitted edits; with no base, uncommitted edits against HEAD. None when git
    cannot say (then every baseline entry keeps its cover)."""
    from_env = False
    if not base and os.environ.get("GITHUB_BASE_REF"):
        base, from_env = "origin/" + os.environ["GITHUB_BASE_REF"], True
    ref = "HEAD"
    if base:
        mb = _git(root, ["merge-base", base, "HEAD"])
        # A base taken from the CI environment that this checkout cannot resolve falls back to HEAD.
        ref = mb.strip() if mb and mb.strip() else ("HEAD" if from_env else base)
    out = _git(root, ["diff", "-U0", "--no-color", "--no-ext-diff", "--relative", ref, "--"])
    if out is None:
        return None
    found, cur = {}, None
    for line in out.splitlines():
        if line.startswith("+++ "):
            cur = line[6:] if line.startswith("+++ b/") else None
            continue
        m = HUNK.match(line)
        if m and cur:
            start, count = int(m.group(1)), int(m.group(2) if m.group(2) is not None else 1)
            found.setdefault(cur, set()).update(range(start, start + count))
    return found


def apply_baseline(keys, baseline, changed):
    """Split keyed findings into (new, covered count, stale entries). An entry covers one matching finding that is
    not on a changed line."""
    pool = {}
    for e in baseline["findings"]:
        k = (e["file"], e["rule"], e["fingerprint"])
        pool[k] = pool.get(k, 0) + 1
    seen = dict.fromkeys(pool, 0)
    new, covered = [], 0
    for f, k, n in keys:
        if k is not None and k in seen:
            seen[k] += 1
        touched = changed is not None and n in changed.get(k[0] if k else "", ())
        if k is not None and pool.get(k, 0) > 0 and not touched:
            pool[k] -= 1
            covered += 1
            continue
        new.append(f)
    stale = []
    for e in baseline["findings"]:
        k = (e["file"], e["rule"], e["fingerprint"])
        if seen.get(k, 0) > 0:
            seen[k] -= 1
        else:
            stale.append(e)
    return new, covered, stale


def collect(root, cfg, files=None):
    """(notes, findings, texts) over the project, or over `files` only (then no workflow checks)."""
    notes, findings, texts = [], [], {}
    chosen = test_files(root, cfg)
    if files:
        want = {Path(f).resolve() for f in files}
        chosen = {p for p in chosen if p.resolve() in want}
    for p in sorted(chosen):
        lines = read(p, notes, root)
        if lines is None:
            continue
        rel = rel_of(root, p)
        texts[rel] = lines
        findings += apply_allow(rel, lines, check_loops(rel, lines) + check_waits(rel, lines))
    flows = {}
    for p in sorted([] if files else config_files(root)):
        lines = read(p, notes, root)
        if lines is not None:
            rel = rel_of(root, p)
            texts[rel] = lines
            checks = check_limits(rel, lines)
            if p.suffix in (".yml", ".yaml"):
                flows[rel] = lines
                checks = checks + check_fallbacks(rel, lines)
            findings += apply_allow(rel, lines, checks)
    orphans = check_orphan_uploads(flows)
    for rel, lines in flows.items():
        findings += [f for f in apply_allow(rel, lines, [o for o in orphans if o.startswith(rel + ":")]) if "TC-0" not in f]
    return notes, findings, texts


def baseline_entries(root):
    """DL545, for the installer: every current finding as a baseline entry (file, rule, fingerprint)."""
    _notes, findings, texts = collect(root, load_config(root))
    return [{"file": k[0], "rule": k[1], "fingerprint": k[2]} for _f, k, _n in keyed(findings, texts) if k]


def prune_baseline(root):
    """DL545: drop the entries no current finding matches. Returns (kept, dropped) counts, or None with no baseline.
    Never adds an entry."""
    baseline = load_baseline(root)
    if baseline is None:
        return None
    _notes, findings, texts = collect(root, load_config(root))
    _new, _cov, stale = apply_baseline(keyed(findings, texts), baseline, None)
    if stale:
        drop = list(stale)
        kept = []
        for e in baseline["findings"]:
            if e in drop:
                drop.remove(e)
            else:
                kept.append(e)
        write_baseline(root, kept, baseline.get("plugin_version", ""), baseline.get("date"))
        return len(kept), len(stale)
    return len(baseline["findings"]), 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--file", action="append", default=[], help="lint only this test file (repeatable)")
    ap.add_argument("--base", default=None, help="the base ref; lines changed since its merge base lose baseline cover")
    ap.add_argument("--prune-baseline", action="store_true", help="drop baseline entries that match no finding")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    if a.prune_baseline:
        res = prune_baseline(root)
        print("test-cost baseline: none" if res is None else
              "test-cost baseline: %d kept, %d removed in %s" % (res[0], res[1], BASELINE))
        return 0
    cfg = load_config(root)
    tc = cfg.get("test_cost") if isinstance(cfg.get("test_cost"), dict) else {}
    mode = tc.get("lint", "strict")
    if mode == "off":
        return 0
    strict = a.strict or mode == "strict"
    notes, findings, texts = collect(root, cfg, a.file)
    baseline = load_baseline(root)
    if baseline is not None:
        changed = changed_lines(root, a.base) if findings else {}
        findings, covered, stale = apply_baseline(keyed(findings, texts), baseline, changed)
        if a.file:
            stale = []
        if covered:
            notes.append("NOTE test-cost baseline: %d existing finding(s) covered by %s (%s); strict applies to new "
                         "and changed lines" % (covered, BASELINE, baseline.get("date", "")))
        if stale:
            notes.append("NOTE test-cost baseline: %d entr%s match no finding and can be removed: "
                         "python3 scripts/delivery/test_cost_lint.py --prune-baseline"
                         % (len(stale), "y" if len(stale) == 1 else "ies"))
    for line in notes + findings:
        print(line)
    return 1 if strict and findings else 0


if __name__ == "__main__":
    sys.exit(main())
