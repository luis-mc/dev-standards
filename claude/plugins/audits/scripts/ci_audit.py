#!/usr/bin/env python3
"""CI optimization audit collector (DL588).

One deterministic pass that does all the collecting for the ci-optimization-audit
skill. The agent reads the short output and judges; it does not grep or call gh.

    python3 ci_audit.py [--root DIR] [--repo OWNER/NAME] [--no-gh] [--reports DIR]
                        [--json FILE|-] [--top N] [--max-calls N] [--timeout S]

Output: a short markdown summary on stdout (at most 150 lines) and one compact
ranked JSON (default: <tmp>/ci-audit-<owner>-<name>.json; `--json -` prints it instead).
Each finding has a severity P0..P3 set here, by its share of the critical path when it
is measured and by a fixed value per rule when it is not. Findings are ranked by
severity, then seconds. `--reports DIR` reads JUnit XML and Playwright or Vitest JSON
and lists the slowest tests with seconds.

Measuring (step 0, `gh api` only): wall time, job sum, longest `needs` chain and
queue time per workflow, for pull-request runs, default-branch runs and
failed or re-run runs, kept apart; slowest jobs and steps; runs duplicated per
head sha (a run with every job skipped is not a duplicate); reruns; cache list and sizes;
steps over 60 s per job, with the same step name in other jobs.
Detecting (files only, no gh needed): the rule part of the checks (triggers,
concurrency, matrices, repeated commands, build flags, worker settings, loops,
networkidle, fixed sleeps, trace and video, tools compiled in CI, per-test database
setup, retries, skips, .only; per job: a build nothing uses, a workspace-wide build in a
test job, a compile step with no build cache, cache copies without one shared key; a test file of
a unit test project that needs a browser, DL598). Test code is read with comments and string literals
blanked; fixture folders are skipped and template or example folders are listed apart.

Read-only. No network except `gh api`. No fix is applied. Anything that could not
be collected is listed under "not collected"; nothing is guessed.
Python 3.11+, standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_common as ac  # noqa: E402,F401  (sets UTF-8 output, DL612)

SCHEMA = 1
MD_MAX_LINES = 150
JSON_MAX_FINDINGS = 80
SKIP_DIRS = {".git", "node_modules", "target", "dist", "build", "vendor", ".venv", "venv",
             "bin", "obj", ".next", ".turbo", "__pycache__", "coverage", "out"}
MAX_FILE = 400_000
MAX_FILES = 6000
GH_WORKERS = 4
MAX_REPORT_FILES = 300
MAX_REPORT_BYTES = 30_000_000
SEV = ("P0", "P1", "P2", "P3")
# Severity of a finding that has no measured share. Fixed per rule; unknown rules get P2.
FIXED_SEV = {
    "push-and-pr-unfiltered": "P0", "cache-key-cannot-hit": "P0", "run-duplicated-per-sha": "P0",
    "continue-on-error-test": "P0", "only": "P0",
    "merge-group-and-push": "P1", "no-concurrency": "P1", "os-matrix-no-platform-code": "P1",
    "same-command-in-two-jobs": "P1", "cache-frozen-key": "P1", "cache-whole-target": "P2",
    "no-cache-saved-on-default": "P1", "cache-near-limit": "P1", "cache-too-large": "P2",
    "serial-tests": "P1", "workers-1": "P1", "serial-config": "P1", "fully-parallel-off": "P2",
    "go-no-parallel": "P2", "tool-compiled-in-ci": "P1", "trace-video-all": "P1",
    "trace-retain-on-failure": "P2", "all-browsers": "P2", "chromium-full": "P3",
    "playwright-browser-cache": "P3", "networkidle": "P2", "launch-in-test": "P2", "test-in-loop": "P2",
    "ui-signin-per-test": "P1", "sqlx-test-per-test-db": "P1", "db-setup-per-test": "P1",
    "global-dom-environment": "P2", "affected-shallow-clone": "P1", "no-affected-only": "P2",
    "go-cache-off": "P2", "cancel-applies-to-main": "P2", "retries": "P2", "retry-script": "P2",
    "skipped-tests": "P2", "reruns": "P1", "failed-then-passed": "P1", "uneven-shards": "P2",
    "shard-builds": "P2", "eslint-cache-metadata": "P3", "fixed-file-times": "P2",
    "queue-dominates": "P2", "fixed-sleep": "P2",
    "build-unused": "P1", "workspace-build-in-test-job": "P2", "compile-job-no-cache": "P1",
    "cache-key-not-shared": "P2", "all-jobs-skipped-runs": "P3",
    "browser-in-unit-test": "P1", "browser-test-runner-unclear": "P3",
    # a double compile is never P1, measured or not
    "check-then-clippy": "P2", "test-after-build-no-no-build": "P2", "build-flags-differ": "P2",
    "rustflags-differ": "P2",
}
SEV_CAP = {"check-then-clippy": "P2", "test-after-build-no-no-build": "P2", "build-flags-differ": "P2",
           "rustflags-differ": "P2"}
# Declared (not measured) wait time of fixed sleeps: seconds to severity.
SLEEP_SEV = ((60.0, "P1"), (5.0, "P2"))
LONG_STEP_S = 60.0          # a step whose median is above this is listed per job
LONG_STEP_ROWS = 12         # rows of the long-step list in the text report
SKIP_CHECK_CALLS = 8        # most gh calls spent on finding runs whose every job was skipped
SKIP_STEPS = {"Set up job", "Complete job"}
FIXTURE_DIR = re.compile(r"(^|/)(fixtures?|__fixtures__|testdata|snapshots|__snapshots__|__mocks__|mocks)/", re.I)
TEMPLATE_DIR = re.compile(r"(^|/)(templates?|examples?|samples?|scaffolds?|boilerplates?|starters?|skeletons?|assets)/", re.I)
TOOLING_DIR = re.compile(r"(^|/)(scripts?|tools?|tooling|\.github|\.husky|\.claude|eslint[-_]?rules?|lint)/", re.I)


# --------------------------------------------------------------------------- YAML subset
# Block YAML only: maps, lists, scalars, block scalars, short flow lists. It records
# line numbers so a finding can say file:line. Enough for GitHub workflow files.

class S(str):
    line = 0


class M(dict):
    ln: dict


class L(list):
    ln: list


KEY = re.compile(r"""^("[^"]*"|'[^']*'|[^\s#:'"\[{\-][^:]*?)\s*:(?:\s+|$)""")


def _strip_comment(s: str) -> str:
    q = None
    for i, c in enumerate(s):
        if q:
            if c == q:
                q = None
        elif c in "\"'" and (i == 0 or s[i - 1] in " [{,:"):
            q = c
        elif c == "#" and (i == 0 or s[i - 1] == " "):
            return s[:i].rstrip()
    return s.rstrip()


def _unq(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in "\"'":
        return s[1:-1]
    return s


def _scalar(s: str):
    s = s.strip()
    if s.startswith("[") and s.endswith("]"):
        out = L(_unq(p) for p in s[1:-1].split(",") if p.strip())
        out.ln = []
        return out
    return _unq(s)


class _Parser:
    def __init__(self, text: str):
        self.raw = text.replace("\t", "  ").splitlines()
        self.over: dict[int, tuple[int, str]] = {}

    def info(self, i):
        if i in self.over:
            return self.over[i]
        line = self.raw[i]
        c = line.strip()
        if not c or c.startswith("#") or c in ("---", "..."):
            return None
        return (len(line) - len(line.lstrip()), c)

    def nxt(self, i):
        while i < len(self.raw) and self.info(i) is None:
            i += 1
        return i

    def node(self, i, minind):
        i = self.nxt(i)
        if i >= len(self.raw):
            return None, i
        ind, c = self.info(i)
        if ind < minind:
            return None, i
        if c.startswith("- ") or c == "-":
            return self.list_(i, ind)
        if KEY.match(c):
            return self.map_(i, ind)
        return _scalar(_strip_comment(c)), i + 1

    def map_(self, i, ind):
        m = M()
        m.ln = {}
        while True:
            i = self.nxt(i)
            if i >= len(self.raw):
                break
            ind2, c = self.info(i)
            if ind2 < ind or (ind2 == ind and (c.startswith("- ") or c == "-")):
                break
            if ind2 > ind:
                i += 1
                continue
            mt = KEY.match(c)
            if not mt:
                i += 1
                continue
            key = _unq(mt.group(1))
            rest = _strip_comment(c[mt.end():]).strip()
            m.ln[key] = i + 1
            if rest == "":
                j = self.nxt(i + 1)
                if j < len(self.raw):
                    i2, c2 = self.info(j)
                    same_list = i2 == ind and (c2.startswith("- ") or c2 == "-")
                    if i2 > ind or same_list:
                        m[key], i = self.node(j, ind if same_list else ind + 1)
                        continue
                m[key] = ""
                i += 1
            elif re.match(r"^[|>][+-]?\d*$", rest):
                j = i + 1
                buf = []
                while j < len(self.raw):
                    line = self.raw[j]
                    if line.strip() == "":
                        buf.append("")
                        j += 1
                        continue
                    if len(line) - len(line.lstrip()) <= ind:
                        break
                    buf.append(line)
                    j += 1
                while buf and buf[-1] == "":
                    buf.pop()
                nonblank = [len(x) - len(x.lstrip()) for x in buf if x]
                base = min(nonblank) if nonblank else 0
                val = S("\n".join(x[base:] for x in buf))
                val.line = i + 2
                m[key] = val
                i = j
            else:
                if rest.startswith("[") and "]" not in rest:
                    j = i + 1
                    while j < len(self.raw) and "]" not in rest:
                        rest += " " + self.raw[j].strip()
                        j += 1
                    i = j - 1
                v = _scalar(rest)
                if isinstance(v, str):
                    v = S(v)
                    v.line = i + 1
                m[key] = v
                i += 1
        return m, i

    def list_(self, i, ind):
        out = L()
        out.ln = []
        while True:
            i = self.nxt(i)
            if i >= len(self.raw):
                break
            ind2, c = self.info(i)
            if ind2 != ind or not (c.startswith("- ") or c == "-"):
                break
            out.ln.append(i + 1)
            rest = c[1:].lstrip()
            if rest == "":
                v, i = self.node(i + 1, ind + 1)
            else:
                off = len(c) - len(rest)
                self.over[i] = (ind + off, rest)
                v, i = self.node(i, ind + off)
            out.append(v)
        return out, i


def parse_yaml(text: str):
    try:
        return _Parser(text).node(0, 0)[0]
    except Exception:  # a file this parser cannot read is reported, not fatal
        return None


# --------------------------------------------------------------------------- helpers

def iso(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def secs(a, b):
    x, y = iso(a) if a else None, iso(b) if b else None
    return None if x is None or y is None else max(0.0, y - x)


def med(vals):
    vals = [v for v in vals if v is not None]
    return round(median(vals), 1) if vals else None


def first_line(s):
    return (s or "").strip().splitlines()[0] if (s or "").strip() else ""


def rel(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


class GhError(Exception):
    pass


def real_gh(path: str, timeout: float = 60):
    try:
        r = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise GhError("gh is not installed")
    except subprocess.TimeoutExpired:
        raise GhError("gh timed out")
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip().splitlines()
        raise GhError((msg[0] if msg else "gh failed")[:120])
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise GhError("gh returned no JSON")


def detect_repo(root: Path):
    try:
        url = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return None
    m = re.search(r"([^/:@]+)/([^/]+?)(?:\.git)?/?$", url)
    return f"{m.group(1)}/{m.group(2)}" if m else None


# --------------------------------------------------------------------------- source scrubber

def scrub(text: str, ext: str, keep=()) -> str:  # keep=None: blank comments only
    """Return `text` with comments and string literals blanked to spaces (same length, same
    lines), so a rule only matches code. A string whose whole content is in `keep` is left
    as it is (`'networkidle'` is an argument, not prose)."""
    py, rs, cs = ext == ".py", ext == ".rs", ext == ".cs"
    tick = not (py or rs or cs)            # JS, TS and Go: backtick strings
    n, i, out, prev = len(text), 0, [], ""
    js = ext == ".js"

    def blank(a, b):
        out.append("".join(ch if ch == "\n" else " " for ch in text[a:b]))

    while i < n:
        c = text[i]
        two = text[i:i + 2]
        if (py and c == "#") or (not py and two == "//"):
            j = text.find("\n", i)
            j = n if j < 0 else j
            blank(i, j)
            i = j
        elif not py and two == "/*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            blank(i, j)
            i = j
        elif (py or cs) and text.startswith(('"""', "'''"), i):
            q = text[i:i + 3]
            j = text.find(q, i + 3)
            j = n if j < 0 else j + 3
            blank(i, j)
            i = j
        elif rs and c == "r" and re.match(r'r#*"', text[i:i + 12]) and (i == 0 or not (text[i - 1].isalnum() or text[i - 1] == "_")):
            h = re.match(r'r(#*)"', text[i:]).group(1)
            end = '"' + h
            j = text.find(end, i + 2 + len(h))
            j = n if j < 0 else j + len(end)
            blank(i, j)
            i = j
        elif c == "`" and tick:
            j = i + 1
            while j < n and text[j] != "`":
                j += 2 if text[j] == "\\" else 1
            j = min(n, j + 1)
            blank(i, j)
            i = j
        elif c == "/" and js and (prev == "" or prev in "(,=:[!&|?{};"):
            j = i + 1
            cls = False
            while j < n and text[j] != "\n" and (cls or text[j] != "/"):
                cls = (text[j] == "[") or (cls and text[j] != "]")
                j += 2 if text[j] == "\\" else 1
            if j < n and text[j] == "/":
                j += 1
                blank(i, j)
                i, prev = j, "x"
            else:
                out.append(c)
                i, prev = i + 1, c
        elif c in "\"'":
            if rs and c == "'" and not re.match(r"'(\\.[^']*|[^\\'])'", text[i:i + 12]):
                out.append(c)               # a lifetime, not a char literal
                i += 1
                continue
            verbatim = cs and c == '"' and i > 0 and text[i - 1] == "@"
            j = i + 1
            while j < n and text[j] != "\n":
                if verbatim and text[j] == '"':
                    if text[j + 1:j + 2] == '"':
                        j += 2
                        continue
                    break
                if not verbatim and text[j] == "\\":
                    j += 2
                    continue
                if text[j] == c:
                    break
                j += 1
            closed = j < n and text[j] == c
            end = j + 1 if closed else j
            if keep is None or (closed and text[i + 1:j] in keep):
                out.append(text[i:end])
            else:
                out.append(c)
                blank(i + 1, j)
                if closed:
                    out.append(c)
            i, prev = end, "x"
        else:
            out.append(c)
            if not c.isspace():
                prev = c
            i += 1
    return "".join(out)


def _lang_ext(p: Path) -> str:
    e = p.suffix.lower()
    return ".js" if e in (".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".mts", ".cts") else e


# --------------------------------------------------------------------------- repo files

class Repo:
    def __init__(self, root: Path, max_files: int | None = None):
        self.root = root
        self.max_files = MAX_FILES if max_files is None else max_files
        self.files: list[Path] = []
        self.files_over_cap = 0
        self.skipped_fixtures = 0
        self._text: dict[Path, str] = {}
        self._walk()
        self.workflows = self._workflows()

    def _walk(self):
        try:
            out = subprocess.run(["git", "-C", str(self.root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"], capture_output=True,
                                 timeout=20).stdout.decode("utf-8", "replace").split("\0")
            paths = [self.root / p for p in out if p]
        except Exception:
            paths = []
        if not paths:
            for d, dirs, names in os.walk(self.root):
                dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
                paths += [Path(d) / n for n in sorted(names)]
        keep = []
        for p in sorted(paths):
            parts = set(p.relative_to(self.root).parts[:-1])
            if parts & SKIP_DIRS or not p.is_file():
                continue
            keep.append(p)
        self.files = keep[:self.max_files]
        self.truncated = len(keep) > self.max_files
        self.files_over_cap = max(0, len(keep) - self.max_files)

    def text(self, p: Path) -> str:
        if p not in self._text:
            try:
                if p.stat().st_size > MAX_FILE:
                    self._text[p] = ""
                else:
                    self._text[p] = p.read_text("utf-8", "replace")
            except OSError:
                self._text[p] = ""
        return self._text[p]

    def matching(self, regex: str):
        rx = re.compile(regex)
        return [p for p in self.files if rx.search(rel(self.root, p))]

    def _workflows(self):
        wfs = []
        for p in self.matching(r"^\.github/(workflows/[^/]+\.ya?ml|actions/.+/action\.ya?ml)$"):
            text = self.text(p)
            y = parse_yaml(text)
            wf = Workflow(rel(self.root, p), text, y)
            wfs.append(wf)
        return wfs


class Workflow:
    def __init__(self, path, text, y):
        self.path, self.text, self.y = path, text, y
        self.ok = isinstance(y, dict)
        self.triggers: dict[str, object] = {}
        self.trigger_ln: dict[str, int] = {}
        self.jobs: list[dict] = []
        if not self.ok:
            return
        on = y.get("on", y.get("true"))
        key = "on" if "on" in y else "true"
        base = y.ln.get(key, 1)
        if isinstance(on, dict):
            for k, v in on.items():
                self.triggers[k] = v
                self.trigger_ln[k] = on.ln.get(k, base)
        elif isinstance(on, list):
            for k in on:
                self.triggers[k] = None
                self.trigger_ln[k] = base
        elif isinstance(on, str) and on:
            self.triggers[str(on)] = None
            self.trigger_ln[str(on)] = base
        jobs = y.get("jobs")
        if isinstance(jobs, dict):
            for jid, j in jobs.items():
                if not isinstance(j, dict):
                    continue
                self.jobs.append({"id": jid, "m": j, "line": jobs.ln.get(jid, 1), "name": str(j.get("name") or jid),
                                  "steps": self._steps(j)})
        elif isinstance(y.get("runs"), dict):  # composite action
            self.jobs.append({"id": "(composite)", "m": y["runs"], "line": y.ln.get("runs", 1),
                              "name": "(composite)", "steps": self._steps(y["runs"])})
        self.ok = bool(self.jobs)  # a file with no readable job is listed as unparsed

    @staticmethod
    def _steps(j):
        out = []
        st = j.get("steps")
        if isinstance(st, list):
            for idx, s in enumerate(st):
                if isinstance(s, dict):
                    ln = st.ln[idx] if idx < len(st.ln) else 1
                    out.append({"m": s, "line": ln, "name": str(s.get("name") or ""), "uses": str(s.get("uses") or ""),
                                "run": s.get("run") if isinstance(s.get("run"), str) else "",
                                "with": s.get("with") if isinstance(s.get("with"), dict) else {}})
        return out

    def needs(self, job):
        n = job["m"].get("needs")
        if isinstance(n, str):
            return [n] if n else []
        return [str(x) for x in n] if isinstance(n, list) else []


def step_cmds(step):
    """(line, command) per logical command of a run step (backslash continuations joined)."""
    run = step["run"]
    if not run:
        return []
    base = getattr(run, "line", 0) or step["line"]
    multi = "\n" in run or bool(getattr(run, "line", 0) and run.line != step["m"].ln.get("run"))
    out, buf, start = [], "", 0
    for idx, ln in enumerate(run.splitlines()):
        line = ln.strip()
        if not line or line.startswith("#"):
            continue
        if not buf:
            start = base + idx if multi else step["m"].ln.get("run", step["line"])
        if line.endswith("\\"):
            buf += line[:-1].strip() + " "
            continue
        out.append((start, (buf + line).strip()))
        buf = ""
    if buf:
        out.append((start, buf.strip()))
    return out


def all_cmds(repo: Repo):
    """Every command: workflow run steps and package.json scripts."""
    cmds = []
    for wf in repo.workflows:
        for job in wf.jobs:
            for step in job["steps"]:
                for ln, c in step_cmds(step):
                    cmds.append({"file": wf.path, "line": ln, "cmd": c, "wf": wf, "job": job, "step": step})
    for p in repo.matching(r"(^|/)package\.json$"):
        if FIXTURE_DIR.search(rel(repo.root, p)):
            continue
        text = repo.text(p)
        try:
            scripts = json.loads(text).get("scripts", {})
        except Exception:
            continue
        lines = text.splitlines()
        for k, v in sorted(scripts.items()):
            if isinstance(v, str):
                ln = next((i + 1 for i, x in enumerate(lines) if f'"{k}"' in x), 1)
                cmds.append({"file": rel(repo.root, p), "line": ln, "cmd": v, "wf": None, "job": None, "step": None})
    return cmds


# --------------------------------------------------------------------------- measuring

class Measure:
    """Filled from gh. Every miss goes to `missing`."""

    def __init__(self, gh, repo_slug, max_calls, deadline):
        self.gh, self.slug, self.max_calls, self.deadline = gh, repo_slug, max_calls, deadline
        self.calls = 0
        self.missing: list[str] = []
        self.dead = False
        self.default_branch = None
        self.pr, self.default, self.bad = [], [], []
        self.runs_all: list[dict] = []
        self.caches: dict | None = None
        self.step_times: dict[tuple, list] = defaultdict(list)
        self.job_times: dict[tuple, list] = defaultdict(list)
        self.rows = {"pr": [], "default": [], "failed_or_rerun": []}
        self.run_jobs: dict[int, list] = {}
        self.slow_jobs, self.slow_steps = [], []
        self.chain_jobs: dict[str, set] = {}
        self.shard_gain: dict[str, list] = defaultdict(list)
        self.shard_fixed: dict[str, list] = defaultdict(list)

    def get(self, path, what):
        return self.get_many([(path, what)])[0]

    def get_many(self, reqs):
        """Run gh calls in parallel (at most GH_WORKERS at once). Calls are counted, capped and
        timed in request order before anything starts, and results come back in request
        order, so the output does not depend on which call ends first."""
        todo, out = [], [None] * len(reqs)
        for k, (path, what) in enumerate(reqs):
            if self.dead:
                break
            if self.calls >= self.max_calls:
                self.missing.append(f"{what}: call cap {self.max_calls} reached")
            elif time.monotonic() > self.deadline:
                self.missing.append(f"{what}: time limit reached")
            else:
                self.calls += 1
                todo.append((k, path, what))

        def one(t):
            try:
                return self.gh(t[1]), None
            except GhError as e:
                return None, str(e)

        with ThreadPoolExecutor(max_workers=GH_WORKERS) as pool:
            results = list(pool.map(one, todo))
        for (k, _, what), (val, err) in zip(todo, results):
            if err is None:
                out[k] = val
                continue
            self.missing.append(f"{what}: {err}")
            if self.calls == 1 or "not installed" in err or "auth" in err.lower():
                self.dead = True
        return out

    def collect(self, workflows: dict[str, Workflow], n_pr=50, jobs_cap=(6, 4, 4)):
        r = self.slug
        info = self.get(f"repos/{r}", "repository info")
        self.default_branch = (info or {}).get("default_branch") or "main"
        if self.dead:
            return
        reqs = [(f"repos/{r}/actions/runs?event=pull_request&status=completed&per_page={n_pr}", "pull-request runs"),
                (f"repos/{r}/actions/runs?branch={self.default_branch}&event=push&status=completed&per_page=30", "default-branch runs"),
                (f"repos/{r}/actions/runs?status=completed&per_page=100", "recent runs (duplicates)"),
                (f"repos/{r}/actions/caches?per_page=100&sort=size_in_bytes&direction=desc", "caches")]
        res = self.get_many(reqs)
        runs = lambda d: [x for x in (d or {}).get("workflow_runs", []) if isinstance(x, dict)]
        self.pr, self.default, self.runs_all = runs(res[0]), runs(res[1]), runs(res[2])
        self.caches = res[3]
        pool = {x["id"]: x for x in self.pr + self.default + self.runs_all if "id" in x}
        bad = sorted((x for x in pool.values() if x.get("conclusion") in ("failure", "timed_out") or (x.get("run_attempt") or 1) > 1),
                     key=lambda x: (x.get("created_at") or "", x["id"]), reverse=True)
        ok = lambda xs: [x for x in xs if x.get("conclusion") == "success" and (x.get("run_attempt") or 1) == 1]
        samples = (("pr", ok(self.pr), jobs_cap[0]), ("default", ok(self.default), jobs_cap[1]),
                   ("failed_or_rerun", bad, jobs_cap[2]))
        chosen = [(label, self._choose(sample, cap)) for label, sample, cap in samples]
        reqs = [(f"repos/{r}/actions/runs/{x['id']}/attempts/{x.get('run_attempt') or 1}/jobs?per_page=100", f"jobs of run {x['id']}")
                for _, xs in chosen for x in xs]
        res = iter(self.get_many(reqs))
        for label, xs in chosen:
            self._rows_for(label, [(x, next(res)) for x in xs], workflows)

    @staticmethod
    def _choose(sample, cap):
        per_wf = defaultdict(int)
        chosen = []
        for x in sorted(sample, key=lambda x: (x.get("created_at") or "", x["id"]), reverse=True):
            key = x.get("path") or x.get("name")
            if per_wf[key] < 2 and len(chosen) < cap:
                per_wf[key] += 1
                chosen.append(x)
        return chosen

    def _rows_for(self, label, pairs, workflows):
        rows = []
        for run, d in pairs:
            if d is None:
                continue
            self.run_jobs[run["id"]] = d.get("jobs", [])
            row = self._row(label, run, d.get("jobs", []), workflows)
            if row:
                rows.append(row)
        agg = defaultdict(list)
        for r in rows:
            agg[r["workflow"]].append(r)
        out = []
        for wfname, rs in agg.items():
            out.append({"workflow": wfname, "path": rs[0]["path"], "runs": len(rs), "run_ids": [r["run_id"] for r in rs],
                        "wall_s": med([r["wall_s"] for r in rs]), "job_sum_s": med([r["job_sum_s"] for r in rs]),
                        "chain_s": med([r["chain_s"] for r in rs]), "chain_jobs": rs[0]["chain_jobs"],
                        "queue_med_s": med([r["queue_med_s"] for r in rs]), "queue_max_s": max(r["queue_max_s"] for r in rs)})
        self.rows[label] = sorted(out, key=lambda r: (-(r["wall_s"] or 0), r["workflow"]))

    def _row(self, label, run, jobs, workflows):
        jobs = [j for j in jobs if j.get("started_at") and j.get("completed_at") and j.get("conclusion") != "skipped"]
        if not jobs:
            return None
        path = (run.get("path") or "").split("@")[0]
        created = [iso(j.get("created_at")) for j in jobs if iso(j.get("created_at")) is not None]
        ended = [iso(j["completed_at"]) for j in jobs if iso(j["completed_at"]) is not None]
        durs = {j["id"]: secs(j["started_at"], j["completed_at"]) or 0.0 for j in jobs}
        queues = [secs(j.get("created_at"), j["started_at"]) for j in jobs]
        queues = [q for q in queues if q is not None]
        wall = (max(ended) - min(created)) if created and ended else None
        chain_s, chain_keys = None, []
        wf = workflows.get(path)
        if wf and wf.jobs:
            chain_s, chain_keys = self._chain(wf, jobs, durs)
        if label == "pr" or label == "default":
            self.chain_jobs.setdefault(path, set()).update(chain_keys)
        wfname = run.get("name") or path or "?"
        for j in jobs:
            self.slow_jobs.append((durs[j["id"]], wfname, j["name"], run["id"], label))
            for s in j.get("steps", []) or []:
                d = secs(s.get("started_at"), s.get("completed_at"))
                if d is not None:
                    self.slow_steps.append((d, wfname, j["name"], s.get("name", ""), run["id"], label))
                    self.step_times[(path, j["name"], s.get("name", ""))].append(d)
            self.job_times[(path, j["name"])].append(durs[j["id"]])
        self._shards(path, jobs, durs)
        return {"workflow": wfname, "path": path, "run_id": run["id"], "wall_s": round(wall, 1) if wall is not None else None,
                "job_sum_s": round(sum(durs.values()), 1), "chain_s": chain_s, "chain_jobs": chain_keys,
                "queue_med_s": med(queues), "queue_max_s": round(max(queues), 1) if queues else 0.0}

    @staticmethod
    def _match(job, api_name):
        base = job["name"].split("${{")[0].strip()
        for n in {api_name, api_name.split(" / ")[-1]}:  # a reusable workflow prefixes "caller / "
            if n == job["name"] or n == job["id"] or (base and (n == base or n.startswith(base + " ("))):
                return True
        return False

    def _chain(self, wf, jobs, durs):
        dur = {}
        for wj in wf.jobs:
            ds = [durs[j["id"]] for j in jobs if self._match(wj, j["name"])]
            dur[wj["id"]] = max(ds) if ds else 0.0
        memo = {}
        def best(jid, seen=()):
            if jid in memo:
                return memo[jid]
            wj = next((x for x in wf.jobs if x["id"] == jid), None)
            if wj is None or jid in seen:
                return 0.0, []
            opts = [best(n, seen + (jid,)) for n in wf.needs(wj)]
            top = max(opts, key=lambda t: t[0]) if opts else (0.0, [])
            memo[jid] = (round(top[0] + dur[jid], 1), top[1] + [jid])
            return memo[jid]
        res = max((best(wj["id"]) for wj in wf.jobs), key=lambda t: t[0], default=(0.0, []))
        return res

    def _shards(self, path, jobs, durs):
        groups = defaultdict(list)
        for j in jobs:
            m = re.match(r"^(.*?) \((.*)\)$", j["name"])
            if m and re.search(r"shard|\b\d+\s*/\s*\d+\b|\b\d+\b", m.group(2), re.I):
                groups[m.group(1)].append(j)
        for base, js in groups.items():
            if len(js) < 2:
                continue
            ds = [durs[j["id"]] for j in js]
            self.shard_gain[(path, base)].append(max(ds) - sum(ds) / len(ds))
            fixed = tot = 0.0
            for j in js:
                for s in j.get("steps", []) or []:
                    d = secs(s.get("started_at"), s.get("completed_at")) or 0.0
                    tot += d
                    if re.search(r"checkout|set up|setup|install|restore|cache|download|browser|build|start", s.get("name", ""), re.I):
                        fixed += d
            if tot:
                self.shard_fixed[(path, base)].append(fixed / tot)

    def step_seconds(self, path, job, step):
        names = []
        if step["name"]:
            names.append(step["name"])
        names.append("Run " + first_line(step["run"])[:40] if step["run"] else "Run " + step["uses"])
        vals = []
        for (p, jn, sn), v in self.step_times.items():
            if p == path and self._match(job, jn) and any(sn == n or (len(n) > 8 and sn.startswith(n[:40])) for n in names):
                vals += v
        return med(vals)

    def job_seconds(self, path, job):
        vals = []
        for (p, jn), v in self.job_times.items():
            if p == path and self._match(job, jn):
                vals += v
        return med(vals)

    def reference_s(self, path=None, own_only=False):
        """Critical-path seconds a share is taken of: this workflow's needs chain (pull-request
        sample first), else the longest chain or wall time measured. None if nothing measured."""
        rows = self.rows["pr"] + self.rows["default"]
        own = [r["chain_s"] or r["wall_s"] for r in rows if r["path"] == path and (r["chain_s"] or r["wall_s"])]
        if own:
            return own[0]
        if own_only:
            return None
        allv = [r["chain_s"] or r["wall_s"] for r in rows if r["chain_s"] or r["wall_s"]]
        return max(allv) if allv else None

    def critical(self, path, job):
        if path not in self.chain_jobs:
            return None
        return job["id"] in self.chain_jobs[path]


# --------------------------------------------------------------------------- checks

class Findings:
    def __init__(self, measure: Measure | None):
        self.items: list[dict] = []
        self.m = measure
        self.allowed_sleeps = 0
        self.notes: list[str] = []

    def add(self, check, rule, where, text, seconds=None, critical=None, declared=None, wf_path=None, decision=None, count=None):
        self.items.append({"check": check, "rule": rule, "where": where, "seconds": seconds, "declared_s": declared,
                           "critical": critical, "text": text, "_wf": wf_path, "decision": decision, "_count": count})

    def step(self, check, rule, text, file=None, line=None, wf=None, job=None, step=None, decision=None):
        sec = crit = None
        if wf is not None and self.m is not None and step is not None:
            sec = self.m.step_seconds(wf.path, job, step)
            crit = self.m.critical(wf.path, job)
        self.add(check, rule, f"{file}:{line}", text, sec, crit, wf_path=wf.path if wf else None, decision=decision)


# DL626: what a fix can save, in seconds per run, caps the severity. A fix that saves under 30 s is
# never above P3, under 2 minutes never above P2, under 5 minutes never above P1. P0 needs 5 minutes or more.
TIME_CAPS = ((30.0, "P3"), (120.0, "P2"), (300.0, "P1"))
# A finding that is one event, not a pattern, is not above P2 until it repeats this many times.
MIN_REPEATS = {"reruns": 3, "failed-then-passed": 3}


def time_cap(seconds):
    return None if seconds is None else next((c for lim, c in TIME_CAPS if seconds < lim), None)


def severity(f, m):
    """P0..P3 for one finding. Measured: by share of the workflow's critical path (a finding
    off the critical path is P3: it does not make the run faster). Declared wait time: by
    seconds. Otherwise the fixed value of its rule. A double compile is never above P2.
    Then the time a fix can save caps it (DL626): the measured seconds, or for a finding of one
    workflow the length of that workflow's run, since no fix there saves more than that."""
    rule = f["rule"]
    if f["declared_s"] is not None and f["seconds"] is None:
        sev = next((v for lim, v in SLEEP_SEV if f["declared_s"] >= lim), "P3")
    else:
        sev = FIXED_SEV.get(rule, "P2")
        ref = m.reference_s(f["_wf"]) if m is not None and f["seconds"] is not None else None
        if ref:
            share = f["seconds"] / ref
            sev = "P0" if share > 0.25 else "P1" if share >= 0.10 else "P2" if share >= 0.03 else "P3"
            if f["critical"] is False:
                sev = "P3"
    cap = SEV_CAP.get(rule)
    sev = max(sev, cap, key=SEV.index) if cap else sev
    if f["declared_s"] is None or f["seconds"] is not None:
        bound = f["seconds"]
        if bound is None and m is not None and f.get("_wf"):
            bound = m.reference_s(f["_wf"], own_only=True)
        tc = time_cap(bound)
        if tc:
            sev = max(sev, tc, key=SEV.index)
    need = MIN_REPEATS.get(rule)
    if need and f.get("_count") is not None and f["_count"] < need:
        sev = max(sev, "P2", key=SEV.index)
    return sev


def _flag_set(cmd):
    return tuple(sorted(re.findall(r"(--?(?:release|profile|features|all-features|no-default-features|target|locked|frozen|workspace|all-targets)\S*|-c\s+\S+|--configuration\s+\S+)", cmd)))


COMPILE_RX = re.compile(r"^(?:cargo(?:\s+\+\S+)?\s+(?:build|test|check|clippy|nextest\s+(?:run|archive)|bench)|dotnet\s+(?:build|test|publish)|go\s+(?:build|test|vet))\b")
TEST_RX = re.compile(r"\b(test|lint|clippy|check|tsc|vitest|jest|playwright|pytest|eslint|build)\b")


def run_checks(repo: Repo, m: Measure | None):
    F = Findings(m)
    cmds = all_cmds(repo)
    wfs = repo.workflows
    root = repo.root
    has_platform = _platform_branches(repo)

    for wf in wfs:
        if not wf.ok:
            continue
        pr = "pull_request" in wf.triggers
        push = wf.triggers.get("push")
        conc = wf.y.get("concurrency")
        # check 1: same work twice
        if pr and "push" in wf.triggers and not (isinstance(push, dict) and (push.get("branches") or push.get("branches-ignore") or push.get("tags"))):
            F.add(1, "push-and-pr-unfiltered", f"{wf.path}:{wf.trigger_ln['push']}",
                  "push has no branch filter next to pull_request: each PR commit runs twice.", wf_path=wf.path)
        if "merge_group" in wf.triggers and "push" in wf.triggers:
            F.add(1, "merge-group-and-push", f"{wf.path}:{wf.trigger_ln['merge_group']}",
                  "merge_group and push both run: the merged tree may run twice.", wf_path=wf.path)
        job_conc = any(j["m"].get("concurrency") for j in wf.jobs)
        if pr and not conc and not job_conc:
            F.add(1, "no-concurrency", f"{wf.path}:{wf.trigger_ln['pull_request']}",
                  "no concurrency group: a new push to a PR does not cancel the older run.", wf_path=wf.path)
        elif isinstance(conc, dict) and str(conc.get("cancel-in-progress", "")).lower() == "true" and push is not None:
            F.add(1, "cancel-applies-to-main", f"{wf.path}:{conc.ln.get('cancel-in-progress', 1)}",
                  "cancel-in-progress is true for push too: check it cannot cancel a main or deploy run.", wf_path=wf.path)
        for job in wf.jobs:
            strat = job["m"].get("strategy")
            mat = strat.get("matrix") if isinstance(strat, dict) else None
            osvals = []
            if isinstance(mat, dict):
                osv = mat.get("os")
                if isinstance(osv, list):
                    osvals = [str(x) for x in osv]
            fam = {re.sub(r"[-_.\d].*$", "", o.lower()) for o in osvals if "${{" not in o}
            if len(fam) > 1 and not has_platform:
                F.add(1, "os-matrix-no-platform-code", f"{wf.path}:{job['line']}",
                      f"job matrix runs {len(osvals)} operating systems ({', '.join(sorted(fam))}) and no platform branch was found in the source.",
                      seconds=m.job_seconds(wf.path, job) if m else None, critical=m.critical(wf.path, job) if m else None, wf_path=wf.path)
            # check 5: every shard builds
            if isinstance(mat, dict) and any(re.search(r"shard", str(k), re.I) for k in mat):
                for step in job["steps"]:
                    for ln, c in step_cmds(step):
                        if re.match(r"^(cargo\s+build|npm\s+run\s+build|pnpm(\s+run)?\s+build|yarn\s+build|dotnet\s+build|go\s+build)\b", c):
                            F.step(5, "shard-builds", f"every shard runs `{c[:60]}`: build once and share the output.",
                                   file=wf.path, line=ln, wf=wf, job=job, step=step)
            # check 2: cache keys
            for step in job["steps"]:
                if re.match(r"actions/cache(/(save|restore))?@", step["uses"]):
                    _cache_step(F, wf, job, step)
                if step["uses"].startswith("actions/cache") and re.search(r"ms-playwright", str(step["with"].get("path", ""))):
                    F.step(12, "playwright-browser-cache", "caching Playwright browsers: restore takes about as long as the download.",
                           file=wf.path, line=step["line"], wf=wf, job=job, step=step)
            # check 11
            for step in job["steps"]:
                for ln, c in step_cmds(step):
                    if re.search(r"--affected\b", c):
                        depths = [str(s["with"].get("fetch-depth", "")) for s in job["steps"] if s["uses"].startswith("actions/checkout")]
                        if not depths or any(d in ("", "1") for d in depths):
                            F.step(11, "affected-shallow-clone", "`--affected` with a shallow clone treats every package as changed.",
                                   file=wf.path, line=ln, wf=wf, job=job, step=step)
            # check 9: continue-on-error on a test step or job
            for step in job["steps"]:
                coe = str(step["m"].get("continue-on-error", "")).lower() == "true"
                txt = step["name"] + " " + step["run"]
                if coe and re.search(r"\b(test|spec|e2e|playwright|vitest|jest|pytest)\b", txt, re.I):
                    F.step(9, "continue-on-error-test", "a test step has continue-on-error: its failure does not fail the run.",
                           file=wf.path, line=step["m"].ln.get("continue-on-error", step["line"]), wf=wf, job=job, step=step)
        # check 11: monorepo with no affected-only step on PRs
        if pr and _is_monorepo(repo):
            prc = wf.triggers.get("pull_request")
            filtered = isinstance(prc, dict) and (prc.get("paths") or prc.get("paths-ignore"))
            affected = re.search(r"--affected|nx\s+affected|--filter[= ]\S*\.\.\.|\[origin|paths-filter|changed-files|turbo.*--filter", wf.text)
            if not filtered and not affected:
                F.add(11, "no-affected-only", f"{wf.path}:{wf.trigger_ln['pull_request']}",
                      "workspace repository with no path filter or affected-only step on pull requests.")

    _cmd_checks(F, cmds, wfs, m)
    _dup_cmds(F, wfs, m)
    _job_checks(F, repo, m)
    _file_checks(F, repo)
    _browser_unit_checks(F, repo)
    return F


def _cache_step(F, wf, job, step):
    w = step["with"]
    key = str(w.get("key", ""))
    path = str(w.get("path", ""))
    restore = bool(w.get("restore-keys"))
    ln = step["m"].ln.get("with", step["line"])
    if re.search(r"runner\.name|github\.run_id|github\.run_number", key) or (re.search(r"github\.sha", key) and not restore):
        F.step(2, "cache-key-cannot-hit", "cache key holds a runner name, run id or commit with no restore-keys: it cannot hit.",
               file=wf.path, line=ln, wf=wf, job=job, step=step)
    elif re.search(r"hashFiles\(", key) and not re.search(r"github\.sha|rustc|toolchain|matrix\.", key) \
            and re.search(r"(^|[\s/])(target|build|\.turbo|\.next/cache|\.cache|obj|bin)(/|\s|$)", path + " "):
        F.step(2, "cache-frozen-key", "build-output cache keyed only by a lockfile hash: an exact hit is never saved again, so it goes stale.",
               file=wf.path, line=ln, wf=wf, job=job, step=step)
    if re.search(r"(^|[\s/])target(/|\s|$)", path + " ") and "cargo" in wf.text:
        F.step(2, "cache-whole-target", "whole cargo target folder cached: workspace crates rebuild after checkout and old output is never pruned.",
               file=wf.path, line=ln, wf=wf, job=job, step=step)


def _cmd_checks(F, cmds, wfs, m):
    by_job = defaultdict(list)
    for c in cmds:
        if c["job"] is not None:
            by_job[(c["wf"].path, c["job"]["id"])].append(c)
    rustflags = defaultdict(set)
    for wf in wfs:
        if not wf.ok:
            continue
        envs = [(wf.y.get("env"), wf.y.ln.get("env", 1), None, None)]
        for job in wf.jobs:
            envs.append((job["m"].get("env"), job["line"], job, None))
            for s in job["steps"]:
                envs.append((s["m"].get("env"), s["line"], job, s))
        for env, ln, job, s in envs:
            if isinstance(env, dict) and "RUSTFLAGS" in env:
                rustflags[wf.path].add((str(env["RUSTFLAGS"]), ln))
    for path, vals in sorted(rustflags.items()):
        if len({v for v, _ in vals}) > 1:
            F.add(5, "rustflags-differ", f"{path}:{min(l for _, l in vals)}",
                  "RUSTFLAGS differ between jobs or steps: a changed RUSTFLAGS rebuilds everything.")
    for c in cmds:
        cmd, file, line = c["cmd"], c["file"], c["line"]
        kw = dict(file=file, line=line, wf=c["wf"], job=c["job"], step=c["step"])
        # check 2
        if re.search(r"\beslint\b.*--cache\b", cmd) and "--cache-strategy" not in cmd:
            F.step(2, "eslint-cache-metadata", "ESLint --cache with the default metadata strategy: useless after checkout (new file times). Never cache typed rules.", **kw)
        if re.search(r"\btouch\s+-[dt]\b|restore-mtime", cmd):
            F.step(2, "fixed-file-times", "file times are set by hand: a Go or cargo cache can give a false green.", **kw)
        # check 4
        for rx, what in ((r"--runInBand|\s-i(\s|$)", "--runInBand"), (r"--maxWorkers[= ]1\b", "--maxWorkers=1"),
                         (r"--test-threads[= ]1\b", "--test-threads=1"), (r"\bgo\s+test\b.*\s-p[= ]1\b", "go test -p 1"),
                         (r"--workers[= ]1\b", "--workers=1"), (r"--no-file-parallelism", "--no-file-parallelism"),
                         (r"-parallel[= ]1\b", "-parallel 1")):
            if re.search(rx, cmd):
                F.step(4, "serial-tests", f"`{what}` runs tests one after another: check the cores are idle, then raise it.", **kw)
        if re.search(r"\bdotnet\s+test\b.*(-m:1|--maxcpucount[= ]1)", cmd):
            F.step(4, "serial-tests", "dotnet test with one CPU.", **kw)
        # check 5
        if re.match(r"^cargo\s+check\b", cmd):
            if any(re.match(r"^cargo\s+clippy\b", o["cmd"]) for o in by_job.get((c["wf"].path, c["job"]["id"]), []) if c["job"]):
                F.step(5, "check-then-clippy", "`cargo check` runs in the same job as `cargo clippy`: clippy covers it (measured 23.1 s against 15.4 s).", **kw)
        # check 12
        if re.match(r"^(cargo\s+install|go\s+install)\b", cmd) and c["wf"]:
            F.step(12, "tool-compiled-in-ci", "tool compiled in CI: use a pinned prebuilt binary with a checksum (measured 3 min 40 s for cargo-nextest).", **kw)
        if re.search(r"\bplaywright\s+install\b", cmd):
            rest = cmd.split("install", 1)[1]
            names = [w for w in re.findall(r"\b(chromium|firefox|webkit|chrome|msedge)\b", rest)]
            if not names or len(set(names)) > 1:
                F.step(12, "all-browsers", "installs every browser engine (or more than one): install only the engines the promise needs.", **kw)
            elif names == ["chromium"] and "--only-shell" not in rest:
                F.step(12, "chromium-full", "installs full Chromium: `--only-shell` is enough for headless runs.", **kw)
        if re.search(r"--trace[= ]on\b|--video[= ]on\b", cmd):
            F.step(12, "trace-video-all", "trace or video recorded for every test.", **kw)
        # check 11
        if re.search(r"\bgo\s+test\b", cmd) and re.search(r"-count[= ]1\b|-shuffle", cmd):
            F.step(11, "go-cache-off", "`-count=1` or `-shuffle` switches Go's test cache off.", **kw)
        # check 9
        if re.search(r"--retries[= ]([1-9])", cmd) or re.search(r"\b(retry|rerun)\b.*\b(test|until)\b|until\s+.*test", cmd):
            F.step(9, "retry-script", "a retry or rerun-until-green on the test command hides flakes.", **kw)
    # check 5: same job, build flags differ, dotnet build then test
    for (path, jid), cs in sorted(by_job.items()):
        seen = [(c, COMPILE_RX.match(c["cmd"])) for c in cs]
        comp = [c for c, mt in seen if mt]
        builds = [c for c in comp if re.match(r"^(cargo\s+build|dotnet\s+build)", c["cmd"])]
        for c in comp:
            if re.match(r"^dotnet\s+test\b", c["cmd"]) and builds and "--no-build" not in c["cmd"]:
                b = builds[0]
                if b["line"] < c["line"] or b["file"] != c["file"]:
                    F.step(5, "test-after-build-no-no-build", "`dotnet test` after `dotnet build` without `--no-build` compiles again (measured 5.5 to 6.9 s against 3.1 s).",
                           file=c["file"], line=c["line"], wf=c["wf"], job=c["job"], step=c["step"])
        kinds = defaultdict(set)
        for c in comp:
            mt = re.match(r"^(cargo\s+(?:build|test|check)|dotnet\s+(?:build|test)|go\s+build)", c["cmd"])
            if mt:
                kinds[mt.group(1).split()[0]].add((_flag_set(c["cmd"]), c["line"], c["file"], c["cmd"]))
        for tool, vals in sorted(kinds.items()):
            if len({v[0] for v in vals}) > 1 and len(vals) > 1:
                first = sorted(vals, key=lambda v: (v[2], v[1]))[-1]
                c = next(x for x in comp if x["line"] == first[1] and x["file"] == first[2])
                F.step(5, "build-flags-differ", f"{tool} compiles the same code with different flags in one job: each flag set is a full compile.",
                       file=c["file"], line=c["line"], wf=c["wf"], job=c["job"], step=c["step"])


def _dup_cmds(F, wfs, m):
    """Check 1: the same test, lint or build command in two different jobs of a workflow."""
    for wf in wfs:
        if not wf.ok:
            continue
        seen: dict[str, list] = defaultdict(list)
        for job in wf.jobs:
            for step in job["steps"]:
                for ln, c in step_cmds(step):
                    norm = re.sub(r"\s+", " ", c).strip()
                    if TEST_RX.search(norm) and len(norm) > 8 and not re.match(r"^(echo|cd|mkdir|export|set|cat|ls)\b", norm):
                        seen[norm].append((job, step, ln))
        for norm, hits in sorted(seen.items()):
            jobs = {h[0]["id"] for h in hits}
            if len(jobs) > 1:
                job, step, ln = hits[-1]
                sec = m.step_seconds(wf.path, job, step) if m else None
                F.add(1, "same-command-in-two-jobs", f"{wf.path}:{ln}",
                      f"`{norm[:70]}` runs in {len(jobs)} jobs ({', '.join(sorted(jobs))}): same tree, same work unless the matrix differs.",
                      sec, m.critical(wf.path, job) if m else None, wf_path=wf.path)


# --------------------------------------------------------------------------- per-job build checks (DL595)
# Checks 2 and 5, per job and not per workflow: a build that nothing later in the job uses, a
# workspace-wide build in a test job, a compile step with no build cache, cache copies that
# could share one key. A finding carries `decision`: "rule" when the rule settles it, "judgment"
# when it needs a person or the model. Nothing here states a saving: seconds come from run data.

LINT_JOB = re.compile(r"(^|[^a-z])(lint|linter|typecheck|type-check|type_check|types|tsc|audit|format|fmt|clippy|static|verify|deny|spell|docs?)([^a-z]|$)", re.I)
TEST_CMD = re.compile(r"\b(cargo(\s+\+\S+)?\s+(test|nextest)|(npm|pnpm|yarn|bun)\s+(run\s+)?(test|e2e)\b|vitest|jest|playwright\s+test|pytest|go\s+test|dotnet\s+test)\b")
JS_PM = r"(?:npm|pnpm|yarn|bun)"
# what a finished build is for: a later command that runs, ships or saves its output
SHIP_CMD = re.compile(r"\b(docker\s+(build|buildx|compose)|publish|deploy|release|upload|aws\s+s3|rsync|scp|gh\s+release|npm\s+pack|cargo\s+package)\b|"
                      r"(^|[\s/=])(\./)?(target/(debug|release)|dist|build/(out|release))/")
CONSUMERS = {
    "cargo": re.compile(r"^cargo(\s+\+\S+)?\s+(test|nextest|run|bench|llvm-cov|tarpaulin|install\s+--path)\b"),
    "go": re.compile(r"^go\s+(test|run|install)\b"),
    "dotnet": re.compile(r"^dotnet\s+(test|run|pack|publish|vstest)\b"),
    "js": re.compile(r"\b(playwright|cypress|wdio|e2e|start|serve|preview|storybook|lighthouse|size-limit|pack|publish|deploy)\b"),
}
BUILD_PATH = {"cargo": r"(^|[\s/])target(/|\s|$)|sccache", "go": r"go-build|GOCACHE|\.cache/go|go/pkg"}
CACHE_USES = re.compile(r"^(actions/cache(/restore)?|Swatinem/rust-cache|mozilla-actions/sccache-action|useblacksmith/rust-cache|"
                        r"buildjet/cache|runs-on/cache|WarpBuilds/cache)@", re.I)


def build_info(cmd, js_scripts, cargo_ws):
    """(family, workspace_wide, release) of a build command, else None."""
    m_ = re.match(r"^cargo(?:\s+\+\S+)?\s+build\b", cmd)
    if m_:
        named = re.search(r"\s(-p|--package|--bin|--example|--lib)\b", cmd)
        return "cargo", bool(re.search(r"--workspace|--all\b", cmd) or (cargo_ws and not named)), "--release" in cmd
    if re.match(r"^go\s+build\b", cmd):
        return "go", "./..." in cmd, False
    if re.match(r"^dotnet\s+(build|publish)\b", cmd):
        return "dotnet", bool(re.search(r"\.slnx?\b", cmd)), False
    m_ = re.match(rf"^(?:npx\s+)?(?:{JS_PM}\s+(?:run\s+)?(?:-r\s+|--recursive\s+)?build(?::\S+)?|turbo\s+(?:run\s+)?build|nx\s+run-many\b.*)(.*)$", cmd)
    if m_:
        filtered = re.search(r"--filter|\s-F\s|--scope|--projects|-w\s+\S|--workspace[= ]\S|-p\s+\S", cmd)
        wide = bool(re.search(r"\s-r\b|--recursive|--workspaces|turbo|nx\s+run-many", cmd))
        script = re.match(rf"^{JS_PM}\s+(?:run\s+)?build\b", cmd) and js_scripts.get("build", "")
        if script and re.search(r"turbo\s+(run\s+)?build|\s-r\s|pnpm\s+-r|--workspaces|lerna\s+run|nx\s+run-many", script):
            wide = True
        return "js", wide and not filtered, False
    return None


def _js_scripts(repo):
    p = repo.root / "package.json"
    if p in repo.files:
        try:
            sc = json.loads(repo.text(p)).get("scripts", {})
            return {k: v for k, v in sc.items() if isinstance(v, str)}
        except Exception:
            pass
    return {}


def _consumes(fam, build_release, cmd, js_scripts):
    if SHIP_CMD.search(cmd):
        return True
    if fam == "cargo" and CONSUMERS["cargo"].match(cmd):
        return ("--release" in cmd) == build_release or bool(re.match(r"^cargo(\s+\+\S+)?\s+(run|install)", cmd))
    if fam in ("go", "dotnet") and CONSUMERS[fam].match(cmd):
        return True
    if fam == "js":
        if CONSUMERS["js"].search(cmd):
            return True
        m_ = re.match(rf"^{JS_PM}\s+(?:run\s+)?([\w:.-]+)", cmd)
        if m_ and m_.group(1) != "build":  # one level: what the named script runs
            body = js_scripts.get(m_.group(1), "")
            return bool(CONSUMERS["js"].search(body) or SHIP_CMD.search(body))
    return False


def _saves_output(step):
    """A step that uploads or saves build output: upload-artifact, a docker build, a cache save of a build folder."""
    u = step["uses"]
    if re.match(r"actions/upload-artifact@|docker/build-push-action@|actions/cache/save@", u):
        return True
    return bool(re.match(r"actions/cache@", u) and re.search(r"(^|[\s/])(target|dist|build|out)(/|\s|$)", str(step["with"].get("path", "")) + " "))


def _job_cmds(job):
    out = []
    for si, step in enumerate(job["steps"]):
        cmds = step_cmds(step)
        out += [(si, step, ln, c) for ln, c in cmds]
    return out


def _setup_builders(repo):
    """Files whose test setup builds programs itself (so a build step before the tests is redundant)."""
    rx = re.compile(r"CARGO_BIN_EXE|assert_cmd|escargot|cargo_bin\(|Command::new\(\s*\"cargo\"|exec\.Command\(\s*\"go\"\s*,\s*\"build\"|webServer\s*:[^}]*command\s*:[^,}]*(build|cargo\s+run|dotnet\s+run)")
    out = []
    for p in repo.files:
        r = rel(repo.root, p)
        if FIXTURE_DIR.search(r) or TEMPLATE_DIR.search(r) or _lang_ext(p) not in {".rs", ".go", ".js", ".ts"}:
            continue
        if is_test_file(r, lambda: repo.text(p)) or re.search(r"(playwright|vitest|jest)\.config\.[cm]?[jt]s$|global-?setup", r):
            if rx.search(scrub(repo.text(p), _lang_ext(p), keep=None)):
                out.append(r)
    return sorted(out)[:3]


def _cache_steps(repo, job):
    """Cache steps of a job as (step, kind, path text, key, shared_key). A local composite action is read one level."""
    out = []
    for step in job["steps"]:
        u, w = step["uses"], step["with"]
        if CACHE_USES.match(u):
            kind = "rust-cache" if re.search(r"rust-cache", u, re.I) else "sccache" if re.search(r"sccache", u, re.I) else "cache"
            out.append((step, kind, str(w.get("path", "")) if kind == "cache" else "", str(w.get("key", "")), w.get("shared-key")))
        elif re.match(r"actions/setup-go@", u) and str(w.get("cache", "true")).lower() != "false":
            out.append((step, "go-setup", "go-build", "", None))
        elif u.startswith("./"):
            act = repo.root / u[2:].rstrip("/") / "action.yml"
            for cand in (act, act.with_suffix(".yaml")):
                if cand in repo.files and re.search(r"(actions/cache(/restore)?|rust-cache|sccache-action)@", repo.text(cand)):
                    out.append((step, "composite", "", "", None))
                    break
    return out


def _has_build_cache(fam, caches):
    for _, kind, path, _, _ in caches:
        if kind in ("composite",) or (fam == "cargo" and kind in ("rust-cache", "sccache")) or (fam == "go" and kind == "go-setup"):
            return True
        if kind == "cache" and fam in BUILD_PATH and re.search(BUILD_PATH[fam], path + " "):
            return True
    return False


def _job_checks(F, repo, m):
    js_scripts = _js_scripts(repo)
    ct = repo.root / "Cargo.toml"
    cargo_ws = ct in repo.files and "[workspace]" in repo.text(ct)
    builders = _setup_builders(repo)
    groups = defaultdict(list)   # signature of what a cargo job builds -> jobs
    for wf in repo.workflows:
        if not wf.ok:
            continue
        for job in wf.jobs:
            if job["id"] == "(composite)":
                continue
            if job["m"].get("uses"):
                F.notes.append(f"check 2 and 5: job {job['id']} in {wf.path} calls a reusable workflow: its steps were not read")
                continue
            cmds = _job_cmds(job)
            caches = _cache_steps(repo, job)
            lintish = bool(LINT_JOB.search(job["id"]) or LINT_JOB.search(job["name"]))
            is_test = any(TEST_CMD.search(c) for _, _, _, c in cmds)
            for k, (si, step, ln, c) in enumerate(cmds):
                info = build_info(c, js_scripts, cargo_ws)
                if not info:
                    continue
                fam, wide, rel_ = info
                if any(_consumes(fam, rel_, c2, js_scripts) for _, _, _, c2 in cmds[k + 1:]) or \
                        any(_saves_output(s) for s in job["steps"][si + 1:]):
                    if wide and is_test and fam in ("cargo", "js", "go"):
                        why = f"test setup builds programs itself ({', '.join(builders)})" if builders else None
                        F.step(5, "workspace-build-in-test-job",
                               f"`{c[:60]}` builds the whole workspace in a test job. " +
                               (f"{why.capitalize()}: the build may be redundant. Decided by rule." if why else
                                f"Which programs the tests need is not decided by rule: advise a build by named package ({ {'cargo': '`-p`', 'js': '`--filter`', 'go': 'package paths'}[fam] }) or none.")
                               , file=wf.path, line=ln, wf=wf, job=job, step=step, decision="rule" if why else "judgment")
                    continue
                firm = lintish and not caches
                F.step(5, "build-unused",
                       f"`{c[:60]}` in job {job['id']}: no later step of the job runs, ships or saves its output." +
                       (" Decided by rule." if firm else " Not decided by rule: a build-only job may be a compile check, and a cache save may warm other jobs."),
                       file=wf.path, line=ln, wf=wf, job=job, step=step, decision="rule" if firm else "judgment")
            # check 2: a compile step with no build cache, per job
            fams = []
            for si, step, ln, c in cmds:
                fam = "cargo" if COMPILE_RX.match(c) and c.startswith("cargo") else "go" if COMPILE_RX.match(c) and c.startswith("go") else None
                if fam and fam not in fams:
                    fams.append(fam)
            for fam in fams:
                first = next((x for x in cmds if COMPILE_RX.match(x[3]) and x[3].startswith(fam)), None)
                if first and not _has_build_cache(fam, caches):
                    other = ""
                    if fam == "cargo" and any(re.search(r"setup-node|setup-python|setup-go|setup-dotnet", s["uses"]) or re.search(r"\b(npm|pnpm|yarn|pytest|go)\b", s["run"]) for s in job["steps"]):
                        other = " The job also runs another language: a test job that compiles Rust is the usual miss."
                    advice = "restore one with `Swatinem/rust-cache` (set `shared-key`)" if fam == "cargo" else "keep `actions/setup-go` cache on, or restore `GOCACHE`"
                    F.step(2, "compile-job-no-cache",
                           f"job {job['id']} compiles ({fam}: `{first[3][:50]}`) and restores no build cache: {advice}.{other} A cache saved for a pull request does not seed from a branch with none: the first run stays cold. Decided by rule.",
                           file=wf.path, line=first[2], wf=wf, job=job, step=first[1], decision="rule")
            # signature for the shared-key check
            rc = [x for x in caches if x[1] in ("rust-cache", "cache") and (x[1] == "rust-cache" or re.search(BUILD_PATH["cargo"], x[2] + " "))]
            cargo = [(c, ln, st) for _, st, ln, c in cmds if re.match(r"^cargo(\s+\+\S+)?\s+(build|test|check|clippy|nextest)", c)]
            if rc and cargo:
                classes = frozenset("check" if re.match(r"^cargo(\s+\+\S+)?\s+(check|clippy)", c) else "build" for c, _, _ in cargo)
                flags = tuple(sorted({f for c, _, _ in cargo for f in _flag_set(c)}))
                jenv = job["m"].get("env")
                rf = str(jenv.get("RUSTFLAGS", "")) if isinstance(jenv, dict) else ""
                sig = (classes, flags, str(job["m"].get("runs-on", "")), rf)
                step, kind, _, key, shared = rc[0]
                ident = str(shared) if kind == "rust-cache" and shared else (key if kind == "cache" else "")
                groups[sig].append((wf, job, step, ident or None))
    for sig, js in sorted(groups.items(), key=lambda kv: str(kv[0])):
        if len(js) < 2:
            continue
        idents = {i for _, _, _, i in js}
        if len(idents) > 1 or None in idents:
            wf, job, step, _ = js[-1]
            names = ", ".join(f"{w.path}:{j['id']}" for w, j, _, _ in js[:4])
            F.step(2, "cache-key-not-shared",
                   f"{len(js)} jobs build the same thing ({names}) with cache keys that differ or have no `shared-key`: each job saves its own copy and the copies fill the 10 GB default limit. Use one shared key (rust-cache `shared-key`). Same flags and RUSTFLAGS are not proof the output is the same: not decided by rule. A cache saved for a pull request does not seed from a branch with none: the first run stays cold.",
                   file=wf.path, line=step["line"], wf=wf, job=job, step=step, decision="judgment")


def _is_monorepo(repo):
    names = {p.name for p in repo.files if p.parent == repo.root}
    if names & {"pnpm-workspace.yaml", "turbo.json", "nx.json", "go.work", "lerna.json"}:
        return True
    ct = repo.root / "Cargo.toml"
    return ct in repo.files and "[workspace]" in repo.text(ct)


def _platform_branches(repo):
    """True if product source (not tests, fixtures, templates or tooling) branches on the OS.
    Comments and string literals do not count."""
    rx = re.compile(r"cfg\(windows\)|cfg\(unix\)|cfg\(target_os|process\.platform|runtime\.GOOS|//go:build|OperatingSystem\.Is|\bos\.name\b|sys\.platform")
    for p in repo.files:
        r = rel(repo.root, p)
        ext = _lang_ext(p)
        if ext not in SRC_EXT or FIXTURE_DIR.search(r) or TEMPLATE_DIR.search(r) or TOOLING_DIR.search(r) \
                or is_test_file(r, lambda: repo.text(p)) or re.search(r"\.(config|setup)\.[cm]?[jt]s$", r):
            continue
        text = repo.text(p)
        code = scrub(text, ext, keep=())
        if rx.search(code) or (ext == ".go" and re.search(r"^//go:build\b", text, re.M)):
            return True
    return False


TEST_FILE = re.compile(r"(\.(test|spec)\.[cm]?[jt]sx?$|_test\.go$|Tests?\.cs$|(^|/)tests?/[^/]+\.(rs|py|cs|[cm]?[jt]s)$|(^|/)test_[^/]*\.py$|_test\.py$)")
RUST_TEST_ATTR = re.compile(r"#\[(tokio::|sqlx::|async_std::)?test\b|#\[cfg\(test\)\]")
SRC_EXT = {".rs", ".go", ".cs", ".py", ".js"}
DB_RX = re.compile(r"migrate|EnsureCreated|CREATE\s+DATABASE|createdb|GenericContainer|PostgreSqlBuilder|Testcontainers|docker\s+run|db\s+push|MigrateAsync", re.I)
HOOK_RX = re.compile(r"\b(beforeEach|beforeAll)\s*\(|\[(SetUp|TestInitialize)\]|@BeforeEach|def\s+setUp\b|def\s+setup_method\b|func\s+Test\w+\(|#\[(tokio::)?test\]|\[(Fact|Test)\b|\b(it|test)\(")
SKIP_RX = re.compile(r"\.skip\s*\(|\bx(it|test|describe)\s*\(|t\.Skip(Now)?\(|#\[ignore|\[(Fact|Theory)\(Skip|pytest\.mark\.skip|\.fixme\s*\(|\bt\.Skipf\(")
ONLY_RX = re.compile(r"\b(test|it|describe)\.only\s*\(|\b(fdescribe|fit)\s*\(")
# Fixed waits in test code: (extension, regex, unit seconds per number). Group 1 is the number.
_MS, _S = 0.001, 1.0
SLEEP_RULES = (
    (".js", re.compile(r"\bwaitForTimeout\(\s*(\d[\d_]*)\s*\)"), _MS),
    (".js", re.compile(r"\bsetTimeout\(\s*(?:resolve|res|r|done|ok|cb|callback)\w*\s*,\s*(\d[\d_]*)\s*\)"), _MS),
    (".js", re.compile(r"\bsetTimeout\(\s*\(\s*\)\s*=>\s*\w*[Rr]esolve\w*\(\s*\w*\s*\)\s*,\s*(\d[\d_]*)\s*\)"), _MS),
    (".js", re.compile(r"\b(?:sleep|delay)\(\s*(\d[\d_]*)\s*\)"), _MS),
    (".py", re.compile(r"\b(?:time|asyncio)\.sleep\(\s*(\d+(?:\.\d+)?)\s*\)"), _S),
    (".rs", re.compile(r"\bsleep\(\s*(?:std::time::|core::time::)?Duration::from_millis\(\s*(\d[\d_]*)\s*\)"), _MS),
    (".rs", re.compile(r"\bsleep\(\s*(?:std::time::|core::time::)?Duration::from_secs(?:_f64)?\(\s*(\d[\d_.]*)\s*\)"), _S),
    (".go", re.compile(r"\btime\.Sleep\(\s*(\d+(?:\.\d+)?)\s*\*\s*time\.Millisecond\s*\)"), _MS),
    (".go", re.compile(r"\btime\.Sleep\(\s*(\d+(?:\.\d+)?)\s*\*\s*time\.Second\s*\)"), _S),
    (".cs", re.compile(r"\b(?:Task\.Delay|Thread\.Sleep)\(\s*(\d[\d_]*)\s*[,)]"), _MS),
)
# A sleep call whose duration is not a literal: counted, not summed.
SLEEP_ANY = {".js": re.compile(r"\bwaitForTimeout\(|\b(?:sleep|delay)\(\s*\w"), ".py": re.compile(r"\b(?:time|asyncio)\.sleep\("),
             ".rs": re.compile(r"\bsleep\(\s*(?:std::time::)?Duration::"), ".go": re.compile(r"\btime\.Sleep\("),
             ".cs": re.compile(r"\b(?:Task\.Delay|Thread\.Sleep)\(")}


def is_test_file(r, text_fn):
    if r.startswith(".github/") or FIXTURE_DIR.search(r):
        return False
    if TEST_FILE.search(r):
        return True
    return r.endswith(".rs") and bool(RUST_TEST_ATTR.search(text_fn()))


ALLOW_MARK = "test-cost: allow"     # a wait the repository accepted, with its reason, on the line or the one above


def _sleeps(ext, code, raw):
    """(line, seconds or None) for each fixed wait in scrubbed test code, and how many carry the allow mark."""
    hits = {}
    for e, rx, unit in SLEEP_RULES:
        if e != ext:
            continue
        for mt in rx.finditer(code):
            ln = code.count("\n", 0, mt.start()) + 1
            hits[(ln, mt.start())] = float(mt.group(1).replace("_", "")) * unit
    rx = SLEEP_ANY.get(ext)
    if rx:
        for mt in rx.finditer(code):
            at = code.count("\n", 0, mt.start()) + 1
            if not any(abs(k[1] - mt.start()) < 40 and k[0] == at for k in hits):
                hits[(at, mt.start())] = None
    ok = lambda ln: ALLOW_MARK in raw[ln - 1] or (ln > 1 and ALLOW_MARK in raw[ln - 2])
    kept = [(k[0], v) for k, v in sorted(hits.items()) if not ok(k[0])]
    return kept, len(hits) - len(kept)


def _file_checks(F, repo):
    root = repo.root
    go_tests = go_par = 0
    for p in repo.files:
        r = rel(root, p)
        if FIXTURE_DIR.search(r):
            repo.skipped_fixtures += 1
            continue
        is_cfg = bool(re.match(r"(playwright|vitest|vite|jest)\.config\.[cm]?[jt]s$", p.name))
        ext = _lang_ext(p)
        is_test = ext in SRC_EXT and is_test_file(r, lambda: scrub(repo.text(p), ext, keep=()))
        if not (is_cfg or is_test):
            continue
        if is_cfg:
            _config_checks(F, r, scrub(repo.text(p), ".js", keep=None).splitlines())
            continue
        code = scrub(repo.text(p), ext, keep=("networkidle",))
        raw = repo.text(p).splitlines()
        lines = code.splitlines()
        if r.endswith("_test.go"):
            go_tests += len(re.findall(r"^func Test\w+\(", code, re.M))
            go_par += code.count("t.Parallel()")
        waits, allowed = _sleeps(ext, code, raw)
        F.allowed_sleeps += allowed
        if waits:
            total = sum(v for _, v in waits if v)
            unsized = sum(1 for _, v in waits if v is None)
            F.add(13, "fixed-sleep", f"{r}:{waits[0][0]}",
                  f"{len(waits)} fixed wait(s) in test code, {total:g} s declared" + (f" (+{unsized} with a computed time)" if unsized else "")
                  + ": wait for the condition, or use a fake clock.", declared=round(total, 3))
        skips = 0
        is_browser = "goto(" in code
        first_skip = 0
        db_hit = 0
        for i, ln in enumerate(lines):
            s = ln.strip()
            if ext != ".rs":
                if "networkidle" in ln and re.search(r"waitUntil|waitForLoadState|goto\(|waitForNavigation", ln):
                    F.add(3, "networkidle", f"{r}:{i + 1}", "`networkidle` waits for a quiet network: measured 620 ms against 188 ms for a load-and-wait.")
                if re.search(r"(chromium|firefox|webkit)\.launch\(", ln):
                    F.add(3, "launch-in-test", f"{r}:{i + 1}", "browser launched inside a test file: launch once per worker.")
                if is_browser and re.search(r"^\s*(for\s*\(|for\s+\w+\s+of\b|.*\.forEach\()", ln) and any(re.search(r"\b(test|it)(\.describe)?\s*\(", x) for x in lines[i + 1:i + 4]):
                    F.add(3, "test-in-loop", f"{r}:{i + 1}", "tests generated in a loop: each one may load the same page; group read-only checks.")
                if re.search(r"\b(beforeEach|beforeAll)\s*\(", ln):
                    win = "\n".join(lines[i:i + 9])
                    if re.search(r"\.goto\(", win) and re.search(r"\.fill\(", win) and re.search(r"pass|user|email|login|sign.?in", "\n".join(raw[i:i + 9]), re.I):
                        F.add(3, "ui-signin-per-test", f"{r}:{i + 1}", "sign-in through the UI in a hook: use a setup project with storageState.")
            if ONLY_RX.search(ln):
                F.add(9, "only", f"{r}:{i + 1}", "`.only` left in a test: the rest of the file never runs.")
            if SKIP_RX.search(ln):
                skips += 1
                first_skip = first_skip or i + 1
            if re.search(r"#\[sqlx::test", ln):
                db_hit += 1
                F.add(7, "sqlx-test-per-test-db", f"{r}:{i + 1}", "`#[sqlx::test]` creates and migrates a database for each test: migrate once into a template.")
            elif DB_RX.search(ln) and any(HOOK_RX.search(x) for x in lines[max(0, i - 8):i]) and not db_hit and not s.startswith(("import", "using", "from", "use ")):
                db_hit += 1
                F.add(7, "db-setup-per-test", f"{r}:{i + 1}", "database create, migrate or container start inside a per-test hook or test body.")
        if skips:
            F.add(9, "skipped-tests", f"{r}:{first_skip}", f"{skips} skipped test marker(s) in this file: tests that never run.")
    if go_tests >= 10 and go_par == 0:
        F.add(4, "go-no-parallel", "*_test.go", f"{go_tests} Go tests and none calls t.Parallel(): tests that wait on I/O run in line.")


# --------------------------------------------------------------------------- browser in a unit test (DL598)
# A unit test must not need a browser. Unit or e2e is decided from the runner configs (test
# directories, include globs, projects), never from the file name alone.

BROWSER_IMPORT = re.compile(r"""(?:\bfrom\s*|\bimport\s*\(?\s*|\brequire\s*\(\s*)['"](?:@playwright/[\w.-]+|playwright(?:-core)?(?:/[\w./-]*)?|puppeteer(?:-core)?(?:/[\w./-]*)?)['"]""")
BROWSER_LAUNCH = re.compile(r"\b(?:chromium|firefox|webkit)\s*\.\s*launch\s*\(")
PW_CFG = re.compile(r"^playwright[\w.-]*\.config\.[cm]?[jt]s$")
UNIT_CFG = re.compile(r"^(?:vitest|jest)[\w.-]*\.(?:config|workspace)\.[cm]?[jt]s$|^vite[\w.-]*\.config\.[cm]?[jt]s$")
DEFAULT_UNIT = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")
JS_EXT = {".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}


def _glob_rx(g: str):
    g = g.strip()
    while g.startswith("./"):
        g = g[2:]
    g = g.lstrip("/")
    out, i = "", 0
    while i < len(g):
        c = g[i]
        if g.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif g.startswith("**", i):
            out += ".*"
            i += 2
        elif c == "*":
            out += "[^/]*"
            i += 1
        elif c == "?" and g[i + 1:i + 2] == "(" and ")" in g[i:]:
            j = g.index(")", i)
            out += "(?:" + "|".join(re.escape(x) for x in g[i + 2:j].split("|")) + ")?"
            i = j + 1
        elif c == "?":
            out += "[^/]"
            i += 1
        elif c == "{" and "}" in g[i:]:
            j = g.index("}", i)
            out += "(?:" + "|".join(re.escape(x) for x in g[i + 1:j].split(",")) + ")"
            i = j + 1
        else:
            out += re.escape(c)
            i += 1
    return re.compile(out + r"(?:/.*)?$" if not re.search(r"\.\w+$|\*$|\)\?$", g) else out + "$")


def _cfg_strings(text: str, key: str):
    """String literals of `key: '...'` or `key: ['...', ...]`, or None when the key is absent."""
    found = None
    for m in re.finditer(r"\b" + key + r"\s*:\s*(\[[^\]]*\]|['\"][^'\"]*['\"])", text):
        found = (found or []) + re.findall(r"['\"]([^'\"]+)['\"]", m.group(1))
    return found


class _Runner:
    """One runner config: where it applies and which files it picks."""

    def __init__(self, kind, cfg_rel, text):
        self.kind = kind
        self.base = cfg_rel.rsplit("/", 1)[0] if "/" in cfg_rel else ""
        self.cfg = cfg_rel
        t = text
        if kind == "pw":
            dirs = _cfg_strings(t, "testDir")
            self.explicit = bool(dirs)
            self.dirs = [self._join(d) for d in (dirs or ["."])]
            self.match = [_glob_rx(g) for g in (_cfg_strings(t, "testMatch") or [])]
            self.ignore = [_glob_rx(g) for g in (_cfg_strings(t, "testIgnore") or [])]
        else:
            inc = _cfg_strings(t, "include") or _cfg_strings(t, "testMatch")
            self.match = [_glob_rx(g) for g in (inc or [])]
            self.ignore = [_glob_rx(g) for g in (_cfg_strings(t, "exclude") or _cfg_strings(t, "testPathIgnorePatterns") or [])]
            roots = _cfg_strings(t, "roots") or _cfg_strings(t, "dir")
            self.dirs = [self._join(d.replace("<rootDir>", ".")) for d in (roots or ["."])]
            self.explicit = False

    def _join(self, d):
        d = d.strip()
        while d.startswith("./"):
            d = d[2:]
        d = d.rstrip("/")
        d = "" if d in ("", ".") else d
        return "/".join(x for x in (self.base, d) if x)

    def covers(self, r):
        """(file is picked by this runner, picked only because nothing narrows it)."""
        for d in self.dirs:
            if d and not (r == d or r.startswith(d + "/")):
                continue
            sub = r[len(d) + 1:] if d else r
            if self.ignore and any(x.search(sub) for x in self.ignore):
                continue
            if self.match:
                if any(x.search(sub) for x in self.match):
                    return True
            elif DEFAULT_UNIT.search(r):
                return True
        return False


def _runners(repo):
    out = []
    for p in repo.files:
        r = rel(repo.root, p)
        if FIXTURE_DIR.search(r) or TEMPLATE_DIR.search(r):
            continue
        txt = None
        if PW_CFG.match(p.name):
            out.append(_Runner("pw", r, scrub(repo.text(p), ".js", keep=None)))
        elif UNIT_CFG.match(p.name):
            txt = scrub(repo.text(p), ".js", keep=None)
            if p.name.startswith("vite.") and not re.search(r"\btest\s*:", txt):
                continue
            out.append(_Runner("unit", r, txt))
        elif p.name == "package.json" and (repo.text(p).count('"jest"') or re.search(r'"(?:test[\w:-]*)"\s*:\s*"[^"]*\b(?:vitest|jest)\b', repo.text(p))):
            if not any(UNIT_CFG.match(q.name) and q.parent == p.parent for q in repo.files):
                out.append(_Runner("unit", r, ""))
    return out


def _browser_unit_checks(F, repo):
    runners = None
    unclear = 0
    for p in repo.files:
        if _lang_ext(p) != ".js" or p.suffix.lower() not in JS_EXT:
            continue
        r = rel(repo.root, p)
        if FIXTURE_DIR.search(r) or TEMPLATE_DIR.search(r) or r.startswith(".github/"):
            continue
        raw = repo.text(p)
        if not raw or not (BROWSER_IMPORT.search(raw) or BROWSER_LAUNCH.search(raw)):
            continue
        imports = scrub(raw, p.suffix.lower(), keep=None).splitlines()      # comments blanked
        calls = scrub(raw, p.suffix.lower(), keep=()).splitlines()          # comments and strings blanked
        hit = next((i + 1 for i in range(len(imports))
                    if BROWSER_IMPORT.search(imports[i]) or (i < len(calls) and BROWSER_LAUNCH.search(calls[i]))), None)
        if hit is None:
            continue
        if runners is None:
            runners = _runners(repo)
        unit = [x for x in runners if x.kind == "unit" and x.covers(r)]
        pw = [x for x in runners if x.kind == "pw" and x.covers(r)]
        pw_default = [x for x in pw if not x.explicit]
        if not TEST_FILE.search(r) and not unit and not pw:
            continue
        if unit and pw and all(x.explicit for x in pw):
            continue                          # e2e: the browser runner's test directory wins
        if unit and not pw:
            F.add(14, "browser-in-unit-test", f"{r}:{hit}",
                  f"test file of a unit test project ({unit[0].cfg}) needs a browser: assert on the rules or the markup without one, "
                  "or move it to e2e. Do not install a browser in the unit job: it passes on a runner that kept a browser cache and fails on a fresh one.",
                  decision="rule")
        elif unit and pw_default:
            F.add(14, "browser-test-runner-unclear", f"{r}:{hit}",
                  f"`{unit[0].cfg}` and `{pw_default[0].cfg}` (no testDir) both pick this file, and it needs a browser: "
                  "set `testDir` or an include that separates unit from e2e, then decide.", decision="judgment")
        elif not unit and not pw and TEST_FILE.search(r):
            unclear += 1
    if unclear:
        F.notes.append(f"{unclear} test file(s) use a browser library and match no unit or e2e runner config: not classed.")


def _config_checks(F, r, lines):
    for i, s in enumerate(lines):
        n = i + 1
        if re.search(r"\bworkers\s*:\s*1\b", s) or re.search(r"workers\s*:.*\?\s*1\s*:", s):
            F.add(4, "workers-1", f"{r}:{n}", "`workers: 1`: tests run one at a time; workers default to half the cores.")
        if re.search(r"fullyParallel\s*:\s*false", s):
            F.add(4, "fully-parallel-off", f"{r}:{n}", "`fullyParallel: false`: tests inside a file run in line.")
        if re.search(r"fileParallelism\s*:\s*false|singleThread\s*:\s*true|singleFork\s*:\s*true|maxWorkers\s*:\s*1\b", s):
            F.add(4, "serial-config", f"{r}:{n}", "test runner set to one worker or thread.")
        if re.search(r"\b(trace|video|screenshot)\s*:\s*['\"]on['\"]", s):
            F.add(12, "trace-video-all", f"{r}:{n}", "trace, video or screenshot recorded for every test: use on-first-retry (or retain-on-failure with no retries).")
        elif re.search(r"\b(trace|video)\s*:\s*['\"]retain-on-failure['\"]", s):
            F.add(12, "trace-retain-on-failure", f"{r}:{n}", "retain-on-failure still records every test (measured 14.9 to 16.1 s against 12 s).")
        mt = re.search(r"\bretries\s*:\s*(.+?)[,}]?\s*$", s) or re.search(r"retryTimes\(\s*(\d+)", s)
        if mt and re.search(r"[1-9]", mt.group(1)) and "forbid" not in s:
            F.add(9, "retries", f"{r}:{n}", "retries above 0: a flake passes on the second try and nobody sees it. Report flaky tests first.")
        if re.search(r"environment\s*:\s*['\"](jsdom|happy-dom)['\"]", s):
            F.add(6, "global-dom-environment", f"{r}:{n}", "whole suite runs in a DOM environment: files that never touch the DOM pay for it (measured 10 s against 3 s for 60 files).")


# --------------------------------------------------------------------------- measured findings

def measure_findings(F: Findings, m: Measure):
    # check 1: runs duplicated per head sha
    groups = defaultdict(list)
    for r in m.runs_all:
        if r.get("event") in ("schedule", "workflow_dispatch", "repository_dispatch") or r.get("conclusion") in ("cancelled", "skipped"):
            continue
        groups[(r.get("name") or r.get("path"), r.get("head_sha"))].append(r)
    # a run whose every job was skipped (a label gate) is not a duplicate run: find them first
    cand = sorted({x["id"] for rs in groups.values() if len(rs) > 1 for x in rs if "id" in x})
    todo = [i for i in cand if i not in m.run_jobs][:SKIP_CHECK_CALLS]
    reqs = [(f"repos/{m.slug}/actions/runs/{i}/jobs?per_page=100", f"jobs of run {i} (skipped check)") for i in todo]
    for i, d in zip(todo, m.get_many(reqs)):
        if d is not None:
            m.run_jobs[i] = d.get("jobs", [])
    left = [i for i in cand if i not in m.run_jobs]
    if left:
        m.missing.append(f"skipped-job check: {len(left)} duplicate candidate run(s) not checked")
    all_skipped = {i for i, js in m.run_jobs.items() if js and all(j.get("conclusion") == "skipped" for j in js)}
    skipped_runs = defaultdict(list)
    for key, rs in groups.items():
        for x in rs:
            if x.get("id") in all_skipped:
                skipped_runs[key[0]].append(x["id"])
    groups = {k: [x for x in rs if x.get("id") not in all_skipped] for k, rs in groups.items()}
    for name, ids in sorted(skipped_runs.items(), key=lambda kv: str(kv[0])):
        F.add(1, "all-jobs-skipped-runs", f"workflow {name}, e.g. run {min(ids)}",
              f"{len(ids)} run(s) had every job skipped (for example a label gate). They are harmless: no job ran. They look like extra CI runs, but they are not duplicates and are not counted as such. Decided by rule.",
              decision="rule")
    per_wf = defaultdict(list)
    for (name, sha), rs in sorted(groups.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        if len(rs) > 1:
            walls = sorted(secs(x.get("run_started_at") or x.get("created_at"), x.get("updated_at")) or 0.0 for x in rs)
            per_wf[name].append((sha, sum(walls[:-1]), sorted({x.get("event") for x in rs})))
    for name, items in sorted(per_wf.items(), key=lambda kv: str(kv[0])):
        extra = med([e for _, e, _ in items])
        events = sorted({ev for _, _, evs in items for ev in evs})
        F.add(1, "run-duplicated-per-sha", f"workflow {name}: {len(items)} head sha(s), e.g. {items[0][0][:7]}",
              f"same workflow ran more than once on one head sha (events: {', '.join(events)}).", seconds=extra)
    # check 9: reruns and failed-then-passed
    reruns = [r for r in m.pr + m.default + m.runs_all if (r.get("run_attempt") or 1) > 1]
    seen = {}
    for r in reruns:
        seen[r["id"]] = r
    if seen:
        total = sum(secs(r.get("run_started_at"), r.get("updated_at")) or 0.0 for r in seen.values())
        ids = sorted(seen)[-3:]
        F.add(9, "reruns", "runs " + ", ".join(str(i) for i in ids),
              f"{len(seen)} recent run(s) needed a re-run (run_attempt above 1): flake or real failure; each re-run costs a whole run.",
              seconds=round(total, 1), count=len(seen))
    by_sha = defaultdict(set)
    for r in m.runs_all + m.pr + m.default:
        by_sha[(r.get("name"), r.get("head_sha"))].add(r.get("conclusion"))
    fp = sorted((k for k, v in by_sha.items() if {"failure", "success"} <= v), key=str)
    if fp:
        F.add(9, "failed-then-passed", f"workflow {fp[0][0]}, head {str(fp[0][1])[:7]}",
              f"{len(fp)} head sha(s) failed and later passed in another run: possible flake.", count=len(fp))
    # check 10: shards
    for (path, base), gains in sorted(m.shard_gain.items()):
        g = med(gains)
        fx = med(m.shard_fixed.get((path, base), []))
        if g is not None and g >= 5:
            F.add(10, "uneven-shards", f"{path} job {base}",
                  f"slowest shard is {g} s above the mean" + (f"; fixed cost is about {round(fx * 100)}% of a shard" if fx is not None else "") + ".",
                  seconds=g)
    # check 2: caches
    c = m.caches
    if c:
        items = c.get("actions_caches", []) or []
        total = c.get("total_count")
        size = sum(x.get("size_in_bytes", 0) for x in items)
        if size > 9 * 1024 ** 3:
            F.add(2, "cache-near-limit", "caches", f"listed caches total {size / 1024 ** 3:.1f} GB: near the 10 GB default limit, so entries are evicted.")
        for x in items[:3]:
            if x.get("size_in_bytes", 0) > 2 * 1024 ** 3:
                F.add(2, "cache-too-large", f"cache {x.get('key', '')[:60]}", f"cache of {x['size_in_bytes'] / 1024 ** 3:.1f} GB: restore plus save may cost more than the work it saves.")
        d = m.default_branch
        refs = {x.get("ref") for x in items}
        if items and f"refs/heads/{d}" not in refs and all(str(r).startswith("refs/pull/") for r in refs if r):
            F.add(2, "no-cache-saved-on-default", "caches", f"every listed cache was saved by a pull request; none by {d}: each new PR may start cold.")
    # workflows that take long: critical path note for the biggest measured wall
    for label in ("pr", "default"):
        for row in m.rows[label][:2]:
            if row["chain_s"] and row["wall_s"] and row["chain_s"] < row["wall_s"] * 0.5:
                F.add(0, "queue-dominates", f"{label} workflow {row['workflow']}",
                      f"needs chain {row['chain_s']} s is under half of wall {row['wall_s']} s: queue or waiting dominates.", seconds=None)




# --------------------------------------------------------------------------- test reports

def _num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _junit(root, file):
    out = []
    for tc in root.iter("testcase"):
        t = _num(float(tc.get("time"))) if (tc.get("time") or "").replace(".", "", 1).isdigit() else None
        if t is not None:
            name = " ".join(x for x in (tc.get("classname"), tc.get("name")) if x)
            out.append((t, name, tc.get("file") or tc.get("classname") or file))
    return out


def _playwright(node, file, out):
    for sp in node.get("specs", []) or []:
        for t in sp.get("tests", []) or []:
            ds = [_num(r.get("duration")) for r in t.get("results", []) or []]
            if any(d is not None for d in ds):
                out.append((sum(d for d in ds if d is not None) / 1000.0, sp.get("title", ""), sp.get("file") or file))
    for sub in node.get("suites", []) or []:
        _playwright(sub, sub.get("file") or file, out)


def _vitest(data, file):
    out = []
    for tr in data.get("testResults", []) or []:
        for a in tr.get("assertionResults", []) or []:
            d = _num(a.get("duration"))
            if d is not None:
                out.append((d / 1000.0, a.get("fullName") or a.get("title", ""), tr.get("name") or file))
    return out


def read_reports(d: Path, root: Path):
    """Slowest tests from JUnit XML, Playwright JSON and Vitest or Jest JSON under `d`."""
    rep = {"dir": str(d), "files_read": 0, "files_skipped": [], "tests": 0, "total_s": 0.0, "slowest": [], "slowest_files": []}
    if not d.is_dir():
        rep["files_skipped"].append(f"{d}: not a folder")
        return rep
    tests, budget = [], MAX_REPORT_BYTES
    names = sorted(x for x in d.rglob("*") if x.is_file() and x.suffix.lower() in (".xml", ".json"))
    for n, p in enumerate(names):
        label = p.relative_to(d).as_posix()
        if n >= MAX_REPORT_FILES or p.stat().st_size > budget:
            rep["files_skipped"].append(f"{label}: over the size or count limit")
            continue
        budget -= p.stat().st_size
        try:
            if p.suffix.lower() == ".xml":
                got = _junit(ET.parse(p).getroot(), label)
            else:
                data = json.loads(p.read_text("utf-8", "replace"))
                got = []
                if isinstance(data, dict) and "suites" in data:
                    _playwright(data, label, got)
                elif isinstance(data, dict) and "testResults" in data:
                    got = _vitest(data, label)
        except (ET.ParseError, ValueError, OSError):
            rep["files_skipped"].append(f"{label}: not readable")
            continue
        if got:
            rep["files_read"] += 1
            tests += got
        else:
            rep["files_skipped"].append(f"{label}: no test times found")

    def short(f):
        try:
            return Path(f).resolve().relative_to(root).as_posix()
        except (ValueError, OSError):
            return str(f)
    tests.sort(key=lambda t: (-t[0], t[1], str(t[2])))
    per_file = defaultdict(lambda: [0.0, 0])
    for t, _, f in tests:
        per_file[short(f)][0] += t
        per_file[short(f)][1] += 1
    rep["tests"] = len(tests)
    rep["total_s"] = round(sum(t for t, _, _ in tests), 1)
    rep["slowest"] = [{"s": round(t, 2), "test": nm[:90], "file": short(f)} for t, nm, f in tests[:15]]
    rep["slowest_files"] = [{"s": round(v[0], 1), "tests": v[1], "file": k}
                            for k, v in sorted(per_file.items(), key=lambda kv: (-kv[1][0], kv[0]))[:8]]
    return rep


# --------------------------------------------------------------------------- output

def ranked(items, m):
    """Severity first, then seconds (measured, or declared for fixed waits), then a fixed
    order. Findings under a template or example folder are returned apart, not ranked."""
    seen, ranked_, apart = set(), [], []
    for it in items:
        it["severity"] = severity(it, m)
    for it in sorted(items, key=lambda x: (SEV.index(x["severity"]), -(x["seconds"] if x["seconds"] is not None else x["declared_s"] or 0.0),
                                           x["check"], x["where"], x["rule"])):
        key = (it["rule"], it["where"])
        if key in seen:
            continue
        seen.add(key)
        it.pop("_wf", None)
        it.pop("_count", None)
        if it.get("decision") is None:
            it.pop("decision", None)
        (apart if TEMPLATE_DIR.search(it["where"].split(":")[0]) else ranked_).append(it)
    for n, it in enumerate(ranked_, 1):
        it["rank"] = n
    return ranked_, apart


def long_steps(m: Measure):
    """Per job, the steps with a median over LONG_STEP_S, and where else the same step name runs.
    Matrix children of one job count as one job (the slowest median). Measured only."""
    per, where = defaultdict(dict), defaultdict(dict)
    plain = {(p, re.sub(r"\s*\(.*\)$", "", jn)) for (p, jn, _) in m.step_times if " / " not in jn}
    by_name = defaultdict(set)
    for p, j in plain:
        by_name[j].add(p)
    for (path, jn, sn), vals in sorted(m.step_times.items()):
        if sn in SKIP_STEPS or not sn:
            continue
        md = med(vals)
        if md is None:
            continue
        job = re.sub(r"\s*\(.*\)$", "", jn.split(" / ")[-1])
        if " / " in jn and len(by_name.get(job, ())) == 1:   # a reusable workflow called from another file: the same job
            path = next(iter(by_name[job]))
        where[sn][(path, job)] = max(md, where[sn].get((path, job), 0.0))
        if md > LONG_STEP_S:
            per[(path, job)][sn] = max(md, per[(path, job)].get(sn, 0.0))
    rows = []
    for (path, job), steps in per.items():
        items = [{"step": sn[:60], "s": round(sec, 1),
                  "also_in": [{"workflow": p, "job": j, "s": round(v, 1)} for (p, j), v in sorted(where[sn].items()) if (p, j) != (path, job)]}
                 for sn, sec in sorted(steps.items(), key=lambda kv: (-kv[1], kv[0]))]
        rows.append({"workflow": path, "job": job, "steps": items})
    rows.sort(key=lambda r: (-r["steps"][0]["s"], r["workflow"], r["job"]))
    return rows


def build_report(repo: Repo, m: Measure | None, F: Findings, notes: list[str], slug, reports):
    items, apart = ranked(F.items, m)
    dropped = max(0, len(items) - JSON_MAX_FINDINGS)
    by_rule = defaultdict(int)
    for it in apart:
        by_rule[it["rule"]] += 1
    sleeps = [f for f in items if f["rule"] == "fixed-sleep"]
    rep = {"schema": SCHEMA, "repo": slug, "gh_used": bool(m and m.calls), "api_calls": m.calls if m else 0,
           "workflows_read": len([w for w in repo.workflows if w.ok]),
           "workflows_unparsed": sorted(w.path for w in repo.workflows if not w.ok),
           "not_collected": sorted(set(notes + F.notes + (m.missing if m else []))),
           "fixtures_skipped": repo.skipped_fixtures,
           "files_read": len(repo.files), "files_over_cap": repo.files_over_cap,
           "fixed_sleeps": {"files": len(sleeps), "declared_s": round(sum(f["declared_s"] or 0 for f in sleeps), 1),
                           "allowed": F.allowed_sleeps},
           "findings": items[:JSON_MAX_FINDINGS], "findings_dropped": dropped,
           "templates_apart": {"count": len(apart), "by_rule": dict(sorted(by_rule.items())),
                               "sample": [{"rule": f["rule"], "where": f["where"]} for f in apart[:10]]}}
    if reports is not None:
        rep["reports"] = reports
    if m:
        rep["measure"] = {"default_branch": m.default_branch, **{k: v[:12] for k, v in m.rows.items()},
                          "slowest_jobs": [{"s": round(s, 1), "workflow": w, "job": j, "run": r, "sample": lb}
                                           for s, w, j, r, lb in sorted(m.slow_jobs, key=lambda t: (-t[0], t[1], t[2]))[:8]],
                          "slowest_steps": [{"s": round(s, 1), "workflow": w, "job": j, "step": st[:60], "run": r, "sample": lb}
                                            for s, w, j, st, r, lb in sorted(m.slow_steps, key=lambda t: (-t[0], t[1], t[2], t[3]))[:8]]}
        rep["long_steps"] = {"over_s": LONG_STEP_S, "jobs": long_steps(m)}
        if m.caches:
            cs = m.caches.get("actions_caches", []) or []
            rep["caches"] = {"total_count": m.caches.get("total_count"), "listed": len(cs),
                             "listed_bytes": sum(x.get("size_in_bytes", 0) for x in cs),
                             "largest": [{"key": x.get("key", "")[:60], "ref": x.get("ref"), "bytes": x.get("size_in_bytes")} for x in cs[:5]]}
    return rep


def fmt_s(x):
    if x is None:
        return "?"
    return f"{int(x // 60)}m{int(x % 60):02d}s" if x >= 120 else f"{x:.0f}s"


def markdown(rep, top):
    L_ = ["# CI audit (ci_audit.py)", ""]
    L_.append(f"Repo: {rep['repo'] or 'unknown'} | workflows read: {rep['workflows_read']} | gh calls: {rep['api_calls']}")
    if rep.get("files_over_cap"):
        L_.insert(1, f"!! FILE CAP HIT: {rep['files_over_cap']} file(s) were NOT read ({rep['files_read']} were). "
                     "Checks that scan files (fixed sleeps, skipped tests, build output paths, workflows past the cap) "
                     "can miss findings, so an absent finding is not a clean result. Raise it with --max-files N.")
        L_.insert(2, "")
    if rep["workflows_unparsed"]:
        L_.append("Unparsed: " + ", ".join(rep["workflows_unparsed"][:5]))
    nc = rep["not_collected"]
    L_ += ["", "## Not collected"] + ([f"- {x}" for x in nc[:10]] + ([f"- ... {len(nc) - 10} more"] if len(nc) > 10 else []) if nc else ["- nothing"])
    ms = rep.get("measure")
    if ms:
        L_ += ["", "## Step 0: measure (wall / job sum / needs chain / queue median, max)"]
        for label, title in (("pr", "pull requests"), ("default", f"default branch ({ms['default_branch']})"),
                             ("failed_or_rerun", "failed or re-run")):
            rows = ms[label]
            if not rows:
                L_.append(f"- {title}: no sample")
                continue
            for r in rows[:4]:
                L_.append(f"- {title}: {r['workflow']}: wall {fmt_s(r['wall_s'])}, sum {fmt_s(r['job_sum_s'])}, chain {fmt_s(r['chain_s'])}, queue {fmt_s(r['queue_med_s'])}/{fmt_s(r['queue_max_s'])} ({r['runs']} run(s), e.g. {r['run_ids'][0]})")
        L_.append("- Only jobs on the needs chain shorten wall time.")
        if ms["slowest_jobs"]:
            L_ += ["", "## Slowest jobs and steps"]
            L_ += [f"- job {x['s']:.0f}s {x['workflow']} / {x['job']} (run {x['run']}, {x['sample']})" for x in ms["slowest_jobs"][:4]]
            L_ += [f"- step {x['s']:.0f}s {x['job']} / {x['step']} (run {x['run']})" for x in ms["slowest_steps"][:5]]
    ls = (rep.get("measure") and rep.get("long_steps")) or None
    if ls:
        L_ += ["", f"## Steps over {ls['over_s']:g} s per job (median of the sampled runs; matrix children merged)"]
        if not ls["jobs"]:
            L_.append("- none")
        n = 0
        for j in ls["jobs"]:
            for st in j["steps"]:
                if n >= LONG_STEP_ROWS:
                    break
                n += 1
                also = st["also_in"]
                rep_ = f"; same step also in {len(also)} job(s): " + ", ".join(f"{a['job']} {a['s']:.0f}s" for a in also[:3]) if also else ""
                L_.append(f"- {st['s']:.0f}s {j['job']} / {st['step']}{rep_}")
        hidden = sum(len(j["steps"]) for j in ls["jobs"]) - n
        if hidden > 0:
            L_.append(f"- ... {hidden} more in the JSON")
        if ls["jobs"]:
            L_.append("- Not decided by rule. For each step ask: needed, cached, duplicated?")
    ch = rep.get("caches")
    if ch:
        L_ += ["", f"## Caches: {ch['total_count']} total, {ch['listed']} listed, {ch['listed_bytes'] / 1024 ** 2:.0f} MB"]
        L_ += [f"- {x['bytes'] / 1024 ** 2:.0f} MB {x['key']} ({x['ref']})" for x in ch["largest"][:3]]
    rp = rep.get("reports")
    if rp:
        L_ += ["", f"## Test reports: {rp['tests']} tests in {rp['files_read']} file(s), {fmt_s(rp['total_s'])} summed"]
        L_ += [f"- {x['s']:.2f}s {x['test']} ({x['file']})" for x in rp["slowest"][:10]]
        L_ += [f"- file {x['s']:.0f}s, {x['tests']} tests: {x['file']}" for x in rp["slowest_files"][:3]]
        L_ += [f"- skipped: {x}" for x in rp["files_skipped"][:3]]
    fs = rep["fixed_sleeps"]
    if fs["files"]:
        L_ += ["", f"## Fixed sleeps in tests: {fs['files']} file(s), {fs['declared_s']:g} s declared in total (computed waits not summed; {fs['allowed']} marked `test-cost: allow` left out)"]
    L_ += ["", "## Findings, ranked (severity | check | where | seconds | text)"]
    for f in rep["findings"][:top]:
        sec = f"{f['seconds']:.0f}s" if f["seconds"] is not None else (f"decl {f['declared_s']:g}s" if f["declared_s"] is not None else "-")
        crit = {True: " [critical path]", False: " [off critical path]", None: ""}[f["critical"]]
        tag = f" [{f['decision']}]" if f.get("decision") else ""
        L_.append(f"{f['rank']}. {f['severity']} c{f['check']} {f['where']} | {sec} | {f['text']}{crit}{tag}")
    rest = len(rep["findings"]) - top
    if rest > 0 or rep["findings_dropped"]:
        L_.append(f"... {max(rest, 0) + rep['findings_dropped']} more in the JSON")
    ta = rep["templates_apart"]
    if ta["count"]:
        L_ += ["", f"## Template or example folders (listed apart, not ranked): {ta['count']}"]
        L_ += [f"- {k}: {v}" for k, v in list(ta["by_rule"].items())[:8]]
    L_ += ["", "[judgment] marks a finding the rules cannot decide: the model or a person decides. Check 8 (tests that add no proof) needs judgment: no rule covers it."]
    if len(L_) > MD_MAX_LINES:
        L_ = L_[:MD_MAX_LINES - 1] + ["... output cut at the line limit; see the JSON"]
    return "\n".join(L_)


def default_json(slug, root: Path):
    name = re.sub(r"[^A-Za-z0-9._-]+", "-", (slug or root.name).replace("/", "-")).strip("-") or "repo"
    return os.path.join(tempfile.gettempdir(), f"ci-audit-{name}.json")


def gate_view(rep):
    """The CI report's findings in the shape the shared gate and SARIF writer read (DL626)."""
    out = []
    for f in rep.get("findings", []):
        loc = str(f.get("where", ""))
        m = re.match(r"^(.*?):(\d+)$", loc)
        file, line = (m.group(1), int(m.group(2))) if m else (loc, 0)
        fid = ac.finding_id(f["rule"], file, f.get("text", ""))
        out.append({"id": fid, "rule": f["rule"], "sev": f.get("severity", "P2"), "file": file, "line": line,
                    "msg": f.get("text", ""), "snippet": f.get("text", ""), "n": 1})
    return {"findings": out}


def main(argv=None, gh=None):
    ap = argparse.ArgumentParser(description="CI optimization audit collector (read-only).")
    ap.add_argument("--root", default=".")
    ap.add_argument("--repo", help="OWNER/NAME; default from the origin remote")
    ap.add_argument("--no-gh", action="store_true", help="files only")
    ap.add_argument("--reports", metavar="DIR", help="folder with JUnit XML, Playwright or Vitest JSON: list the slowest tests")
    ap.add_argument("--json", help="JSON path, or - for stdout (default: <tmp>/ci-audit-<repo>.json)")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--max-files", type=int, default=None, help=f"most files to read (default {MAX_FILES}); the report says when it is hit")
    ap.add_argument("--max-calls", type=int, default=30)
    ap.add_argument("--timeout", type=float, default=100.0, help="seconds for all gh calls together")
    ac.add_gate_args(ap)
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    t0 = time.monotonic()
    repo = Repo(root, a.max_files)
    notes = []
    if repo.truncated:
        notes.append(f"files: only the first {repo.max_files} files were read, {repo.files_over_cap} not read")
    if not repo.workflows:
        notes.append("files: no workflow file found")
    slug = a.repo or detect_repo(root)
    m = None
    if a.no_gh:
        notes.append("gh: skipped (--no-gh): no run times, queue, reruns or caches")
    elif not slug:
        notes.append("gh: no GitHub repository found (no origin remote): no run times, queue, reruns or caches")
    else:
        m = Measure(gh or real_gh, slug, a.max_calls, t0 + a.timeout)
        m.collect({w.path: w for w in repo.workflows if w.ok})
    live = m if m and m.calls and not m.dead else None
    F = run_checks(repo, live)
    if m and not m.dead:
        measure_findings(F, m)
    if a.reports:
        reports = read_reports(Path(a.reports), root)
    else:
        reports = None
        notes.append("test times, flaky or skipped counts: not collected (no --reports)")
    notes.append("touched folders of recent PRs and check 8: not collected")
    if m and m.dead:
        notes += m.missing
    rep = build_report(repo, m if m and not m.dead else None, F, notes, slug, reports)
    if m and m.dead:
        rep["gh_used"] = False
    data = json.dumps(rep, indent=1, sort_keys=True)
    out = a.json or default_json(slug, root)
    gate = gate_view(rep)
    if out == "-":
        print(data)
        return ac.finish_gate(gate, a, "luismc-audits ci", out=sys.stderr)
    Path(out).write_text(data + "\n", "utf-8")
    print(markdown(rep, a.top))
    print(f"\nJSON: {out}")
    return ac.finish_gate(gate, a, "luismc-audits ci")


if __name__ == "__main__":
    sys.exit(main())
