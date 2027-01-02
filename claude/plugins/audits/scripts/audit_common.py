#!/usr/bin/env python3
"""Shared parts of the audit collectors (DL593).

The security audit uses these now. The performance and compliance audits can reuse
them later. Nothing here knows about security.

What is here: a file walk with fixed limits, one compact finding format with stable
IDs, secret redaction, a bounded deterministic text output, a scanner runner that
reports every scanner as ran, not installed, failed, n/a or skipped (never as clean),
a baseline file, a ratchet rules file, and a scope picker.

Read-only except `write_audit_file`, which writes only inside <root>/.audit/.
No network. Python 3.11+, standard library only.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path



def use_utf8_output():
    """DL612: on Windows a piped stdout is cp1252, and non-Latin text in a finding would crash the print.

    Every audit script imports this module, so this is the one place that fixes it."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


use_utf8_output()

SCHEMA = 1
AUDIT_DIR = ".audit"
SEVS = ("P0", "P1", "P2", "P3")
SKIP_DIRS = {".git", "node_modules", "target", "dist", "build", "vendor", ".venv", "venv",
             "bin", "obj", ".next", ".turbo", "__pycache__", "coverage", "out",
             "fixtures", "testdata", AUDIT_DIR, ".delivery"}
SKIP_FILES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "Cargo.lock", "go.sum",
              "poetry.lock", "uv.lock", "composer.lock"}
MAX_FILE = 300_000
MAX_FILES = 5000
MAX_LINE = 400
SNIPPET_MAX = 160
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e"}
STATUSES = ("confirmed", "dismissed")
ASSET_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff", ".woff2")

# Secret values are cut out of every snippet before it is hashed or printed.
_KEYWORDS = r"(?:password|passwd|pwd|secret|api[_-]?key|access[_-]?key|auth[_-]?token|access[_-]?token|token|private[_-]?key|credential)"
_REDACTIONS = [
    (re.compile(r"\b(AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36,}|xox[baprs]-[A-Za-z0-9-]{10,}"
                r"|sk_live_[A-Za-z0-9]{16,}|AIza[0-9A-Za-z_-]{35})\b"), None),
    (re.compile(r"(?i)(\b\w*" + _KEYWORDS + r"\w*[\"']?\s*[:=]\s*[\"'])([^\"']{4,})([\"'])"), 2),
    (re.compile(r"(://[^/\s:@]+:)([^/\s@]+)(@)"), 2),
    (re.compile(r"(?i)(bearer\s+)([A-Za-z0-9._~+/=-]{12,})()"), 2),
]
_LONG = re.compile(r"[A-Za-z0-9+/=_\-]{20,}")


def _mask(v: str) -> str:
    return f"<redacted:{len(v)}>"


def redact(text: str, sweep: bool = False) -> str:
    """Replace secret values with <redacted:LEN>. `sweep` also masks every long token
    (used for lines a scanner flagged, where our patterns may not know the format)."""
    for rx, grp in _REDACTIONS:
        if grp is None:
            text = rx.sub(lambda m: _mask(m.group(0)), text)
        else:
            text = rx.sub(lambda m, g=grp: m.group(1) + _mask(m.group(g)) + m.group(3), text)
    if sweep:
        text = _LONG.sub(lambda m: _mask(m.group(0)), text)
    return text


def norm(s: str) -> str:
    return " ".join(s.split())


def snippet_of(line: str, sweep: bool = False) -> str:
    s = norm(redact(line[:MAX_LINE], sweep))
    return s if len(s) <= SNIPPET_MAX else s[:SNIPPET_MAX - 1] + "…"


def finding_id(rule: str, file: str, snippet: str) -> str:
    """Stable ID: rule, file and snippet hash. No line number, so moving code keeps it."""
    h = hashlib.sha256(f"{rule}\0{file}\0{norm(snippet)}".encode("utf-8")).hexdigest()[:10]
    return f"{rule}-{h}"


def make_finding(rule, src, sev, file, snippet, msg="", ref="", line=0):
    return {"id": finding_id(rule, file, snippet), "rule": rule, "src": src, "sev": sev,
            "file": file, "line": line, "snippet": snippet, "msg": msg, "ref": ref, "n": 1}


def sort_key(f):
    return (SEVS.index(f["sev"]) if f["sev"] in SEVS else 9, f["rule"], f["file"], f["id"])


def dedupe(findings):
    """Same ID twice (same snippet repeated in a file): keep one, count it in `n`."""
    out = {}
    for f in findings:
        if f["id"] in out:
            out[f["id"]]["n"] += f.get("n", 1)
        else:
            out[f["id"]] = dict(f)
    return sorted(out.values(), key=sort_key)


def fold_repeats(findings):
    """One finding for the same rule and the same snippet in many files (DL625), for example one
    generated line copied into eight folders. The first one stays, with `n` the total and `files`
    the number of files; `covers` keeps every ID and file so `baseline` can cover them all."""
    groups, order = {}, []
    for f in findings:
        k = (f["rule"], norm(f["snippet"]))
        if k not in groups:
            groups[k] = []
            order.append(k)
        groups[k].append(f)
    out = []
    for k in order:
        g = groups[k]
        if len(g) == 1:
            out.append(g[0])
            continue
        first = dict(g[0])
        first["n"] = sum(x.get("n", 1) for x in g)
        first["files"] = len({x["file"] for x in g})
        first["covers"] = [{"id": x["id"], "file": x["file"]} for x in g][:200]
        out.append(first)
    return out


FILE_SCANNERS = ("gitleaks", "semgrep", "opengrep", "zizmor", "actionlint")


def keep_scanned_files(findings, files):
    """Drop the findings of file scanners (gitleaks reads every file on disk) whose path is not in
    the list the rules read, so ignored and generated files cannot raise a P0 (DL625).
    Returns (kept, dropped_outside, moved_to_tests). Dependency findings (lock files) stay."""
    allowed = set(files)
    kept, outside, in_tests = [], 0, 0
    for f in findings:
        if f["src"] in FILE_SCANNERS:
            if f["file"] not in allowed:
                outside += 1
                continue
            if is_test_path(f["file"]):
                in_tests += 1
                continue
        kept.append(f)
    return kept, outside, in_tests


# ---------- files ----------

def is_test_path(rel: str) -> bool:
    parts = rel.split("/")
    name = parts[-1]
    return (any(p in TEST_DIRS for p in parts[:-1]) or ".test." in name or ".spec." in name
            or name.startswith("test_") or name.endswith(("_test.go", "_test.py", "Tests.cs")))


def git_files(root: Path):
    """Sorted paths (relative to root) that git tracks or would track: tracked plus untracked
    that are not ignored. None when root is not in a git work tree or git is missing (DL625)."""
    try:
        r = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                           capture_output=True, timeout=60, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    return sorted({p for p in r.stdout.decode("utf-8", errors="replace").split("\0") if p})


def _skip_name(fn, assets):
    return fn in SKIP_FILES or fn.endswith((".min.js", ".map", ".pdf", ".zip", ".gz", ".lock")) or \
        (not assets and fn.endswith(ASSET_SUFFIXES))


def walk_files(root: Path, max_files: int | None = None, assets: bool = False, use_git: bool = True):
    """Sorted relative paths of scannable text files, plus counts of what was skipped.
    In a git work tree the list is `git ls-files --cached --others --exclude-standard`: ignored and
    generated files are never read (DL625). Outside git, or with use_git=False, it is a directory walk.
    `skipped["limit"]` counts files left out by the cap (`max_files`, default MAX_FILES).
    A caller must say so when it is not zero: what it reports then rests on part of the repository."""
    cap = MAX_FILES if max_files is None else max_files
    # assets=True also lists images and fonts (for a size check); read_text skips them as binary.
    files, skipped = [], {"big": 0, "binary": 0, "limit": 0}
    tracked = git_files(root) if use_git else None

    def add(rel):
        fn = rel.rsplit("/", 1)[-1]
        if _skip_name(fn, assets):
            return
        p = root / rel
        try:
            if p.is_symlink() or not p.is_file():
                return
            if p.stat().st_size > MAX_FILE and not (assets and fn.endswith(ASSET_SUFFIXES)):
                skipped["big"] += 1
                return
        except OSError:
            return
        if len(files) >= cap:
            skipped["limit"] += 1
            return
        files.append(rel)

    if tracked is not None:
        for rel in tracked:
            rel = rel.replace("\\", "/")
            if any(part in SKIP_DIRS for part in rel.split("/")[:-1]):
                continue
            add(rel)
        return files, skipped
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS)
        for fn in sorted(fns):
            add((Path(dp) / fn).relative_to(root).as_posix())
    return files, skipped


def read_text(root: Path, rel: str):
    try:
        b = (root / rel).read_bytes()
    except OSError:
        return None
    if b"\0" in b[:4096]:
        return None
    return b.decode("utf-8", errors="replace")


# ---------- scanners ----------

def run_cmd(cmd, cwd, timeout):
    """(returncode, stdout, stderr). Never raises. Stdin is closed."""
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, errors="replace",
                           timeout=timeout, stdin=subprocess.DEVNULL)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return -1, "", f"timed out after {timeout}s"
    except OSError as e:
        return -1, "", str(e)


MANAGED_TOOLS = ("gitleaks", "zizmor", "actionlint", "osv-scanner")


def managed_tools_dir(env=None, home=None) -> Path:
    """The per-user folder `audit_tools.py install` writes to (DL626). LUISMC_AUDIT_TOOLS changes it."""
    env = os.environ if env is None else env
    if env.get("LUISMC_AUDIT_TOOLS"):
        return Path(env["LUISMC_AUDIT_TOOLS"])
    return (Path(home) if home else Path.home()) / ".luismc-audits" / "bin"


def tool_dirs(name: str, env=None, home=None):
    """Folders where a tool is often installed but not on PATH (a shell that did not read the
    profile, a Windows service or IDE). Cargo tools: CARGO_HOME/bin and ~/.cargo/bin. Go tools:
    GOBIN, each GOPATH entry's bin and ~/go/bin."""
    env = os.environ if env is None else env
    home = Path(home) if home else Path.home()
    out = []
    if name in MANAGED_TOOLS:
        out.append(managed_tools_dir(env, home))
    if name == "cargo" or name.startswith("cargo-") or name in ("rustc", "rustup"):
        if env.get("CARGO_HOME"):
            out.append(Path(env["CARGO_HOME"]) / "bin")
        out.append(home / ".cargo" / "bin")
    if name in ("go", "gofmt", "deadcode", "govulncheck", "staticcheck"):
        if env.get("GOBIN"):
            out.append(Path(env["GOBIN"]))
        for g in (env.get("GOPATH") or "").split(os.pathsep):
            if g:
                out.append(Path(g) / "bin")
        out.append(home / "go" / "bin")
        if name in ("go", "gofmt"):
            out += [Path("/usr/local/go/bin"), Path("C:/Program Files/Go/bin")]
    return out


def find_tool(name: str):
    """Path of a program: on PATH first, then the usual install folders. None if not found."""
    found = shutil.which(name)
    if found:
        return found
    for d in tool_dirs(name):
        try:
            found = shutil.which(name, path=str(d))
        except OSError:
            found = None
        if found:
            return found
    return None


class Scanner:
    """name: shown in the report. need: program that must be on PATH.
    applies(root) -> None, or the reason it does not apply. cmd(root) -> argv.
    parse(stdout, root) -> findings, raises ValueError on output it cannot read.
    net: what it contacts, or "" for nothing. empty_ok: empty output with exit 0 is a
    valid "nothing found" (only for scanners that print nothing then)."""

    def __init__(self, name, need, applies, cmd, parse, net="", empty_ok=False):
        self.name, self.need, self.applies, self.cmd = name, need, applies, cmd
        self.parse, self.net, self.empty_ok = parse, net, empty_ok


def run_scanners(root, scanners, *, offline=False, disabled=False, timeout=120,
                 runner=run_cmd, which=find_tool):
    """Returns (findings, statuses). A scanner that did not run is never counted as clean."""
    findings, statuses = [], []
    for sc in scanners:
        st = {"name": sc.name, "state": "", "detail": "", "net": sc.net}
        statuses.append(st)
        why = sc.applies(root)
        if why:
            st.update(state="n/a", detail=why)
        elif disabled:
            st.update(state="not run", detail="--no-scanners")
        elif offline and sc.net:
            st.update(state="not run", detail="--offline, it contacts a network")
        elif not which(sc.need):
            st.update(state="not run", detail=f"{sc.need} is not installed")
        else:
            rc, out, err = runner(_with_path(sc.cmd(root), sc.need, which(sc.need)), str(root), timeout)
            try:
                if not out.strip():
                    if rc == 0 and sc.empty_ok:
                        res = []
                    else:
                        raise ValueError((err.strip().splitlines() or [f"no output, exit {rc}"])[0][:120])
                else:
                    res = sc.parse(out, root)
                st.update(state="ran", detail=f"exit {rc}, {len(res)} finding(s)")
                findings.extend(res)
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                st.update(state="failed", detail=str(e)[:120] or "unreadable output")
    return findings, statuses


def _with_path(cmd, need, found):
    """Use the full path when the tool was found off PATH. Leading `@...` markers stay first."""
    if not isinstance(found, str) or os.sep not in found and "/" not in found:
        return cmd
    cmd = list(cmd)
    for i, a in enumerate(cmd):
        if not a.startswith("@"):
            if a == need:
                cmd[i] = found
            break
    return cmd


def jloads(text):
    try:
        return json.loads(text)
    except ValueError as e:
        raise ValueError(f"not JSON: {str(e)[:60]}")


def jlines(text):
    """A stream of JSON values, one per line, or concatenated objects."""
    dec, i, out = json.JSONDecoder(), 0, []
    text = text.strip()
    while i < len(text):
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            break
        try:
            v, i = dec.raw_decode(text, i)
        except ValueError as e:
            raise ValueError(f"not JSON: {str(e)[:60]}")
        out.append(v)
    return out


# ---------- audit files in the audited project ----------

def audit_path(root: Path, audit: str, kind: str) -> Path:
    return root / AUDIT_DIR / f"{audit}-{kind}.json"


def load_audit_file(path: Path):
    """(data, problem). A missing file is not a problem."""
    if not path.exists():
        return None, ""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            raise ValueError("top level is not an object")
        return d, ""
    except (OSError, ValueError) as e:
        return None, f"{path.name}: {str(e)[:80]}"


def write_audit_file(root: Path, audit: str, kind: str, data: dict) -> Path:
    """The only write in this module. Sorted keys, so a diff shows only the change."""
    p = audit_path(root, audit, kind)
    if p.resolve().parent != (root / AUDIT_DIR).resolve():
        raise ValueError("refusing to write outside .audit/")
    p.parent.mkdir(exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".tmp-")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    os.replace(tmp, p)
    return p


def load_baseline(root: Path, audit: str):
    """(entries by id, problems). An entry needs id, a status and a reason."""
    d, prob = load_audit_file(audit_path(root, audit, "baseline"))
    entries, problems = {}, [prob] if prob else []
    for e in (d or {}).get("reviewed", []):
        if not isinstance(e, dict) or not e.get("id"):
            problems.append("baseline entry without id")
        elif e.get("status") not in STATUSES:
            problems.append(f"{e['id']}: status must be one of {', '.join(STATUSES)}")
        elif not str(e.get("reason", "")).strip():
            problems.append(f"{e['id']}: no reason, so it hides nothing")
        else:
            entries[e["id"]] = e
    return entries, problems


def apply_baseline(findings, entries):
    """New or changed findings only. A finding is `changed` when its severity moved, or
    when its ID is new but an entry with the same rule and file no longer matches."""
    present = {f["id"] for f in findings}
    stale = sorted(i for i in entries if i not in present)
    stale_rf = {(entries[i].get("rule"), entries[i].get("file")) for i in stale}
    shown, known = [], {"confirmed": 0, "dismissed": 0}
    for f in findings:
        e = entries.get(f["id"])
        if e is None:
            if (f["rule"], f["file"]) in stale_rf:
                f = dict(f, tag="changed")
            shown.append(f)
        elif e.get("sev") and e["sev"] != f["sev"]:
            shown.append(dict(f, tag="changed"))
        else:
            known[e["status"]] += 1
    return shown, known, stale


def last_scan_path(audit: str, root: Path) -> Path:
    """Where a collector saves its full last result, in the temp folder."""
    return Path(tempfile.gettempdir()) / f"{audit}-audit-{root.name}.json"


def baseline_cmd(audit, root, *, ids, status, reason, yes, json_path=None):
    """The `baseline` command shared by the collectors. Returns an exit code.
    Writes .audit/<audit>-baseline.json only with yes=True."""
    src = Path(json_path) if json_path else last_scan_path(audit, root)
    try:
        last = {f["id"]: f for f in json.loads(src.read_text(encoding="utf-8"))["findings"]}
    except (OSError, ValueError, KeyError):
        print(f"cannot read the last scan at {src}: run scan first", file=sys.stderr)
        return 2
    if not reason.strip():
        print("a reason is required", file=sys.stderr)
        return 2
    ids = [i for i in ids.split(",") if i]
    missing = [i for i in ids if i not in last]
    if missing:
        print("not in the last scan: " + ", ".join(missing), file=sys.stderr)
        return 2
    if not yes:
        print(f"dry run: would write .audit/{audit}-baseline.json with " + ", ".join(ids) + ". Add --yes after the user agrees.")
        return 0
    data, prob = load_audit_file(audit_path(root, audit, "baseline"))
    if prob:
        print(prob, file=sys.stderr)
        return 2
    data = data or {"schema": SCHEMA, "reviewed": []}
    cur = {e["id"]: e for e in data["reviewed"] if isinstance(e, dict) and "id" in e}
    for i in ids:
        f = last[i]
        # a folded finding (same rule and snippet in many files) baselines every member (DL625)
        for m in f.get("covers") or [{"id": i, "file": f["file"]}]:
            cur[m["id"]] = {"id": m["id"], "status": status, "reason": reason.strip(), "rule": f["rule"],
                            "file": m["file"], "sev": f["sev"], "date": datetime.date.today().isoformat()}
    data["reviewed"] = [cur[k] for k in sorted(cur)]
    print("wrote", write_audit_file(root, audit, "baseline", data))
    return 0


# ---------- ratchet rules ----------

def compile_rules(rule_dicts, origin):
    """(compiled rules, errors). A bad rule is listed and skipped; the run goes on."""
    out, errors = [], []
    for r in rule_dicts:
        try:
            rid, sev = r["id"], r["sev"]
            if sev not in SEVS:
                raise ValueError(f"sev {sev}")
            ext = r.get("ext", "*")
            out.append({"id": rid, "sev": sev, "rx": re.compile(r["re"]), "msg": r.get("msg", ""),
                        "map": r.get("map", ""), "ext": ext if ext == "*" else set(ext),
                        "skip": re.compile(r["skip"]) if r.get("skip") else None,
                        "code": bool(r.get("code", True)), "origin": origin,
                        # optional: no hit when this text is in the next `span` lines / anywhere in the file
                        "absent": re.compile(r["absent"]) if r.get("absent") else None,
                        "absent_file": re.compile(r["absent_file"]) if r.get("absent_file") else None,
                        "span": max(1, int(r.get("span", 1))),
                        "end": re.compile(r["end"]) if r.get("end") else None,
                        # optional: no hit when this text is in the `before` lines above the hit
                        "skip_before": re.compile(r["skip_before"]) if r.get("skip_before") else None,
                        "before": max(1, int(r.get("before", 1))),
                        # optional (DL626): the rule applies only to a file whose path matches `path`,
                        # and only when the whole file text matches `when_file`
                        "path": re.compile(r["path"]) if r.get("path") else None,
                        "when_file": re.compile(r["when_file"]) if r.get("when_file") else None})
        except (KeyError, re.error, ValueError, TypeError) as e:
            errors.append(f"{origin} rule {r.get('id', '?') if isinstance(r, dict) else '?'}: {str(e)[:60]}")
    return out, errors


def _span_text(lines, n, r):
    """Text a rule's `absent` is searched in: from the hit to `end` (a regex) if the rule has one,
    else to the bracket that closes the first `(` of the hit, at most `span` lines."""
    text = "\n".join(lines[n - 1:n - 1 + r["span"]])
    m = r["rx"].search(text)
    start = m.start() if m else 0
    if r.get("end"):
        e = r["end"].search(text, m.end() if m else 0)
        return text[start:e.end()] if e else text[start:]
    i = text.find("(", start)
    depth = 0
    while 0 <= i < len(text):
        depth += (text[i] == "(") - (text[i] == ")")
        if depth == 0:
            return text[start:i + 1]
        i += 1
    return text[start:]


def scan_rules(root: Path, files, rules, audit_src="rule"):
    """Run line rules over files. Returns (findings, skipped_in_tests)."""
    found, in_tests = [], 0
    for rel in files:
        ext = rel.rsplit(".", 1)[-1].lower() if "." in rel.rsplit("/", 1)[-1] else ""
        applicable = [r for r in rules if (r["ext"] == "*" or ext in r["ext"]) and not (r.get("path") and not r["path"].search(rel))]
        if not applicable:
            continue
        text = read_text(root, rel)
        if text is None:
            continue
        applicable = [r for r in applicable if not r.get("when_file") or r["when_file"].search(text)]
        if not applicable:
            continue
        testy = is_test_path(rel)
        lines = text.splitlines()
        for n, raw in enumerate(lines, 1):
            line = raw[:MAX_LINE]
            if not line.strip():
                continue
            code_line = not line.lstrip().startswith(("//", "#", "*", "/*", "--", "<!--"))
            for r in applicable:
                if r["code"] and (not code_line):
                    continue
                if not r["rx"].search(line):
                    continue
                if r["skip"] and r["skip"].search(line):
                    continue
                if r.get("skip_before") and r["skip_before"].search(" ".join(lines[max(0, n - 1 - r["before"]):n - 1])):
                    continue
                if r.get("absent_file") and r["absent_file"].search(text):
                    continue
                if r.get("absent") and r["absent"].search(_span_text(lines, n, r)):
                    continue
                if r["code"] and testy:
                    in_tests += 1
                    continue
                found.append(make_finding(r["id"], r["origin"], r["sev"], rel, snippet_of(line),
                                          r["msg"], r["map"], n))
    return found, in_tests


# ---------- scope picker ----------

def pick_scope(root: Path, files, profile, max_files=20, max_bytes=150_000, require_content=False, min_score=0):
    """Choose the files for a model pass, the same way each run. `profile` is a list of
    (tag, path_regex, content_regex, weight). Score = weights of tags hit. Order:
    score high to low, then path. Stops at max_files or max_bytes.
    With require_content (DL625) a file needs at least one content hit: a path match alone never
    picks it, it only adds 1 to a tag that the content also hit. With min_score, a file below it is
    not a candidate, so the pass stops when only weak matches are left."""
    scored = []
    for rel in files:
        tags, score, content_hit = [], 0, False
        text = None
        for tag, prx, crx, w in profile:
            path_hit = bool(prx.search(rel))
            c_hit = False
            if crx is not None and (require_content or not path_hit):
                if text is None:
                    text = read_text(root, rel) or ""
                c_hit = bool(crx.search(text))
            if require_content:
                if c_hit:
                    tags.append(tag)
                    score += w + (1 if path_hit else 0)
                    content_hit = True
            elif path_hit or c_hit:
                tags.append(tag)
                score += w
        if tags and (content_hit or not require_content) and score >= min_score and not is_test_path(rel):
            scored.append((-score, rel, tags))
    scored.sort()
    picked, total = [], 0
    for negs, rel, tags in scored:
        try:
            size = (root / rel).stat().st_size
        except OSError:
            continue
        if len(picked) >= max_files or total + size > max_bytes:
            continue
        picked.append({"file": rel, "tags": tags, "bytes": size, "score": -negs})
        total += size
    return picked, {"candidates": len(scored), "picked": len(picked), "bytes": total}


# ---------- CI gate and SARIF (DL626) ----------

FAIL_ON = ("none",) + SEVS
SARIF_LEVEL = {"P0": "error", "P1": "error", "P2": "warning", "P3": "note"}
SARIF_SCORE = {"P0": "9.5", "P1": "7.5", "P2": "5.0", "P3": "2.0"}


def add_gate_args(parser):
    parser.add_argument("--fail-on", choices=FAIL_ON, default="none",
                        help="exit 1 when a new finding (not in the baseline) has this severity or worse; default none")
    parser.add_argument("--sarif", metavar="FILE", help="also write the new findings as SARIF 2.1.0 (code scanning)")


def gate_failures(findings, fail_on):
    """The findings at `fail_on` or worse. A scanner that did not run never fails the gate."""
    if fail_on in (None, "none"):
        return []
    lim = SEVS.index(fail_on)
    return [f for f in findings if f["sev"] in SEVS and SEVS.index(f["sev"]) <= lim]


def to_sarif(findings, tool, version="1", rule_text=None):
    """SARIF 2.1.0 for GitHub code scanning. Each result carries the stable finding ID as its
    partial fingerprint, so the same finding keeps its alert when the line moves."""
    rule_text = rule_text or {}
    ids = sorted({f["rule"] for f in findings})
    rules = [{"id": r, "shortDescription": {"text": rule_text.get(r) or r},
              "defaultConfiguration": {"level": SARIF_LEVEL[min((f["sev"] for f in findings if f["rule"] == r), default="P2")]}}
             for r in ids]
    results = []
    for f in findings:
        loc = {"artifactLocation": {"uri": str(f["file"]).replace("\\", "/")}}
        if f.get("line"):
            loc["region"] = {"startLine": int(f["line"])}
        text = " ".join(x for x in (f.get("msg") or f["rule"], f"[{f['sev']}]") if x)
        results.append({"ruleId": f["rule"], "ruleIndex": ids.index(f["rule"]), "level": SARIF_LEVEL.get(f["sev"], "warning"),
                        "message": {"text": text}, "locations": [{"physicalLocation": loc}],
                        "partialFingerprints": {"auditFindingId/v1": f["id"]},
                        "properties": {"severity": f["sev"], "security-severity": SARIF_SCORE.get(f["sev"], "5.0")}})
    return {"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0",
            "runs": [{"tool": {"driver": {"name": tool, "version": version, "rules": rules}}, "results": results}]}


def finish_gate(res, a, tool, rule_text=None, out=None):
    """Write --sarif, print the gate line, return the exit code (1 when the gate fails)."""
    out = out or sys.stdout
    if getattr(a, "sarif", None):
        try:
            Path(a.sarif).write_text(json.dumps(to_sarif(res["findings"], tool, rule_text=rule_text), indent=1, sort_keys=True) + "\n",
                                     encoding="utf-8")
        except OSError as e:
            print(f"could not write {a.sarif}: {e}", file=sys.stderr)
    bad = gate_failures(res["findings"], getattr(a, "fail_on", "none"))
    if getattr(a, "fail_on", "none") == "none":
        return 0
    out.write(f"gate --fail-on {a.fail_on}: " + (f"FAIL, {len(bad)} new finding(s) at {a.fail_on} or worse\n" if bad else "pass\n"))
    return 1 if bad else 0


# ---------- output ----------

def render_findings(findings, limit, max_chars=16000):
    """Lines for the findings block. Bounded by count and characters."""
    lines, used, shown = [], 0, 0
    for f in findings:
        if shown >= limit:
            break
        tag = f" [{f['tag']}]" if f.get("tag") else ""
        cnt = (f" x{f['n']} in {f['files']} files" if f.get("files") else f" x{f['n']}") if f["n"] > 1 else ""
        loc = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
        block = f"{f['sev']} {f['id']} {loc}{cnt}{tag}\n   `{f['snippet']}`"
        if used + len(block) > max_chars:
            break
        lines.append(block)
        used += len(block) + 1
        shown += 1
    return lines, shown


# ---------- shared by the performance and compliance collectors (DL608) ----------

LANGS = {"package.json": "node", "pyproject.toml": "python", "requirements.txt": "python", "go.mod": "go",
         "Cargo.toml": "rust", "pom.xml": "java", "build.gradle": "java"}


def detect_stack(root: Path, files, hints, langs=None):
    """Language and framework tags from manifests near the root. `hints`: manifest -> names."""
    tags, langs = set(), langs or LANGS
    for f in files:
        base = f.rsplit("/", 1)[-1]
        if f.count("/") > 2:
            continue
        if base in langs:
            tags.add(langs[base])
            txt = (read_text(root, f) or "").lower()
            for h in hints.get(base, []):
                if re.search(r"[\"'\s/]" + re.escape(h) + r"[\"'\s=<>~^@:\[]", txt):
                    tags.add(h)
        elif base.endswith((".csproj", ".sln")):
            tags.add("dotnet")
    return sorted(tags)


def load_all_rules(root: Path, audit: str, rules_file: Path):
    """Built-in rules plus the project's .audit/<audit>-rules.json.
    Returns (data of the built-in file, compiled rules, errors, n built in, n project)."""
    data = json.loads(rules_file.read_text(encoding="utf-8"))
    rules, errs = compile_rules(data["rules"], "built-in")
    pdata, prob = load_audit_file(audit_path(root, audit, "rules"))
    prules, perrs = compile_rules((pdata or {}).get("rules", []), "project")
    return data, rules + prules, errs + perrs + ([prob] if prob else []), len(rules), len(prules)


def add_rule_cmd(audit, root: Path, *, rid, rx, sev, msg, file, sample, ext="*", yes=False, max_hits=25):
    """The `add-rule` command: one project rule, only with yes=True. Returns an exit code."""
    if not re.fullmatch(r"proj-[a-z0-9-]{2,40}", rid):
        print("rule id must look like proj-name", file=sys.stderr)
        return 2
    exts = [e.strip().lstrip(".") for e in ext.split(",")] if ext != "*" else "*"
    rule = {"id": rid, "sev": sev, "re": rx, "msg": msg, "ext": exts, "code": True,
            "sample": sample, "added": datetime.date.today().isoformat()}
    comp, errs = compile_rules([rule], "project")
    if errs:
        print("rule refused: " + errs[0], file=sys.stderr)
        return 2
    if not comp[0]["rx"].search(sample):
        print("rule refused: it does not match the sample line of the confirmed finding", file=sys.stderr)
        return 2
    files, _ = walk_files(root)
    hits, _ = scan_rules(root, files, [comp[0]])
    if not any(h["file"] == file for h in hits):
        print(f"rule refused: it finds nothing in {file}", file=sys.stderr)
        return 2
    if len(hits) > max_hits:
        print(f"rule refused: {len(hits)} hits is too broad (limit {max_hits}). Narrow the pattern.", file=sys.stderr)
        return 2
    if not yes:
        print(f"dry run: the rule finds {len(hits)} place(s). Would write .audit/{audit}-rules.json. Add --yes after the user agrees.")
        return 0
    data, prob = load_audit_file(audit_path(root, audit, "rules"))
    if prob:
        print(prob, file=sys.stderr)
        return 2
    data = data or {"schema": SCHEMA, "rules": []}
    data["rules"] = sorted([r for r in data["rules"] if r.get("id") != rid] + [rule], key=lambda r: r["id"])
    print("wrote", write_audit_file(root, audit, "rules", data))
    return 0


def render_report(title, res, limit, middle=(), footer=(), tests_word="hit(s)"):
    """The text report every collector prints, in a fixed order: header, partial-scan line,
    scanners, rules, baseline, `middle` lines, findings, rule legend, discover scope, `footer`."""
    out = [f"# {title}: {res['root']}"]
    if res["skipped"]["limit"]:
        out.append(f"!! PARTIAL SCAN: the file cap was hit. {res['skipped']['limit']} file(s) were NOT read by the rules "
                   f"(only {res['files']} were). A pattern in a skipped file is not listed, so the findings "
                   "below are not the whole repository. Raise the cap with --max-files N, or scan a sub-folder with --root.")
    out += [f"files {res['files']} scanned (skipped: {res['skipped']['big']} big, {res['skipped']['binary']} binary, "
            f"{res['skipped']['limit']} over the file cap); stack: {', '.join(res['stack']) or 'unknown'}",
            "## scanners (a scanner that did not run is NOT a clean result)"]
    for s in res["scanners"]:
        net = f" | network: {s['net']}" if s["net"] and s["state"] == "ran" else ""
        out.append(f"- {s['name']}: {s['state']}" + (f" ({s['detail']})" if s["detail"] else "") + net)
    r = res["rules"]
    out.append(f"## rules: {r['built_in']} built in, {r['project']} project" +
               (f"; errors: {'; '.join(res['rule_errors'])}" if res["rule_errors"] else "") +
               (f"; {res['in_tests_skipped']} {tests_word} in test files not listed" if res["in_tests_skipped"] else ""))
    b = res["baseline"]
    if b["known"]["confirmed"] or b["known"]["dismissed"] or b["stale"] or b["problems"]:
        out.append(f"## baseline: {b['known']['confirmed']} confirmed and {b['known']['dismissed']} dismissed hidden; "
                   f"{len(b['stale'])} no longer found" + (f"; problems: {'; '.join(b['problems'][:5])}" if b["problems"] else ""))
    out.extend(middle)
    fs = res["findings"]
    counts = {s: sum(1 for f in fs if f["sev"] == s) for s in SEVS}
    out.append(f"## findings: {len(fs)} new or changed ("
               + ", ".join(f"{s} {n}" for s, n in counts.items() if n) + ")" if fs else
               "## findings: none new or changed by the rules and the scanners that ran")
    lines, shown = render_findings(fs, limit)
    out.extend(lines)
    if shown < len(fs):
        by = {}
        for f in fs[shown:]:
            by[f["rule"]] = by.get(f["rule"], 0) + 1
        out.append(f"... {len(fs) - shown} more not shown (lowest severity first cut): "
                   + ", ".join(f"{k} {v}" for k, v in sorted(by.items())[:12]) + ". Full list: --json FILE")
    legend = {}
    for f in fs[:shown]:
        if f["msg"] and f["rule"] not in legend:
            legend[f["rule"]] = f"{f['msg']} {f['ref']}".strip()
    if legend:
        out.append("## rule legend")
        out.extend(f"- {k}: {v}" for k, v in sorted(legend.items()))
    d = res.get("discover")
    if d is not None:
        out.append(f"## discover scope: {d['picked']} of {d['candidates']} candidate files, {d['bytes']} bytes (same each run)")
        out.extend(f"- {x['file']} [{','.join(x['tags'])}] {x['bytes']}" for x in d["files"])
    out.extend(footer)
    return "\n".join(out) + "\n"


def run_cli(audit, desc, argv, collect, render, limit, runner=run_cmd, which=None):
    """`scan`, `baseline` and `add-rule` for a collector. `collect(root, **kw)` returns the result
    dict, `render(res, limit)` the text. scan writes only the --json file (default: the temp folder)."""
    import argparse
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("scan", "baseline", "add-rule", "-h", "--help"):
        argv.insert(0, "scan")
    p = argparse.ArgumentParser(description=desc)
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("scan")
    s.add_argument("--root", default=".")
    s.add_argument("--offline", action="store_true", help="run no scanner that contacts a network")
    s.add_argument("--no-scanners", action="store_true", help="rules only")
    s.add_argument("--discover", action="store_true", help="list the files for the model pass")
    s.add_argument("--limit", type=int, default=limit)
    s.add_argument("--max-files", type=int, default=None, help=f"most files to read (default {MAX_FILES}); files over it are counted and the report says so")
    s.add_argument("--json", help="write the full result here; '-' prints it instead of the text")
    s.add_argument("--timeout", type=int, default=120)
    add_gate_args(s)
    b = sub.add_parser("baseline")
    b.add_argument("--root", default=".")
    b.add_argument("--id", required=True)
    b.add_argument("--status", required=True, choices=STATUSES)
    b.add_argument("--reason", required=True)
    b.add_argument("--json")
    b.add_argument("--yes", action="store_true")
    r = sub.add_parser("add-rule")
    r.add_argument("--root", default=".")
    r.add_argument("--id", required=True)
    r.add_argument("--re", required=True)
    r.add_argument("--sev", required=True, choices=SEVS)
    r.add_argument("--msg", required=True)
    r.add_argument("--file", required=True)
    r.add_argument("--sample", required=True)
    r.add_argument("--ext", default="*")
    r.add_argument("--yes", action="store_true")
    a = p.parse_args(argv)
    if a.cmd is None:
        p.print_help()
        return 0
    root = Path(a.root).resolve()
    if a.cmd == "baseline":
        return baseline_cmd(audit, root, ids=a.id, status=a.status, reason=a.reason, yes=a.yes, json_path=a.json)
    if a.cmd == "add-rule":
        return add_rule_cmd(audit, root, rid=a.id, rx=a.re, sev=a.sev, msg=a.msg, file=a.file,
                            sample=a.sample, ext=a.ext, yes=a.yes)
    res = collect(root, offline=a.offline, no_scanners=a.no_scanners, timeout=a.timeout, runner=runner,
                  which=which, discover=a.discover, limit=a.limit, max_files=a.max_files)
    if a.json == "-":
        sys.stdout.write(json.dumps(res, indent=1, sort_keys=True) + "\n")
        return finish_gate(res, a, f"luismc-audits {audit}", out=sys.stderr)
    jp = Path(a.json) if a.json else last_scan_path(audit, root)
    try:
        jp.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    except OSError as e:
        print(f"could not write {jp}: {e}", file=sys.stderr)
    sys.stdout.write(render(res, a.limit))
    return finish_gate(res, a, f"luismc-audits {audit}")
