#!/usr/bin/env python3
"""DL494: lint for expensive test patterns. No model, standard library only.

Rules (one output line per finding: `file:line: TC-n message`):
  TC-1  a test()/it()/t.Run(/parametrize call nested inside two or more loops (a cross product).
        Put the loop inside one test instead.
  TC-2  a time wait in a test: waitForTimeout, a setTimeout sleep, sleep(, time.Sleep, networkidle.  # test-cost: allow the docstring names the rule, it is not a wait
  TC-0  a `test-cost: allow` comment with no reason (see below).
  TC-3  a test job with no time limit: a workflow job that runs tests without timeout-minutes,
        `go test` without -timeout, a vitest config without testTimeout (best effort text checks).

Files come from `.delivery/config.json` stack.test_globs and stack.e2e_spec_globs when present, else
*.spec.ts, *.test.ts, *_test.go and test_*.py under the root. Workflow files (.github/workflows) and
vitest configs are read for TC-3. A file that cannot be read is skipped with a NOTE line.
Allow comment (DL498): `test-cost: allow <reason>` in any comment style (#, //, /* */) on a line, or on the
line above it, exempts that line from every rule. The reason must not be empty, else the lint reports
`TC-0 allow comment without a reason` and the line is not exempt.

Config key `test_cost.lint`: "strict" (default, DL498), "warn" or "off".

  test_cost_lint.py [--root DIR] [--strict] [--file PATH ...]

--file lints only the given test files (used by the write-time hook); a path that is not a test file is ignored.
Exit 1 on any finding when strict (the default, or --strict); in warn mode findings print and exit is 0.
"""
import argparse
import json
import os
import re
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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--file", action="append", default=[], help="lint only this test file (repeatable)")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    cfg = load_config(root)
    tc = cfg.get("test_cost") if isinstance(cfg.get("test_cost"), dict) else {}
    mode = tc.get("lint", "strict")
    if mode == "off":
        return 0
    strict = a.strict or mode == "strict"
    notes, findings = [], []
    chosen = test_files(root, cfg)
    if a.file:
        want = {Path(f).resolve() for f in a.file}
        chosen = {p for p in chosen if p.resolve() in want}
    for p in sorted(chosen):
        lines = read(p, notes, root)
        if lines is None:
            continue
        rel = rel_of(root, p)
        findings += apply_allow(rel, lines, check_loops(rel, lines) + check_waits(rel, lines))
    for p in sorted([] if a.file else config_files(root)):
        lines = read(p, notes, root)
        if lines is not None:
            rel = rel_of(root, p)
            findings += apply_allow(rel, lines, check_limits(rel, lines))
    for line in notes + findings:
        print(line)
    return 1 if strict and findings else 0


if __name__ == "__main__":
    sys.exit(main())
