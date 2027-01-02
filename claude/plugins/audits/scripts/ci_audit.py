#!/usr/bin/env python3
"""CI optimization audit collector (DL588).

One deterministic pass that does all the collecting for the ci-optimization-audit
skill. The agent reads the short output and judges; it does not grep or call gh.

    python3 ci_audit.py [--root DIR] [--repo OWNER/NAME] [--no-gh]
                        [--json FILE|-] [--top N] [--max-calls N] [--timeout S]

Output: a short markdown summary on stdout (at most 150 lines) and one compact
ranked JSON (default: <tmp>/ci-audit.json; `--json -` prints it instead).

Measuring (step 0, `gh api` only): wall time, job sum, longest `needs` chain and
queue time per workflow, for pull-request runs, default-branch runs and
failed or re-run runs, kept apart; slowest jobs and steps; runs duplicated per
head sha; reruns; cache list and sizes.
Detecting (files only, no gh needed): the rule part of the 12 checks in the
DL584 research (triggers, concurrency, matrices, repeated commands, build flags,
worker settings, loops, networkidle, trace and video, tools compiled in CI, per-test
database setup, retries, skips, .only).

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
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median

SCHEMA = 1
MD_MAX_LINES = 150
JSON_MAX_FINDINGS = 80
SKIP_DIRS = {".git", "node_modules", "target", "dist", "build", "vendor", ".venv", "venv",
             "bin", "obj", ".next", ".turbo", "__pycache__", "coverage", "out"}
MAX_FILE = 400_000
MAX_FILES = 6000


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


# --------------------------------------------------------------------------- repo files

class Repo:
    def __init__(self, root: Path):
        self.root = root
        self.files: list[Path] = []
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
        self.files = keep[:MAX_FILES]
        self.truncated = len(keep) > MAX_FILES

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
        self.slow_jobs, self.slow_steps = [], []
        self.chain_jobs: dict[str, set] = {}
        self.shard_gain: dict[str, list] = defaultdict(list)
        self.shard_fixed: dict[str, list] = defaultdict(list)

    def get(self, path, what):
        if self.dead:
            return None
        if self.calls >= self.max_calls:
            self.missing.append(f"{what}: call cap {self.max_calls} reached")
            return None
        if time.monotonic() > self.deadline:
            self.missing.append(f"{what}: time limit reached")
            return None
        self.calls += 1
        try:
            return self.gh(path)
        except GhError as e:
            self.missing.append(f"{what}: {e}")
            if self.calls == 1 or "not installed" in str(e) or "auth" in str(e).lower():
                self.dead = True
            return None

    def collect(self, workflows: dict[str, Workflow], n_pr=50, jobs_cap=(6, 4, 4)):
        r = self.slug
        info = self.get(f"repos/{r}", "repository info")
        self.default_branch = (info or {}).get("default_branch") or "main"
        if self.dead:
            return
        def runs(q, what):
            d = self.get(f"repos/{r}/actions/runs?{q}", what)
            return [x for x in (d or {}).get("workflow_runs", []) if isinstance(x, dict)]
        self.pr = runs(f"event=pull_request&status=completed&per_page={n_pr}", "pull-request runs")
        self.default = runs(f"branch={self.default_branch}&event=push&status=completed&per_page=30", "default-branch runs")
        self.runs_all = runs("status=completed&per_page=100", "recent runs (duplicates)")
        self.caches = self.get(f"repos/{r}/actions/caches?per_page=100&sort=size_in_bytes&direction=desc", "caches")
        pool = {x["id"]: x for x in self.pr + self.default + self.runs_all if "id" in x}
        bad = sorted((x for x in pool.values() if x.get("conclusion") in ("failure", "timed_out") or (x.get("run_attempt") or 1) > 1),
                     key=lambda x: (x.get("created_at") or "", x["id"]), reverse=True)
        ok = lambda xs: [x for x in xs if x.get("conclusion") == "success" and (x.get("run_attempt") or 1) == 1]
        for label, sample, cap in (("pr", ok(self.pr), jobs_cap[0]), ("default", ok(self.default), jobs_cap[1]),
                                   ("failed_or_rerun", bad, jobs_cap[2])):
            self._jobs_for(label, sample, cap, workflows)

    def _jobs_for(self, label, sample, cap, workflows):
        per_wf = defaultdict(int)
        chosen = []
        for x in sorted(sample, key=lambda x: (x.get("created_at") or "", x["id"]), reverse=True):
            key = x.get("path") or x.get("name")
            if per_wf[key] < 2 and len(chosen) < cap:
                per_wf[key] += 1
                chosen.append(x)
        rows = []
        for run in chosen:
            att = run.get("run_attempt") or 1
            d = self.get(f"repos/{self.slug}/actions/runs/{run['id']}/attempts/{att}/jobs?per_page=100", f"jobs of run {run['id']}")
            if d is None:
                continue
            row = self._row(label, run, d.get("jobs", []), workflows)
            if row:
                rows.append(row)
        agg = defaultdict(list)
        for r in rows:
            agg[r["workflow"]].append(r)
        out = []
        for wfname, rs in agg.items():
            out.append({"workflow": wfname, "runs": len(rs), "run_ids": [r["run_id"] for r in rs],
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
        return {"workflow": wfname, "run_id": run["id"], "wall_s": round(wall, 1) if wall is not None else None,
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

    def critical(self, path, job):
        if path not in self.chain_jobs:
            return None
        return job["id"] in self.chain_jobs[path]


# --------------------------------------------------------------------------- checks

class Findings:
    def __init__(self, measure: Measure | None):
        self.items: list[dict] = []
        self.m = measure

    def add(self, check, rule, where, text, seconds=None, critical=None, prio=1):
        self.items.append({"check": check, "rule": rule, "where": where, "seconds": seconds,
                           "critical": critical, "text": text, "prio": prio})

    def step(self, check, rule, cmd_or_step, text, prio=1, file=None, line=None, wf=None, job=None, step=None):
        sec = crit = None
        if wf is not None and self.m is not None and step is not None:
            sec = self.m.step_seconds(wf.path, job, step)
            crit = self.m.critical(wf.path, job)
        self.add(check, rule, f"{file}:{line}", text, sec, crit, prio)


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
                  "push has no branch filter next to pull_request: each PR commit runs twice.", prio=0)
        if "merge_group" in wf.triggers and "push" in wf.triggers:
            F.add(1, "merge-group-and-push", f"{wf.path}:{wf.trigger_ln['merge_group']}",
                  "merge_group and push both run: the merged tree may run twice.")
        job_conc = any(j["m"].get("concurrency") for j in wf.jobs)
        if pr and not conc and not job_conc:
            F.add(1, "no-concurrency", f"{wf.path}:{wf.trigger_ln['pull_request']}",
                  "no concurrency group: a new push to a PR does not cancel the older run.")
        elif isinstance(conc, dict) and str(conc.get("cancel-in-progress", "")).lower() == "true" and push is not None:
            F.add(1, "cancel-applies-to-main", f"{wf.path}:{conc.ln.get('cancel-in-progress', 1)}",
                  "cancel-in-progress is true for push too: check it cannot cancel a main or deploy run.", prio=2)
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
                      seconds=m.job_seconds(wf.path, job) if m else None, critical=m.critical(wf.path, job) if m else None)
            # check 5: every shard builds
            if isinstance(mat, dict) and any(re.search(r"shard", str(k), re.I) for k in mat):
                for step in job["steps"]:
                    for ln, c in step_cmds(step):
                        if re.match(r"^(cargo\s+build|npm\s+run\s+build|pnpm(\s+run)?\s+build|yarn\s+build|dotnet\s+build|go\s+build)\b", c):
                            F.step(5, "shard-builds", c, f"every shard runs `{c[:60]}`: build once and share the output.",
                                   file=wf.path, line=ln, wf=wf, job=job, step=step)
            # check 2: cache keys
            for step in job["steps"]:
                if re.match(r"actions/cache(/(save|restore))?@", step["uses"]):
                    _cache_step(F, wf, job, step)
                if step["uses"].startswith("actions/cache") and re.search(r"ms-playwright", str(step["with"].get("path", ""))):
                    F.step(12, "playwright-browser-cache", "", "caching Playwright browsers: restore takes about as long as the download.",
                           file=wf.path, line=step["line"], wf=wf, job=job, step=step)
            # check 11
            for step in job["steps"]:
                for ln, c in step_cmds(step):
                    if re.search(r"--affected\b", c):
                        depths = [str(s["with"].get("fetch-depth", "")) for s in job["steps"] if s["uses"].startswith("actions/checkout")]
                        if not depths or any(d in ("", "1") for d in depths):
                            F.step(11, "affected-shallow-clone", c, "`--affected` with a shallow clone treats every package as changed.",
                                   file=wf.path, line=ln, wf=wf, job=job, step=step)
            # check 9: continue-on-error on a test step or job
            for step in job["steps"]:
                coe = str(step["m"].get("continue-on-error", "")).lower() == "true"
                txt = step["name"] + " " + step["run"]
                if coe and re.search(r"\b(test|spec|e2e|playwright|vitest|jest|pytest)\b", txt, re.I):
                    F.step(9, "continue-on-error-test", "", "a test step has continue-on-error: its failure does not fail the run.",
                           file=wf.path, line=step["m"].ln.get("continue-on-error", step["line"]), wf=wf, job=job, step=step, prio=0)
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
    _file_checks(F, repo)
    return F


def _cache_step(F, wf, job, step):
    w = step["with"]
    key = str(w.get("key", ""))
    path = str(w.get("path", ""))
    restore = bool(w.get("restore-keys"))
    ln = step["m"].ln.get("with", step["line"])
    if re.search(r"runner\.name|github\.run_id|github\.run_number", key) or (re.search(r"github\.sha", key) and not restore):
        F.step(2, "cache-key-cannot-hit", "", "cache key holds a runner name, run id or commit with no restore-keys: it cannot hit.",
               file=wf.path, line=ln, wf=wf, job=job, step=step)
    elif re.search(r"hashFiles\(", key) and not re.search(r"github\.sha|rustc|toolchain|matrix\.", key) \
            and re.search(r"(^|[\s/])(target|build|\.turbo|\.next/cache|\.cache|obj|bin)(/|\s|$)", path + " "):
        F.step(2, "cache-frozen-key", "", "build-output cache keyed only by a lockfile hash: an exact hit is never saved again, so it goes stale.",
               file=wf.path, line=ln, wf=wf, job=job, step=step)
    if re.search(r"(^|[\s/])target(/|\s|$)", path + " ") and "cargo" in wf.text:
        F.step(2, "cache-whole-target", "", "whole cargo target folder cached: workspace crates rebuild after checkout and old output is never pruned.",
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
            F.step(2, "eslint-cache-metadata", cmd, "ESLint --cache with the default metadata strategy: useless after checkout (new file times). Never cache typed rules.", **kw)
        if re.search(r"\btouch\s+-[dt]\b|restore-mtime", cmd):
            F.step(2, "fixed-file-times", cmd, "file times are set by hand: a Go or cargo cache can give a false green.", **kw)
        # check 4
        for rx, what in ((r"--runInBand|\s-i(\s|$)", "--runInBand"), (r"--maxWorkers[= ]1\b", "--maxWorkers=1"),
                         (r"--test-threads[= ]1\b", "--test-threads=1"), (r"\bgo\s+test\b.*\s-p[= ]1\b", "go test -p 1"),
                         (r"--workers[= ]1\b", "--workers=1"), (r"--no-file-parallelism", "--no-file-parallelism"),
                         (r"-parallel[= ]1\b", "-parallel 1")):
            if re.search(rx, cmd):
                F.step(4, "serial-tests", cmd, f"`{what}` runs tests one after another: check the cores are idle, then raise it.", **kw)
        if re.search(r"\bdotnet\s+test\b.*(-m:1|--maxcpucount[= ]1)", cmd):
            F.step(4, "serial-tests", cmd, "dotnet test with one CPU.", **kw)
        # check 5
        if re.match(r"^cargo\s+check\b", cmd):
            if any(re.match(r"^cargo\s+clippy\b", o["cmd"]) for o in by_job.get((c["wf"].path, c["job"]["id"]), []) if c["job"]):
                F.step(5, "check-then-clippy", cmd, "`cargo check` runs in the same job as `cargo clippy`: clippy covers it (measured 23.1 s against 15.4 s).", **kw)
        # check 12
        if re.match(r"^(cargo\s+install|go\s+install)\b", cmd) and c["wf"]:
            F.step(12, "tool-compiled-in-ci", cmd, "tool compiled in CI: use a pinned prebuilt binary with a checksum (measured 3 min 40 s for cargo-nextest).", **kw)
        if re.search(r"\bplaywright\s+install\b", cmd):
            rest = cmd.split("install", 1)[1]
            names = [w for w in re.findall(r"\b(chromium|firefox|webkit|chrome|msedge)\b", rest)]
            if not names or len(set(names)) > 1:
                F.step(12, "all-browsers", cmd, "installs every browser engine (or more than one): install only the engines the promise needs.", **kw)
            elif names == ["chromium"] and "--only-shell" not in rest:
                F.step(12, "chromium-full", cmd, "installs full Chromium: `--only-shell` is enough for headless runs.", prio=2, **kw)
        if re.search(r"--trace[= ]on\b|--video[= ]on\b", cmd):
            F.step(12, "trace-video-all", cmd, "trace or video recorded for every test.", **kw)
        # check 11
        if re.search(r"\bgo\s+test\b", cmd) and re.search(r"-count[= ]1\b|-shuffle", cmd):
            F.step(11, "go-cache-off", cmd, "`-count=1` or `-shuffle` switches Go's test cache off.", prio=2, **kw)
        # check 9
        if re.search(r"--retries[= ]([1-9])", cmd) or re.search(r"\b(retry|rerun)\b.*\b(test|until)\b|until\s+.*test", cmd):
            F.step(9, "retry-script", cmd, "a retry or rerun-until-green on the test command hides flakes.", **kw)
    # check 5: same job, build flags differ, dotnet build then test
    for (path, jid), cs in sorted(by_job.items()):
        seen = [(c, COMPILE_RX.match(c["cmd"])) for c in cs]
        comp = [c for c, mt in seen if mt]
        builds = [c for c in comp if re.match(r"^(cargo\s+build|dotnet\s+build)", c["cmd"])]
        for c in comp:
            if re.match(r"^dotnet\s+test\b", c["cmd"]) and builds and "--no-build" not in c["cmd"]:
                b = builds[0]
                if b["line"] < c["line"] or b["file"] != c["file"]:
                    F.step(5, "test-after-build-no-no-build", c["cmd"], "`dotnet test` after `dotnet build` without `--no-build` compiles again (measured 5.5 to 6.9 s against 3.1 s).",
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
                F.step(5, "build-flags-differ", first[3], f"{tool} compiles the same code with different flags in one job: each flag set is a full compile.",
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
                      sec, m.critical(wf.path, job) if m else None)


def _is_monorepo(repo):
    names = {p.name for p in repo.files if p.parent == repo.root}
    if names & {"pnpm-workspace.yaml", "turbo.json", "nx.json", "go.work", "lerna.json"}:
        return True
    ct = repo.root / "Cargo.toml"
    return ct in repo.files and "[workspace]" in repo.text(ct)


def _platform_branches(repo):
    rx = re.compile(r"cfg\(windows\)|cfg\(unix\)|cfg\(target_os|process\.platform|runtime\.GOOS|//go:build|OperatingSystem\.Is|os\.name\b|sys\.platform")
    n = 0
    for p in repo.matching(r"\.(rs|go|ts|tsx|js|mjs|cjs|cs|py)$"):
        if rx.search(repo.text(p)):
            n += 1
            if n:
                return True
    return False


TEST_FILE = re.compile(r"(\.(test|spec)\.[cm]?[jt]sx?$|_test\.go$|Tests?\.cs$|(^|/)tests?/[^/]+\.(rs|py|cs|[cm]?[jt]s)$|(^|/)test_[^/]*\.py$|_test\.py$|\.rs$)")
DB_RX = re.compile(r"migrate|EnsureCreated|CREATE\s+DATABASE|createdb|GenericContainer|PostgreSqlBuilder|Testcontainers|docker\s+run|db\s+push|MigrateAsync", re.I)
HOOK_RX = re.compile(r"\b(beforeEach|beforeAll)\s*\(|\[(SetUp|TestInitialize)\]|@BeforeEach|def\s+setUp\b|def\s+setup_method\b|func\s+Test\w+\(|#\[(tokio::)?test\]|\[(Fact|Test)\b|\b(it|test)\(")
SKIP_RX = re.compile(r"\.skip\s*\(|\bx(it|test|describe)\s*\(|t\.Skip(Now)?\(|#\[ignore|\[(Fact|Theory)\(Skip|pytest\.mark\.skip|\.fixme\s*\(|\bt\.Skipf\(")
ONLY_RX = re.compile(r"\b(test|it|describe)\.only\s*\(|\b(fdescribe|fit)\s*\(")


def _file_checks(F, repo):
    root = repo.root
    go_tests = go_par = 0
    for p in repo.files:
        r = rel(root, p)
        text = None
        name = p.name
        is_cfg = bool(re.match(r"(playwright|vitest|vite|jest)\.config\.[cm]?[jt]s$", name))
        is_test = bool(TEST_FILE.search(r)) and not r.startswith(".github/")
        if not (is_cfg or is_test):
            continue
        text = repo.text(p)
        lines = text.splitlines()
        if is_cfg:
            _config_checks(F, r, lines)
        if not is_test:
            continue
        if r.endswith("_test.go"):
            go_tests += len(re.findall(r"^func Test\w+\(", text, re.M))
            go_par += text.count("t.Parallel()")
        skips = only = 0
        is_browser = "goto(" in text
        first_skip = 0
        db_hit = 0
        for i, ln in enumerate(lines):
            s = ln.strip()
            if s.startswith(("//", "#", "*")) and not s.startswith("#["):
                continue
            if not r.endswith(".rs"):
                if re.search(r"""['"]networkidle['"]""", ln):
                    F.add(3, "networkidle", f"{r}:{i + 1}", "`networkidle` waits for a quiet network: measured 620 ms against 188 ms for a load-and-wait.")
                if re.search(r"(chromium|firefox|webkit)\.launch\(", ln):
                    F.add(3, "launch-in-test", f"{r}:{i + 1}", "browser launched inside a test file: launch once per worker.")
                if is_browser and re.search(r"^\s*(for\s*\(|for\s+\w+\s+of\b|.*\.forEach\()", ln) and any(re.search(r"\b(test|it)(\.describe)?\s*\(", x) for x in lines[i + 1:i + 4]):
                    F.add(3, "test-in-loop", f"{r}:{i + 1}", "tests generated in a loop: each one may load the same page; group read-only checks.")
                if re.search(r"\b(beforeEach|beforeAll)\s*\(", ln):
                    win = "\n".join(lines[i:i + 9])
                    if re.search(r"\.goto\(", win) and re.search(r"\.fill\(.*(pass|user|email|login)|sign.?in|login", win, re.I):
                        F.add(3, "ui-signin-per-test", f"{r}:{i + 1}", "sign-in through the UI in a hook: use a setup project with storageState.")
            if ONLY_RX.search(ln):
                only += 1
                F.add(9, "only", f"{r}:{i + 1}", "`.only` left in a test: the rest of the file never runs.", prio=0)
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
            F.add(9, "skipped-tests", f"{r}:{first_skip}", f"{skips} skipped test marker(s) in this file: tests that never run.", prio=2)
    if go_tests >= 10 and go_par == 0:
        F.add(4, "go-no-parallel", "*_test.go", f"{go_tests} Go tests and none calls t.Parallel(): tests that wait on I/O run in line.", prio=2)
    # vitest / jest settings in package.json are read as commands above.


def _config_checks(F, r, lines):
    for i, ln in enumerate(lines):
        n = i + 1
        s = ln.split("//")[0]
        if re.search(r"\bworkers\s*:\s*1\b", s) or re.search(r"workers\s*:.*\?\s*1\s*:", s):
            F.add(4, "workers-1", f"{r}:{n}", "`workers: 1`: tests run one at a time; workers default to half the cores.")
        if re.search(r"fullyParallel\s*:\s*false", s):
            F.add(4, "fully-parallel-off", f"{r}:{n}", "`fullyParallel: false`: tests inside a file run in line.", prio=2)
        if re.search(r"fileParallelism\s*:\s*false|singleThread\s*:\s*true|singleFork\s*:\s*true|maxWorkers\s*:\s*1\b", s):
            F.add(4, "serial-config", f"{r}:{n}", "test runner set to one worker or thread.")
        if re.search(r"\b(trace|video|screenshot)\s*:\s*['\"]on['\"]", s):
            F.add(12, "trace-video-all", f"{r}:{n}", "trace, video or screenshot recorded for every test: use on-first-retry (or retain-on-failure with no retries).")
        elif re.search(r"\b(trace|video)\s*:\s*['\"]retain-on-failure['\"]", s):
            F.add(12, "trace-retain-on-failure", f"{r}:{n}", "retain-on-failure still records every test (measured 14.9 to 16.1 s against 12 s).", prio=2)
        mt = re.search(r"\bretries\s*:\s*(.+?)[,}]?\s*$", s) or re.search(r"retryTimes\(\s*(\d+)", s)
        if mt and re.search(r"[1-9]", mt.group(1)) and "forbid" not in s:
            F.add(9, "retries", f"{r}:{n}", "retries above 0: a flake passes on the second try and nobody sees it. Report flaky tests first.")
        if re.search(r"environment\s*:\s*['\"](jsdom|happy-dom)['\"]", s):
            F.add(6, "global-dom-environment", f"{r}:{n}", "whole suite runs in a DOM environment: files that never touch the DOM pay for it (measured 10 s against 3 s for 60 files).")


# --------------------------------------------------------------------------- measured findings

def measure_findings(F: Findings, m: Measure, workflows):
    # check 1: runs duplicated per head sha
    groups = defaultdict(list)
    for r in m.runs_all:
        if r.get("event") in ("schedule", "workflow_dispatch", "repository_dispatch"):
            continue
        groups[(r.get("name") or r.get("path"), r.get("head_sha"))].append(r)
    per_wf = defaultdict(list)
    for (name, sha), rs in sorted(groups.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        if len(rs) > 1:
            walls = sorted(secs(x.get("run_started_at") or x.get("created_at"), x.get("updated_at")) or 0.0 for x in rs)
            per_wf[name].append((sha, sum(walls[:-1]), sorted({x.get("event") for x in rs})))
    for name, items in sorted(per_wf.items(), key=lambda kv: str(kv[0])):
        extra = med([e for _, e, _ in items])
        events = sorted({ev for _, _, evs in items for ev in evs})
        F.add(1, "run-duplicated-per-sha", f"workflow {name}: {len(items)} head sha(s), e.g. {items[0][0][:7]}",
              f"same workflow ran more than once on one head sha (events: {', '.join(events)}).", seconds=extra, prio=0)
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
              seconds=round(total, 1), prio=0)
    by_sha = defaultdict(set)
    for r in m.runs_all + m.pr + m.default:
        by_sha[(r.get("name"), r.get("head_sha"))].add(r.get("conclusion"))
    fp = sorted((k for k, v in by_sha.items() if {"failure", "success"} <= v), key=str)
    if fp:
        F.add(9, "failed-then-passed", f"workflow {fp[0][0]}, head {str(fp[0][1])[:7]}",
              f"{len(fp)} head sha(s) failed and later passed in another run: possible flake.", prio=1)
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
                      f"needs chain {row['chain_s']} s is under half of wall {row['wall_s']} s: queue or waiting dominates.", seconds=None, prio=2)


# --------------------------------------------------------------------------- output

def ranked(items):
    for it in items:
        it["_k"] = (-(it["seconds"] or 0.0), it["prio"], it["check"], it["where"], it["rule"])
    items.sort(key=lambda x: x["_k"])
    for it in items:
        del it["_k"]
    out, seen = [], set()
    for it in items:
        key = (it["rule"], it["where"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    for n, it in enumerate(out, 1):
        it["rank"] = n
    return out


def build_report(repo: Repo, m: Measure | None, F: Findings, notes: list[str], slug):
    items = ranked(F.items)
    dropped = max(0, len(items) - JSON_MAX_FINDINGS)
    rep = {"schema": SCHEMA, "repo": slug, "gh_used": bool(m and m.calls), "api_calls": m.calls if m else 0,
           "workflows_read": len([w for w in repo.workflows if w.ok]),
           "workflows_unparsed": sorted(w.path for w in repo.workflows if not w.ok),
           "not_collected": sorted(set(notes + (m.missing if m else []))),
           "findings": items[:JSON_MAX_FINDINGS], "findings_dropped": dropped}
    if m:
        rep["measure"] = {"default_branch": m.default_branch, **{k: v[:12] for k, v in m.rows.items()},
                          "slowest_jobs": [{"s": round(s, 1), "workflow": w, "job": j, "run": r, "sample": lb}
                                           for s, w, j, r, lb in sorted(m.slow_jobs, key=lambda t: (-t[0], t[1], t[2]))[:8]],
                          "slowest_steps": [{"s": round(s, 1), "workflow": w, "job": j, "step": st[:60], "run": r, "sample": lb}
                                            for s, w, j, st, r, lb in sorted(m.slow_steps, key=lambda t: (-t[0], t[1], t[2], t[3]))[:8]]}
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
    ch = rep.get("caches")
    if ch:
        L_ += ["", f"## Caches: {ch['total_count']} total, {ch['listed']} listed, {ch['listed_bytes'] / 1024 ** 2:.0f} MB"]
        L_ += [f"- {x['bytes'] / 1024 ** 2:.0f} MB {x['key']} ({x['ref']})" for x in ch["largest"][:3]]
    L_ += ["", "## Findings, ranked (check | where | seconds | text)"]
    for f in rep["findings"][:top]:
        sec = f"{f['seconds']:.0f}s" if f["seconds"] is not None else "-"
        crit = {True: " [critical path]", False: " [off critical path]", None: ""}[f["critical"]]
        L_.append(f"{f['rank']}. c{f['check']} {f['where']} | {sec} | {f['text']}{crit}")
    rest = len(rep["findings"]) - top
    if rest > 0 or rep["findings_dropped"]:
        L_.append(f"... {max(rest, 0) + rep['findings_dropped']} more in the JSON")
    L_ += ["", "Check 8 (tests that add no proof) needs judgment: no rule covers it."]
    if len(L_) > MD_MAX_LINES:
        L_ = L_[:MD_MAX_LINES - 1] + ["... output cut at the line limit; see the JSON"]
    return "\n".join(L_)


def main(argv=None, gh=None):
    ap = argparse.ArgumentParser(description="CI optimization audit collector (read-only).")
    ap.add_argument("--root", default=".")
    ap.add_argument("--repo", help="OWNER/NAME; default from the origin remote")
    ap.add_argument("--no-gh", action="store_true", help="files only")
    ap.add_argument("--json", default=os.path.join(tempfile.gettempdir(), "ci-audit.json"), help="JSON path, or - for stdout")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--max-calls", type=int, default=30)
    ap.add_argument("--timeout", type=float, default=100.0, help="seconds for all gh calls together")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    t0 = time.monotonic()
    repo = Repo(root)
    notes = []
    if repo.truncated:
        notes.append(f"files: only the first {MAX_FILES} files were read")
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
        if m.dead and m.calls:
            pass
    F = run_checks(repo, m if m and m.calls and not m.dead else None)
    if m and not m.dead:
        measure_findings(F, m, repo.workflows)
    notes.append("per-file test seconds, flaky or skipped counts from reports, touched folders of recent PRs, and check 8: not collected")
    if m and m.dead:
        notes += m.missing
    rep = build_report(repo, m if m and not m.dead else None, F, notes, slug)
    if m and m.dead:
        rep["gh_used"] = False
    data = json.dumps(rep, indent=1, sort_keys=True)
    if a.json == "-":
        print(data)
        return 0
    Path(a.json).write_text(data + "\n", "utf-8")
    print(markdown(rep, a.top))
    print(f"\nJSON: {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
