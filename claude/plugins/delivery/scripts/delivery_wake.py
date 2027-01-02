#!/usr/bin/env python3
"""Delivery wake: watch every agent's work on its own timer, with no model, and wake the session only on news.

The session starts it once with run_in_background and starts it again after each wake. While it waits, no model
runs: it uses git, gh and local files only. It prints one line per piece of news, then exits, so the session wakes
once per change and needs no cron or loop of its own.

    delivery_wake.py [--root DIR] [--every SECONDS] [--quiet-min N] [--forever] [--seed] [--once] [--no-takeover]
    delivery_wake.py --writer                       one writer per repo: runs forever, keeps the pane files fresh
    delivery_wake.py --read-events --session ID     print the wake events this session has not read, advance its mark
                                                    (no mark yet: start at the newest event; skip claimed or day-old events)
    delivery_wake.py --catchup --session ID         the last 10 wake events for a session with no mark, set the mark
    delivery_wake.py --wake --session ID            background wait: exits with the events as soon as there are any
    delivery_wake.py claim --seq N --session ID     exit 0 if this session handles event N, 1 (and who) if not

What it catches, for any project with a .delivery/ folder:
  verdict    a branch push that adds or changes a report under docs/work/ (docs/work/<TASK>/*.md or
             docs/work/<TASK>-*.md) whose status reads READY or NOT READY. The status is read from the first
             lines ("Status: READY", "# ... (NOT READY)", "READY ...") or from the last line. A research agent
             that pushes its findings to any branch is caught the same way as a coding agent.
  quiet      an active agent's branch got a push, then nothing for --quiet-min minutes, and no verdict was
             told for that head. Cloud agents often end without writing a verdict in a file; the quiet branch
             is the sign they ended. The line carries the report's first status line, if any.
  no push    an active agent row (ledger) whose task has no branch on origin --quiet-min x 2 after its start.
  check run  an open cloud agent row (trigger id) with no verdict told: one CHECK RUN line per `wake.cloud_check_min`
             (default 12), up to 4. A cloud run can end with READY or NOT READY only in its final result, with no
             push and no report file. This script has no model and no cloud call, so it cannot read the run: it wakes
             the session, which reads the run once (RemoteTrigger list_runs) and records it. It replaces a false
             NO PUSH for such a row. Skipped while the cloud reader below is alive (no tokens).
  shared     an agent row whose `branch` is a shared branch (no `<task>-` name, for example a join agent working
             on an integration branch): a push there speaks for the row's task, and the row is never NO PUSH.
  cloud      a cloud agent's run stopped: its final message READY / NOT READY, or that it ended with neither.
             Read from .delivery/state/cloud-results.json, which the plugin's pane module fills every 5 minutes
             by calling the RemoteTrigger tool itself (no model).
  local      a local agent row with a log_path: a final READY / NOT READY line, or a quiet log.
  CI         every workflow run on the head of an open, non-draft pull request finished: green or red, once
             per head.
  overdue    a Running or Waiting task 5 minutes past its Expected wakes the session once per Expected value (DL565).
             A new Expected re-arms it. Being late never changes a status (DL579). The check reads the record
             in-process, at most once a minute.
  --status   prints the whole status in one line and exits: the last check line and whether Full Progress is pending.
  events     ledger events of the kinds in `wake.kinds` (default: agent.needs_you, agent.stalled, agent.lost,
             agent.head_mismatch, train.green, train.red, train.merged, merge.failed, push.failed,
             post_merge.failed, install.failed, install.done, record.failed). Each ledger event is told once (DL543): its key
             (time, kind, ref, writer) is kept in wake.json and in the events.jsonl line that told it.
  watcher    when no delivery_watch is alive for this root, it runs one watcher pass itself each tick
             (--no-takeover turns that off), so trains still merge and the ledger stays current.

"Active" means: an agent row in .delivery/ledger.json that is queued, running, pushed or stalled, or a task
whose status is Running in the project record (docs/project/registry.json, or `record_dir` in docs/docs.json).

The timer is `wake.every_s` in .delivery/config.json, default 300 (5 minutes). State lives in
.delivery/state/wake.json, so each piece of news is told once. The first run with no state records what
is already on origin and reports only active work. It never pushes, merges or edits a branch itself; only the
takeover watcher pass does what delivery_watch is configured to do. Standard library only.

What the owner sees, with no model and no tokens:
  status     after every check it writes one line to .delivery/state/wake-status.txt ("17:35 ok 3 agents:
             CRSP776 12m, ... | CI 1") and appends it to wake-status.log. The project's status line shows it, and
             `tail -f .delivery/state/wake-status.log` in a second terminal follows it.
  pane       the luismc-delivery Watcher pane (hooks/watcher-pane.tsx) shows the log beside the chat, with a
             toast inside the terminal on news. Nothing floats outside the terminal.
"""
from __future__ import annotations

import argparse
import contextlib
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import forge  # noqa: E402  the one place that starts the forge program (DS349)

DEFAULT_EVERY_S = 300
DEFAULT_QUIET_MIN = 20
OVERDUE_EVERY_MIN = 10          # DL460: how often a failed progress refresh is retried
OVERDUE_CHECK_SEC = 60          # DL565: the overdue check runs at most this often
OVERDUE_WAKE_MIN = 5            # DL565: a task this long past its Expected wakes the session
PROGRESS_RETRY_S = 60           # DL566: after a failed progress-branch push, retry no sooner than this (a new fingerprint retries at once)
PROGRESS_POLL_S = 10            # DL566: the writer checks the record this often between ticks, so a change reaches the progress branch in ~30 s
CI_REFRESH_EVERY_MIN = 5        # DL541: refresh the record's CI runs this often while a stored run is queued or running
CI_REFRESH_GAP_S = 60           # DL541: never two CI refreshes closer than this, even on a change
LIVE_RUN_STATES = ("queued", "running")
DEFAULT_CLOUD_CHECK_MIN = 12      # the p75 of a cloud agent run; DL458
CLOUD_CHECK_MAX = 4
ENDED_RECORD = ("Built", "Live", "Dropped")
ACTIVE = ("queued", "running", "pushed", "stalled")
DEFAULT_KINDS = ("agent.needs_you", "agent.stalled", "agent.lost", "agent.head_mismatch", "train.green",
                 "train.red", "train.merged", "merge.failed", "push.failed", "post_merge.failed",
                 "install.failed", "install.done", "record.failed")
DEFAULT_IGNORE = ("dependabot/*", "gh-pages", "renovate/*")
TASK_RE = re.compile(r"^([A-Z][A-Z0-9]*?\d+)(?:-|$)")
WORK_RE = re.compile(r"^docs/work/([A-Z][A-Z0-9]*?\d+)(?:/[^/]*report[^/]*|-[^/]*report[^/]*)\.md$", re.I)
WORK_ANY_RE = re.compile(r"^docs/work/([A-Z][A-Z0-9]*?\d+)(?:/|-)")
VERDICT_RE = re.compile(r"\b(NOT READY|READY)\b")
IN_PROGRESS_RE = re.compile(r"\b(in[ -]progress|wip|working|not yet|started|starting)\b", re.I)
SUBJECT_VERDICT_RE = re.compile(r"(^|:\s*)(NOT READY|READY)\b")   # "T6: READY, ..." or "READY ..."
HEAD_LINES = 8
NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    if not s or not isinstance(s, str):
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


class Shell:
    """The one seam for git and gh: run(argv, cwd) -> (rc, stdout). Tests replace it."""

    def run(self, argv, cwd=None, timeout=120):
        try:
            p = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=timeout, **NO_WINDOW)
            return p.returncode, p.stdout
        except (OSError, subprocess.SubprocessError):
            return 1, ""


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def find_root(start=None):
    p = Path(start or os.getcwd()).resolve()
    for d in (p, *p.parents):
        if (d / ".delivery").is_dir():
            return d
    return None


def verdict_of(text: str):
    """(verdict, line): verdict is 'READY', 'NOT READY' or None; line is the status line shown (may be set
    when the verdict is None, e.g. 'Status: fix done')."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if not lines:
        return None, ""
    shown = ""
    for line in lines[:HEAD_LINES]:
        low = line.lower()
        if low.startswith("status") or VERDICT_RE.search(line):
            shown = shown or line
            m = VERDICT_RE.search(line)
            if m and not IN_PROGRESS_RE.search(line):
                return m.group(1), line
    last = lines[-1]
    m = re.match(r"^\W*(NOT READY|READY)\b", last)
    if m and not IN_PROGRESS_RE.search(last):
        return m.group(1), last
    return None, shown


SHORT_MAX = 50   # the status line's summary (wake-status-short.txt)
PANE_EVERY_S = 300          # an unchanged status adds a pane line only this often
LOCK_STALE_X = 3            # a writer lock older than this many check intervals is stale
WAKE_POLL_S = 20
WAKE_MAX_S = 6 * 3600
READ_MAX = 20
CATCHUP_N = 10
READ_MAX_AGE_H = 24        # DL547: --read-events skips wake events older than this
EVENT_KINDS = ("verdict", "ci_red", "ci_green", "no_push", "quiet", "needs_you", "merged", "other")
NO_WAKE_KINDS = ("merged", "other")
OWNER_BASIS_RE = re.compile(r"\b(owner|you|your)\b", re.I)


class Wake:
    def __init__(self, root, sh=None, now=None, cfg=None):
        self.root = Path(root)
        self.sh = sh or Shell()
        self._now = now
        self.cfg = cfg if cfg is not None else load_json(self.root / ".delivery" / "config.json", {})
        w = self.cfg.get("wake") if isinstance(self.cfg.get("wake"), dict) else {}
        self.every = int(w.get("every_s") or DEFAULT_EVERY_S)
        self.quiet_min = float(w.get("quiet_min") or DEFAULT_QUIET_MIN)
        self.cloud_check_min = float(w.get("cloud_check_min") or DEFAULT_CLOUD_CHECK_MIN)
        self.ci_refresh_min = float(w.get("ci_refresh_min") or CI_REFRESH_EVERY_MIN)
        self.kinds = tuple(w.get("kinds") or DEFAULT_KINDS)
        self.ignore = tuple(w.get("ignore_branches") or DEFAULT_IGNORE)
        self.state_path = self.root / ".delivery" / "state" / "wake.json"
        self.state = load_json(self.state_path, {})
        self.first = not self.state
        for k in ("heads", "told", "pushed_at", "verdict"):
            self.state.setdefault(k, {})
        self.git = ["git", "-c", "maintenance.auto=false", "-c", "gc.auto=0"]
        self.status_path = self.root / ".delivery" / "state" / "wake-status.txt"
        self._act = {}
        self._ci_changed = False

    def now(self):
        return self._now() if callable(self._now) else (self._now or utcnow())

    def g(self, *args, timeout=120):
        return self.sh.run(self.git + list(args), cwd=str(self.root), timeout=timeout)

    # -- what is active --
    def ledger(self):
        return load_json(self.root / ".delivery" / "ledger.json", {})

    def active(self, led):
        """{task: {"rows": [agent rows], "running": bool}} for every active agent row and Running record task."""
        out = {}
        for a in led.get("agents") or []:
            t = a.get("task")
            if t and a.get("state") in ACTIVE:
                out.setdefault(str(t), {"rows": []})["rows"].append(a)
        docs = load_json(self.root / "docs" / "docs.json", {})
        rec = docs.get("record_dir") if isinstance(docs, dict) else None
        reg = load_json(self.root / (rec or "docs/project") / "registry.json", {})
        tasks = reg.get("tasks", reg) if isinstance(reg, dict) else reg
        items = tasks if isinstance(tasks, list) else [dict(id=k, **v) for k, v in (tasks or {}).items()
                                                       if isinstance(v, dict)]
        for x in items:
            if isinstance(x, dict) and x.get("status") == "Running" and x.get("id"):
                out.setdefault(str(x["id"]), {"rows": []})
            elif isinstance(x, dict) and x.get("status") in ENDED_RECORD and str(x.get("id")) in out:
                del out[str(x["id"])]          # the record says it ended; an open ledger row is stale
        return out

    def shared_branches(self, act):
        """{branch: [tasks]} for active agent rows that work on a branch with no `<task>-` name (DL458).

        A join agent that works straight on a shared integration branch has no task branch. Its row names
        the branch, so a push there speaks for its task."""
        out = {}
        for t, info in act.items():
            for a in info["rows"]:
                b = a.get("branch")
                if b and not (b == t or b.startswith(t + "-")):
                    out.setdefault(str(b), [])
                    if t not in out[str(b)]:
                        out[str(b)].append(t)
        return out

    # -- origin --
    def heads(self):
        rc, out = self.g("ls-remote", "--heads", "origin")
        if rc != 0:
            return None
        h = {}
        for line in out.splitlines():
            sha, _, ref = line.partition("\trefs/heads/")
            if ref and not any(fnmatch.fnmatch(ref, p) for p in self.ignore):
                h[ref.strip()] = sha.strip()
        return h

    def default_branch(self):
        rc, out = self.g("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
        return out.strip().split("/", 1)[-1] if rc == 0 and out.strip() else "main"

    def touched_tasks(self, branch, old, new):
        """Task IDs whose docs/work report files the push from old to new changed."""
        if old:
            rc, out = self.g("diff", "--name-only", old, new, "--", "docs/work")
        else:
            rc, out = self.g("diff", "--name-only", "origin/%s...%s" % (self.default_branch(), new), "--", "docs/work")
        tasks = set()
        if rc == 0:
            for path in out.split():
                m = WORK_RE.match(path)
                if m:
                    tasks.add(m.group(1))
        return tasks

    def report(self, task, sha, branch=None):
        """(verdict, line) for the task at sha, from, in order: its report files at sha; the last version of a
        report the branch removed again (agents often delete docs/work before the pull request); the subject
        of the head commit. READY/NOT READY beats a plain status line."""
        v, line = self.report_at(task, sha)
        if v:
            return v, line
        rc, out = self.g("log", "-1", "--format=%H", "--diff-filter=D", sha, "--", "docs/work")
        if rc == 0 and out.strip():
            gone = out.strip()
            v2, line2 = self.report_at(task, gone + "^")
            if v2:
                return v2, line2 + " (report removed later)"
            line = line or line2
            # An agent removes its own work files as its last step before the pull request: the head commit that
            # deletes docs/work/<task> is a finish even when no report says READY.
            if gone == sha and self.deletes_own_work(task, sha) and not IN_PROGRESS_RE.search(line or ""):
                return "FINISHED", "removed its work files at the head; last status: %s" % (line or "none")
        # The pull request body: agents often write READY there after their last report commit.
        if branch:
            v3, line3 = self.pr_verdict(branch, sha)
            if v3:
                return v3, "pull request: " + line3
        rc, subj = self.g("log", "-1", "--format=%s", sha)
        m = VERDICT_RE.search(subj) if rc == 0 else None
        if m and not IN_PROGRESS_RE.search(subj) and SUBJECT_VERDICT_RE.search(subj):
            return m.group(1), "commit: " + subj.strip()
        return None, line

    def _forge(self, args):
        """The runner for forge.via: the neutral operations go through the same Shell (DL504)."""
        return self.sh.run(forge.command(args), cwd=str(self.root), timeout=60)

    def pr_verdict(self, branch, sha):
        """Verdict from the body of the pull request whose head is this branch at sha."""
        with forge.via(self._forge):
            prs = forge.pr_bodies(branch) or []
        for p in prs:
            if p.get("head_sha") == sha:
                v, line = verdict_of(p.get("body") or "")
                if v:
                    return v, line
        return None, ""

    def deletes_own_work(self, task, sha):
        rc, out = self.g("show", "--name-only", "--diff-filter=D", "--format=", sha, "--", "docs/work")
        return rc == 0 and any((WORK_ANY_RE.match(x) or [None, None])[1] == task for x in out.split())

    def report_at(self, task, sha):
        rc, out = self.g("ls-tree", "-r", "--name-only", sha, "--", "docs/work")
        best = (None, "")
        if rc != 0:
            return best
        for path in out.split():
            m = WORK_RE.match(path)
            if not m or m.group(1) != task:
                continue
            rc2, text = self.g("show", "%s:%s" % (sha, path))
            if rc2 != 0:
                continue
            v, line = verdict_of(text)
            if v:
                return v, line
            if line and not best[1]:
                best = (None, line)
        return best

    def commit_time(self, sha):
        rc, out = self.g("log", "-1", "--format=%cI", sha)
        return parse_iso(out.strip()) if rc == 0 else None

    # -- one tick --
    def tick(self):
        news = []
        led = self.ledger()
        act = self.active(led)
        self._act = act
        heads = self.heads()
        if heads is not None:
            news += self.branches(heads, act)
            news += self.no_push(heads, act)
            news += self.cloud_runs(heads, act)
        news += self.local_logs(act)
        news += self.cloud_results(led)
        news += self.no_script_notice()
        news += self.overdue_sweep()
        news += self.ci(act)
        news += self.ci_runs_refresh()
        news += self.progress_branch_sync()
        news += self.events(led)
        self.state["checked"] = iso(self.now())
        self.first = False
        return news

    def branches(self, heads, act):
        news = []
        known = self.state["heads"]
        shared = self.shared_branches(act)
        moved = {b: s for b, s in heads.items() if known.get(b) != s}
        if moved:
            self.g("fetch", "--quiet", "origin", *["+refs/heads/%s:refs/remotes/origin/%s" % (b, b) for b in moved],
                   timeout=300)
        for b, sha in moved.items():
            m = TASK_RE.match(b)
            if b.endswith("-integration") and b not in shared:
                known[b] = sha                  # a release join, not an agent: its CI speaks for it
                continue
            if b in shared:
                tasks = set(shared[b]) | self.touched_tasks(b, known.get(b), sha)   # watched by its row (DL458)
            elif m:
                tasks = {m.group(1)}            # a task branch speaks for its own task only (it inherits others' reports)
            else:
                tasks = self.touched_tasks(b, known.get(b), sha)
            # The push happened since the last tick; a joined or rebased head can carry an old commit date.
            when = self.commit_time(sha) if self.first else None
            for t in tasks:
                key = "%s@%s" % (t, b)
                self.state["pushed_at"][key] = iso(when or self.now())
                v, line = self.report(t, sha, b)
                if self.first and t not in act:
                    self.state["verdict"][key] = [sha, v]          # seed: past work is not news
                    continue
                if v and self.state["verdict"].get(key) != [sha, v] and \
                        (self.state["verdict"].get(key) or [None, None])[1] != v:
                    news.append("%s %s %s %s: %s" % (v, t, b, sha[:9], line[:200]))
                    self.told("quiet:" + key, sha)
                self.state["verdict"][key] = [sha, v]
                self.state["verdict"][key + ":line"] = line[:200]
            known[b] = sha
        for b in [b for b in known if b not in heads]:
            del known[b]
        # quiet: an active task's branch with no push for quiet_min and no verdict for that head
        now = self.now()
        for key, at in list(self.state["pushed_at"].items()):
            t, _, b = key.partition("@")
            if b not in heads or (b.endswith("-integration") and b not in shared):   # a join is watched by its CI, never QUIET
                del self.state["pushed_at"][key]
                continue
            if t not in act:
                continue
            sha = heads[b]
            v = (self.state["verdict"].get(key) or [None, None])
            if v[0] == sha and v[1]:
                continue
            pushed = parse_iso(at)
            if pushed and (now - pushed).total_seconds() >= self.quiet_min * 60 and self.told("quiet:" + key, sha):
                line = self.state["verdict"].get(key + ":line") or "no status line"
                news.append("QUIET %s %s %s: no push for %d min; report: %s" % (
                    t, b, sha[:9], (now - pushed).total_seconds() // 60, line))
        return news

    @staticmethod
    def branch_of_task(task, heads, rows=()):
        """True when origin has a branch for the task: its own name or `<task>-...` (any case), or the ledger row's
        own branch field (with an origin/ or refs/heads/ prefix dropped)."""
        t = str(task).lower()
        for b in heads:
            low = b.lower()
            if low == t or (low.startswith(t) and not low[len(t)].isalnum()):
                return True
        for a in rows:
            b = str(a.get("branch") or "")
            for pre in ("refs/heads/", "refs/remotes/origin/", "origin/"):
                if b.startswith(pre):
                    b = b[len(pre):]
            if b and b in heads:
                return True
        return False

    def no_push(self, heads, act):
        news = []
        now = self.now()
        for t, info in act.items():
            if self.branch_of_task(t, heads, info["rows"]) or any("@" in k and k.startswith(t + "@")
                                                                  for k in self.state["pushed_at"]):
                continue
            for a in info["rows"]:
                if a.get("where") == "local" and a.get("log_path"):
                    continue
                if self.is_cloud_run(a):
                    continue                    # cloud_runs() tells the session to read the run (DL458)
                started = parse_iso(a.get("started"))
                if started and (now - started).total_seconds() >= 2 * self.quiet_min * 60 and \
                        self.told("nopush:" + str(a.get("id") or t), "1"):
                    news.append("NO PUSH %s (%s %s): no branch %s-* on origin %d min after start" % (
                        t, a.get("where") or "agent", a.get("id") or "", t, (now - started).total_seconds() // 60))
        return news

    @staticmethod
    def is_cloud_run(a):
        return a.get("where") == "cloud" and bool(a.get("trigger_id") or a.get("id"))

    def cloud_runs(self, heads, act):
        """DL458: a cloud agent's end can sit only in its run (the final result), with no push and no report.

        This script cannot read a run (no model, no cloud call). So it tells the session when to: one line per
        cloud_check_min after the start, while the agent row is open and no verdict was told for its task."""
        news = []
        now = self.now()
        if self.cloud_reader_alive():
            return news   # the pane module reads the runs with no model: cloud_results() tells their end
        for t, info in act.items():
            if any((self.state["verdict"].get(k) or [None, None])[1] for k in self.state["verdict"]
                   if k.startswith(t + "@") and not k.endswith(":line")):
                continue
            for a in info["rows"]:
                if not self.is_cloud_run(a):
                    continue
                started = parse_iso(a.get("started"))
                if not started:
                    continue
                n = int((now - started).total_seconds() // 60 // self.cloud_check_min)
                ident = str(a.get("trigger_id") or a.get("id"))
                if n < 1 or n > CLOUD_CHECK_MAX or not self.told("cloudrun:" + ident, str(n)):
                    continue
                pushed = a.get("branch") in heads or any(b == t or b.startswith(t + "-") for b in heads)
                news.append("CHECK RUN %s %s: %d min since start, no verdict seen, %s. Read the run (RemoteTrigger "
                            "list_runs or get_run_log): its final result may say READY or NOT READY; then "
                            "delivery_ledger.py agent-done --result" % (
                                t, ident, (now - started).total_seconds() // 60,
                                "a push exists" if pushed else "no push"))
        return news

    def cloud_reader_alive(self):
        """True while the pane module wrote cloud-results.json in the last 15 minutes."""
        f = self.root / ".delivery" / "state" / "cloud-results.json"
        try:
            return time.time() - f.stat().st_mtime < 900
        except OSError:
            return False

    def cloud_results(self, led):
        """Final results of cloud runs that stopped, from cloud-results.json, once per run and event time."""
        res = load_json(self.root / ".delivery" / "state" / "cloud-results.json", {})
        if not isinstance(res, dict):
            return []
        open_ids = {str(a.get("id")) for a in led.get("agents") or [] if a.get("state") in ACTIVE}
        news = []
        for trig, r in sorted(res.items()):
            if trig not in open_ids or not isinstance(r, dict):
                continue
            if not self.told("cloud:" + trig, "%s@%s" % (r.get("session"), r.get("at"))):
                continue
            text = (r.get("text") or "").strip()
            if r.get("verdict"):
                news.append("CLOUD %s %s (%s): %s" % (r.get("task"), r["verdict"], r.get("session"), text[:200]))
            else:
                news.append("CLOUD %s run stopped with no READY/NOT READY (%s): %s" % (
                    r.get("task"), r.get("session"), text[:200] or "no final message"))
        return news

    def record_script(self):
        """The project record script (project_artifacts.py), or None: the project's own copy, then the docs plugin."""
        for p in (self.root / "claude" / "plugins" / "docs" / "scripts" / "project_artifacts.py",
                  self.root / "scripts" / "project_artifacts.py",
                  Path(HERE).parent.parent / "docs" / "scripts" / "project_artifacts.py"):
            if p.is_file():
                return p
        try:                                   # DL566: the plugin cache, the env override, the project checkout
            import ds_scripts
            found = ds_scripts.resolve(project=str(self.root), home=os.path.expanduser("~"))
        except Exception:   # noqa: BLE001
            found = None
        if found:
            p = Path(found) / "project_artifacts.py"
            if p.is_file():
                return p
        return None

    def no_script_notice(self):
        """DL566: one wake line, once, when the project has a record but no record script is found."""
        if self.state.get("no_record_script") or not (self.root / "docs" / "project").is_dir():
            return []
        if self.record_script() is not None:
            return []
        self.state["no_record_script"] = iso(self.now())
        return ["RECORD SCRIPT not found: the progress branch, the overdue sweep and the status line are off. "
                "Install the luismc-docs plugin or set DEV_STANDARDS_SCRIPTS."]

    def overdue_hourly(self):
        """The docs plugin's artifact_hourly module (DL565), or None. Not record_script: it only reads the Expected parser."""
        if hasattr(self, "_hourly"):
            return self._hourly
        self._hourly = None
        rs = self.record_script()                   # DL566: also the cached luismc-docs scripts
        dirs = [self.root / "claude" / "plugins" / "docs" / "scripts", self.root / "scripts",
                Path(HERE).parent.parent / "docs" / "scripts"] + ([rs.parent] if rs is not None else [])
        for d in dirs:
            f = d / "artifact_hourly.py"
            if f.is_file():
                try:
                    import importlib.util
                    spec = importlib.util.spec_from_file_location("dl565_artifact_hourly", str(f))
                    mod = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(mod)
                    self._hourly = mod
                except Exception:   # noqa: BLE001
                    self._hourly = None
                break
        return self._hourly

    def overdue_rows(self):
        """DL565: the Running and Waiting tasks 5 minutes past due, read in-process. [] when unreadable."""
        docs = load_json(self.root / "docs" / "docs.json", {})
        rec = docs.get("record_dir") if isinstance(docs, dict) else None
        base = self.root / (rec or "docs/project")
        reg = load_json(base / "registry.json", {})
        man = load_json(base / "manifest.json", {})
        tasks = reg.get("tasks") if isinstance(reg, dict) else None
        hourly = self.overdue_hourly()
        if hourly is None or not isinstance(tasks, list) or not isinstance(man, dict):
            return []
        try:
            ref = hourly.local_now(man, self.now())
            wake = []
            for t, when in hourly.overdue_tasks(tasks, man, self.now()):
                if t.get("status") not in ("Running", "Waiting"):
                    continue
                late = (ref - when).total_seconds() / 60.0
                if late >= OVERDUE_WAKE_MIN:
                    wake.append(t)
            return wake
        except Exception:   # noqa: BLE001
            return []

    def measured_extension_min(self, basis):
        """DL617: minutes to add to a default Expected: the measured p75 of finished agents (delivery_eta), else
        twice the default ETA named in the basis ('default ETA, study: 20 min'). Never less than 5."""
        try:
            import delivery_eta
            res = delivery_eta.estimate(self.root, "agent")
            if res.get("history") and res.get("p75"):
                return max(5, int(round(res["p75"]))), "measured p75 %.0f min" % res["p75"]
        except Exception:   # noqa: BLE001
            pass
        m = re.search(r"(\d+)\s*min", str(basis or ""))
        n = max(5, 2 * int(m.group(1))) if m else 30
        return n, "twice the default %d min" % (n // 2)

    def extend_default_expected(self, t):
        """DL617 (DL611 finding): a task whose Expected is still the default is extended by code, with no wake.
        The new Expected is now plus the measured time; the basis says so, so a second lateness is a real one and
        wakes. True when the record script took the change."""
        script = self.record_script()
        hourly = self.overdue_hourly()
        if script is None or hourly is None:
            return False
        minutes, why = self.measured_extension_min(t.get("expected_basis"))
        try:
            man = load_json((self.root / (load_json(self.root / "docs" / "docs.json", {}).get("record_dir") or "docs/project")) / "manifest.json", {})
            when = hourly.local_now(man, self.now()) + timedelta(minutes=minutes)
            when = when.replace(second=0, microsecond=0) + timedelta(minutes=(-when.minute) % 5)
            exp = "%02d %s ~%02d:%02d" % (when.day, hourly.MONTHS[when.month - 1], when.hour, when.minute)
        except Exception:   # noqa: BLE001
            return False
        basis = "auto: %s" % why
        rc, _ = self.sh.run([sys.executable, str(script), "set-task-status", str(t.get("id")), str(t.get("status")),
                             "--expected", exp, "--basis", basis[:80]], cwd=str(self.root), timeout=60)
        return rc == 0

    def overdue_sweep(self):
        """DL565 (D461), DL579, DL617: wake once per Expected value at Expected plus 5 minutes, one line for the
        whole group. A task whose Expected is a default is extended by code from measured times, with no wake.
        It never changes a status. Checked at most once a minute, in-process."""
        last = parse_iso(self.state.get("overdue_check"))
        if last and (self.now() - last).total_seconds() < OVERDUE_CHECK_SEC:
            return []
        self.state["overdue_check"] = iso(self.now())
        wake = self.overdue_rows()
        late = []
        for t in wake:
            key = "%s|%s" % (t.get("id"), t.get("expected"))
            if not self.told("overdue:" + str(t.get("id")), key):
                continue
            if str(t.get("expected_basis") or "").startswith("default ETA") and self.extend_default_expected(t):
                continue
            late.append(t)
        if not late:
            return []
        if len(late) == 1:
            t = late[0]
            return ["OVERDUE %s expected %s: late is not Needs you. Set the real status or a new Expected (cloud agent: read its "
                    "run log; local agent: ask it), then set-task-status %s <status> --expected ... --basis ..."
                    % (t.get("id"), t.get("expected"), t.get("id"))]
        return ["OVERDUE %d tasks: %s. Late is not Needs you. Set the real status or a new Expected for each (cloud agent: "
                "read its run log; local agent: ask it), then set-task-status <ID> <status> --expected ... --basis ..."
                % (len(late), ", ".join("%s (%s)" % (t.get("id"), t.get("expected")) for t in late))]

    def record_fingerprint(self):
        """A hash of the record's registry and manifest bytes, or None when the project has no record."""
        docs = load_json(self.root / "docs" / "docs.json", {})
        rec = docs.get("record_dir") if isinstance(docs, dict) else None
        base = self.root / (rec or "docs/project")
        h = hashlib.sha256()
        found = False
        for name in ("registry.json", "manifest.json"):
            try:
                h.update((base / name).read_bytes())
                found = True
            except OSError:
                pass
        return h.hexdigest() if found else None

    def progress_enabled(self):
        """The record's manifest sets progress_branch.enabled to true (DL476)."""
        docs = load_json(self.root / "docs" / "docs.json", {})
        rec = docs.get("record_dir") if isinstance(docs, dict) else None
        man = load_json(self.root / (rec or "docs/project") / "manifest.json", {})
        cfg = man.get("progress_branch") if isinstance(man, dict) else None
        return isinstance(cfg, dict) and cfg.get("enabled") is True

    def stored_live_runs(self):
        """DL541: True when a task in the record stores a CI run that is queued or running."""
        docs = load_json(self.root / "docs" / "docs.json", {})
        rec = docs.get("record_dir") if isinstance(docs, dict) else None
        reg = load_json(self.root / (rec or "docs/project") / "registry.json", {})
        tasks = reg.get("tasks") if isinstance(reg, dict) else None
        rows = tasks.values() if isinstance(tasks, dict) else (tasks if isinstance(tasks, list) else [])
        for t in rows:
            ci = t.get("ci_runs") if isinstance(t, dict) else None
            runs = ci.get("runs") if isinstance(ci, dict) else None
            for r in runs if isinstance(runs, list) else []:
                if isinstance(r, dict) and r.get("state") in LIVE_RUN_STATES:
                    return True
        return False

    def ci_runs_refresh(self):
        """DL541 (R5.350): refresh the record's stored CI runs with no model turn, so the progress branch follows CI.

        Runs the record script's `render`, which fetches the live runs (DS295) and redraws the record's pages in the
        working tree. It never writes the progress branch: progress_branch_sync, the one writer, sees the changed
        record and writes it in the same tick. It runs when a watched run finished this tick, or every
        `wake.ci_refresh_min` minutes (default 5) while a stored run is queued or running; never twice within
        CI_REFRESH_GAP_S. Otherwise it costs no gh call. Quiet unless it fails (one line per new failure)."""
        if self._ci_changed:                     # kept until a refresh runs, so the gap only delays it
            self.state["ci_refresh_due"] = True
            self._ci_changed = False
        script = self.record_script()
        if script is None or not self.progress_enabled():
            self.state.pop("ci_refresh_due", None)
            return []
        last = parse_iso(self.state.get("ci_refresh"))
        age = (self.now() - last).total_seconds() if last else None
        if age is not None and age < CI_REFRESH_GAP_S:
            return []
        due = self.state.pop("ci_refresh_due", False) or (self.stored_live_runs() and (age is None or age >= self.ci_refresh_min * 60))
        if not due:
            return []
        self.state["ci_refresh"] = iso(self.now())
        rc, out = self.sh.run([sys.executable, str(script), "render"], cwd=str(self.root), timeout=240)
        if rc == 0:
            self.state.pop("ci_refresh_failed", None)
            return []
        msg = (out.strip().splitlines() or ["no output"])[-1][:200]
        again = self.state.get("ci_refresh_failed") == msg
        self.state["ci_refresh_failed"] = msg
        return [] if again else ["CI REFRESH failed: %s" % msg]

    def progress_branch_sync(self):
        """DL476: run `progress-branch --push` when the record changed, with no model turn.

        Only where the manifest sets progress_branch.enabled to true. Quiet unless it fails (one line per new failure)."""
        script = self.record_script()
        if script is None or not self.progress_enabled():
            return []
        fp = self.record_fingerprint()
        if fp is None or fp == self.state.get("progress_fp"):
            return []
        last = parse_iso(self.state.get("progress_try"))
        if self.state.get("progress_failed") and last and (self.now() - last).total_seconds() < PROGRESS_RETRY_S \
                and fp == self.state.get("progress_failed_fp"):
            return []
        self.state["progress_try"] = iso(self.now())
        rc, out = self.sh.run([sys.executable, str(script), "progress-branch", "--push"], cwd=str(self.root), timeout=240)
        if rc == 0:
            self.state["progress_fp"] = fp
            self.state.pop("progress_failed", None)
            self.state.pop("progress_failed_fp", None)
            return []
        msg = (out.strip().splitlines() or ["no output"])[-1][:200]
        again = self.state.get("progress_failed") == msg
        self.state["progress_failed"] = msg
        self.state["progress_failed_fp"] = fp
        return [] if again else ["PROGRESS BRANCH not written: %s" % msg]

    def status_one_line(self):
        """DL460: the whole status in one line, for the session to read in one call instead of several."""
        txt = ""
        try:
            txt = self.status_path.read_text(encoding="utf-8").strip().splitlines()[0]
        except (OSError, IndexError):
            txt = "no check yet"
        pend = "pending unknown"
        script = self.record_script()
        if script is not None:
            rc, out = self.sh.run([sys.executable, str(script), "pending", "--json"], cwd=str(self.root), timeout=60)
            try:
                data = json.loads(out[out.index("{"):])
                n = len(data.get("artifacts") or []) + len(data.get("queue") or [])
                pend = "Full Progress pending: %s" % ("none" if not n else "%d to publish" % n)
            except (ValueError, TypeError):
                pass
        return "%s | %s" % (txt, pend)

    def local_logs(self, act):
        news = []
        now = self.now()
        for t, info in act.items():
            for a in info["rows"]:
                lp = a.get("log_path")
                if a.get("where") != "local" or not lp:
                    continue
                try:
                    st = os.stat(lp)
                    with open(lp, encoding="utf-8", errors="replace") as f:
                        f.seek(max(0, st.st_size - 20000))
                        text = f.read()
                except OSError:
                    continue
                v, line = verdict_of(text)
                mark = "%s:%s" % (int(st.st_mtime), v)
                if v and self.told("local:" + lp, mark):
                    news.append("%s %s local %s: %s" % (v, t, os.path.basename(lp), line[:200]))
                    continue
                idle = (now.timestamp() - st.st_mtime) / 60
                if not v and idle >= self.quiet_min and self.told("localquiet:" + lp, str(int(st.st_mtime))):
                    news.append("QUIET %s local %s: log idle %d min; last: %s" % (
                        t, os.path.basename(lp), idle, (text.strip().splitlines() or [""])[-1][:200]))
        return news

    def ci(self, act=()):
        with forge.via(self._forge):
            prs = forge.prs_open() or []
        news = []
        for p in prs:
            sha = p.get("head_sha") or ""
            if self.state["told"].get("ci:%s" % p["number"], "").startswith(sha + ":"):
                continue
            with forge.via(self._forge):
                runs = forge.run_names_for(sha) or []
            if runs and any(r.get("status") != "completed" for r in runs):
                if self.told("cilive:%s" % p["number"], sha):
                    self._ci_changed = True          # DL541: a run started on a new head; store it as running
                continue
            if not runs:
                continue
            # A cancelled run is held (delivery_watch cancels a branch's CI while a train's CI runs and re-runs it
            # after): no result yet, so nothing is told and the head is read again next tick.
            if any(r.get("conclusion") == "cancelled" for r in runs):
                continue
            m = TASK_RE.match(p.get("head_ref") or "")
            quiet = p.get("draft") and not (m and m.group(1) in act)   # an old draft is not news
            bad = sorted({r.get("name") for r in runs
                          if r.get("conclusion") not in ("success", "skipped", "neutral")})
            res = ("red: " + ", ".join(bad)) if bad else "green (%d runs)" % len(runs)
            self.state["told"]["ci:%s" % p["number"]] = "%s:%s" % (sha, res)
            self._ci_changed = True              # DL541: a run finished; the record's stored runs are now stale
            if quiet:
                continue
            news.append("CI %s %sPR #%s %s %s" % (res, "draft " if p.get("draft") else "", p["number"],
                                                p.get("head_ref"), sha[:9]))
        return news

    def events(self, led):
        evs = led.get("events") or []
        cur = self.state.get("event_cursor")
        if cur is None:
            self.state["event_cursor"] = evs[-1].get("at") if evs else iso(self.now())
            self.state["event_seen"] = [json.dumps(e, sort_keys=True) for e in evs if e.get("at") == self.state["event_cursor"]]
            return []
        seen = set(self.state.get("event_seen") or [])
        # DL543: each ledger event is told once, whatever happens to the cursor (another wake process saving an older
        # state, a restarted writer). Its key is kept in wake.json and in the events.jsonl line that told it.
        told = set(self.state.get("event_told") or []) | logged_event_keys(self.root)
        news = []
        # The session's own closing of an agent (agent-done --by session) already tells it the result; the watcher's
        # needs_you that follows for the same task within 10 minutes is no news and must not wake it.
        closed_by_session = {}
        for e in evs:
            if e.get("kind") == "agent.done" and " by session" in str(e.get("ref") or ""):
                closed_by_session[str(e.get("ref")).split()[0]] = parse_iso(e.get("at"))
        for e in evs:
            at = e.get("at") or ""
            sig = json.dumps(e, sort_keys=True)
            if at < cur or (at == cur and sig in seen):
                continue
            own = closed_by_session.get(str(e.get("ref") or "").split(" ")[0]) if e.get("kind") == "agent.needs_you" else None
            at_dt = parse_iso(at)
            if own and at_dt and 0 <= (at_dt - own).total_seconds() <= 600:
                pass
            elif e.get("kind") in self.kinds and event_key(e) not in told:
                told.add(event_key(e))
                news.append(News("EVENT %s %s" % (e.get("kind"), e.get("ref") or ""), event_key(e)))
            if at > cur:
                cur, seen = at, set()
            seen.add(sig)
        self.state["event_cursor"], self.state["event_seen"] = cur, sorted(seen)
        live = {event_key(e) for e in evs}
        self.state["event_told"] = sorted(k for k in told if k in live)    # only events the ledger still holds
        return news

    # -- what the owner sees, with no model --
    def record_tasks(self):
        """{task id: registry entry} from the project record (docs/project/registry.json or record_dir)."""
        docs = load_json(self.root / "docs" / "docs.json", {})
        rec = docs.get("record_dir") if isinstance(docs, dict) else None
        reg = load_json(self.root / (rec or "docs/project") / "registry.json", {})
        tasks = reg.get("tasks", reg) if isinstance(reg, dict) else reg
        items = tasks if isinstance(tasks, list) else [dict(id=k, **v) for k, v in (tasks or {}).items()
                                                       if isinstance(v, dict)]
        return {str(x["id"]): x for x in items if isinstance(x, dict) and x.get("id")}

    def waiting_on_you(self):
        """Task ids that wait on the owner: status Needs you, or Waiting that waits on the owner.

        R5.331: a row's `waits_on` decides (owner counts; work and project do not); only a row without it
        falls back to a basis that names the owner (R5.125)."""
        out = []
        for tid, x in sorted(self.record_tasks().items()):
            st = x.get("status")
            if st == "Needs you":
                out.append(tid)
            elif st == "Waiting":
                on = x.get("waits_on")
                if on == "owner" or (not on and OWNER_BASIS_RE.search(str(x.get("expected_basis") or ""))):
                    out.append(tid)
        return out

    def status_text(self, news):
        """One line: time, news or ok, the agents at work (age, where, release), the releases and their phase.

        17:50 ok | agent: CRSP776 28m cloud for R131 | releases: R131 join till 18:35, ci 18:35-19:05,
        live 19:15; R136 ci 19:15-19:50, live 20:00 | task: CRSP900
        """
        now = self.now()
        tz = self.cfg.get("tz")
        try:
            from zoneinfo import ZoneInfo
            zone = ZoneInfo(tz) if tz else timezone.utc
        except Exception:   # noqa: BLE001 - unknown zone: show UTC
            zone = timezone.utc
        hm = lambda dt: dt.astimezone(zone).strftime("%H:%M")   # noqa: E731
        rec = self.record_tasks()
        rel_of = lambda t: rec.get(t, {}).get("release") or rec.get(str(rec.get(t, {}).get("rides")), {}).get("release")  # noqa: E731
        agents, releases, tasks, short = [], [], [], []
        for task in sorted(self._act):
            rows = self._act[task].get("rows") or []
            entry = rec.get(task, {})
            if rows:
                starts = [x for x in (parse_iso(r.get("started")) for r in rows) if x]
                age = " %dm" % ((now - max(starts)).total_seconds() // 60) if starts else ""
                where = rows[-1].get("where") or ""
                rel = rel_of(task)
                agents.append("%s%s%s%s" % (task, age, " " + where if where else "",
                                            " for R%s" % rel if rel else ""))
            elif entry.get("release"):
                name = "R%s" % entry["release"]
                phases = [(p.get("name"), parse_iso(p.get("start")), parse_iso(p.get("end")))
                          for p in entry.get("phases") or [] if isinstance(p, dict)]
                phases = [p for p in phases if p[1] and p[2]]
                cur = next((p for p in phases if p[1] <= now < p[2]), None)
                nxt = next((p for p in phases if now < p[1]), None)
                # The phase now (or next), then the CI window when it is still ahead, then when it goes live.
                ci = next((p for p in phases if p[0] == "ci" and now < p[2]), None)
                tail = ""
                if ci and ci is not cur and ci is not nxt:
                    tail += ", ci %s-%s" % (hm(ci[1]), hm(ci[2]))
                if phases and now < phases[-1][2]:
                    tail += ", live %s" % hm(phases[-1][2])
                tag = "R%s" % entry["release"]
                if cur:
                    short.append("%s %s till %s" % (tag, cur[0], hm(cur[2])))
                elif nxt:
                    short.append("%s %s %s-%s" % (tag, nxt[0], hm(nxt[1]), hm(nxt[2])))
                if cur:
                    releases.append("%s %s till %s%s" % (name, cur[0], hm(cur[2]), tail))
                elif nxt:
                    releases.append("%s %s %s-%s%s" % (name, nxt[0], hm(nxt[1]), hm(nxt[2]), tail))
                elif phases:
                    releases.append("%s past %s" % (name, hm(phases[-1][2])))
                else:
                    releases.append(name)
            else:
                tasks.append(task)
        head = "%s %s" % (hm(now), ("%d news: %s" % (len(news), news[0])) if news else "ok")
        cut = lambda xs: "; ".join(xs[:5]) + (" +%d" % (len(xs) - 5) if len(xs) > 5 else "")   # noqa: E731
        waiting = self.waiting_on_you()
        parts = [head, ("agent%s: %s" % ("" if len(agents) == 1 else "s", cut(agents))) if agents else "no agents"]
        if releases:
            parts.append("release%s: %s" % ("" if len(releases) == 1 else "s", cut(releases)))
        if tasks:
            parts.append("task%s: %s" % ("" if len(tasks) == 1 else "s", cut(tasks)))
        if waiting:
            parts.append("waiting on you: %s" % ", ".join(waiting))
        # The status line's summary, at most SHORT_MAX characters: time, ok or news count, each release's phase.
        brief = "%s %s" % (hm(now), ("%d news" % len(news)) if news else "ok")
        rest = "; ".join(short) or ("%d agent%s" % (len(agents), "" if len(agents) == 1 else "s") if agents else "idle")
        if waiting:
            ids = ", ".join(waiting)
            for label in ("waiting on you: ", "you: "):
                tail = " | " + label + ids
                if len(brief) + len(tail) <= SHORT_MAX:
                    break
            else:
                tail = " | you: " + ids
            room = SHORT_MAX - len(brief) - len(tail) - 3
            if room >= 6:
                brief = "%s | %s" % (brief, rest if len(rest) <= room else rest[:room - 1] + "…")
            brief = brief + tail
        else:
            brief = "%s | %s" % (brief, rest)
        self.short_line = brief if len(brief) <= SHORT_MAX else brief[:SHORT_MAX - 1] + "…"
        return " | ".join(parts)

    def write_status(self, news, throttle=False):
        """Write the status files. With throttle, the log gets a new line only when the status changed (the time
        aside), news came, or PANE_EVERY_S passed since the last log line."""
        line = self.status_text(news)
        try:
            self.status_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.status_path.with_suffix(".tmp")
            tmp.write_text(line + "\n", encoding="utf-8")
            os.replace(tmp, self.status_path)
            short = self.status_path.with_name("wake-status-short.txt")
            short.write_text(getattr(self, "short_line", line[:SHORT_MAX]) + "\n", encoding="utf-8")
            sig = line.partition(" ")[2]
            last = parse_iso(self.state.get("pane_at"))
            if throttle and not news and sig == self.state.get("pane_sig") and last and \
                    (self.now() - last).total_seconds() < PANE_EVERY_S:
                return line
            self.state["pane_sig"], self.state["pane_at"] = sig, iso(self.now())
            log = self.status_path.with_suffix(".log")
            old = log.read_text(encoding="utf-8").splitlines()[-499:] if log.exists() else []
            log.write_text("\n".join(old + [line] + ["  " + n for n in news]) + "\n", encoding="utf-8")
        except OSError:
            pass
        return line

    def told(self, key, value) -> bool:
        """True the first time key gets this value (so the line is printed once)."""
        if self.state["told"].get(key) == value:
            return False
        self.state["told"][key] = value
        return True

    def save(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=1, sort_keys=True), encoding="utf-8")
        os.replace(tmp, self.state_path)

    # -- the watcher, when nobody runs it --
    def takeover(self):
        """Run one delivery_watch pass when no live watcher holds this root. Returns a line the first time."""
        try:
            import delivery_watch as DW
            import delivery_ledger as L
        except Exception:   # noqa: BLE001 - the wake works without the watcher
            return []
        interval = float(self.cfg.get("watch_interval") or self.cfg.get("watcher_interval_s") or DW.DEFAULT_INTERVAL)
        if DW.live_peer(L.load(self.root), max(interval, self.every)):
            return []   # the pass below writes a heartbeat too, so "live" can be our own pass: no reset here
        log = self.root / ".delivery" / "state" / "wake-watch.log"
        try:
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as f, contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
                print("--- %s" % iso(self.now()))
                DW.Watcher(self.root).run_once()
        except Exception as exc:   # noqa: BLE001
            return ["WATCHER pass failed in delivery_wake: %s" % exc] if self.told("takeover", "failed") else []
        return ["WATCHER no live delivery_watch; delivery_wake runs its passes"] if self.told("takeover", "on") else []


# -- one writer, events, marks, claims (DL477) --
def state_dir(root) -> Path:
    return Path(root) / ".delivery" / "state"


def pid_alive(pid) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)
        if not h:
            return ctypes.GetLastError() == 5
        code = ctypes.c_ulong()
        k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        return code.value == 259
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def write_json_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name("%s.%d.tmp" % (path.name, os.getpid()))
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)


@contextlib.contextmanager
def guard(path, wait_s=5.0):
    """A short exclusive section: a file created with O_EXCL. A guard older than 10 seconds is dead and removed."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    end = time.time() + wait_s
    while True:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > 10:
                    os.remove(str(path))
                    continue
            except OSError:
                pass
            if time.time() > end:
                raise TimeoutError(str(path))
            time.sleep(0.02)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            os.remove(str(path))


def lock_live(lock, every, now=None, own_pid=None) -> bool:
    """True when the lock record names a running process and was refreshed within LOCK_STALE_X x every."""
    if not isinstance(lock, dict):
        return False
    at = parse_iso(lock.get("at"))
    if not at or ((now or utcnow()) - at).total_seconds() > LOCK_STALE_X * every:
        return False
    return pid_alive(lock.get("pid"))


def writer_live(root, every=DEFAULT_EVERY_S) -> bool:
    return lock_live(load_json(state_dir(root) / "writer.lock", None), every)


def take_lock(root, every, version="", pid=None, now=None) -> bool:
    """Take the writer lock. False when another live writer holds it; a stale lock is taken over."""
    pid = pid or os.getpid()
    path = state_dir(root) / "writer.lock"
    try:
        with guard(str(path) + ".guard"):
            cur = load_json(path, None)
            if cur and cur.get("pid") != pid and lock_live(cur, every, now):
                return False
            write_json_atomic(path, {"pid": pid, "at": iso(now or utcnow()), "version": version})
            return True
    except (TimeoutError, OSError):
        return False


def drop_lock(root, pid=None):
    path = state_dir(root) / "writer.lock"
    cur = load_json(path, None)
    if isinstance(cur, dict) and cur.get("pid") == (pid or os.getpid()):
        with contextlib.suppress(OSError):
            os.remove(str(path))


BATCH_KINDS = ("quiet", "no_push")   # DL617: news that waits for a batch (the wake waits `wake.batch_min`)
DEFAULT_BATCH_MIN = 10


def cfg_merge_mode(root) -> str:
    """DL617: watcher.merge_mode of the project, 'auto' when unset."""
    cfg = load_json(Path(root) / ".delivery" / "config.json", {})
    w = cfg.get("watcher") if isinstance(cfg, dict) and isinstance(cfg.get("watcher"), dict) else {}
    return "manual" if w.get("merge_mode") == "manual" else "auto"


def classify(text, merge_mode="manual"):
    """(kind, wake) of one news line. DL617: in auto merge mode a green result needs no action (the watcher merges),
    so it is recorded for the pane and never wakes the model. The default is `manual`, the old behaviour."""
    t = text.strip()
    if t.startswith(("READY", "NOT READY", "FINISHED", "CLOUD")):
        kind = "verdict"
    elif t.startswith("CI red"):
        kind = "ci_red"
    elif t.startswith("CI "):
        kind = "ci_green"
    elif t.startswith("NO PUSH"):
        kind = "no_push"
    elif t.startswith("QUIET"):
        kind = "quiet"
    elif t.startswith(("CHECK RUN", "OVERDUE")):
        kind = "needs_you"
    elif t.startswith("EVENT "):
        ev = t.split(" ", 2)[1]
        if ev in ("agent.needs_you", "agent.stalled", "agent.lost", "agent.head_mismatch", "merge.failed",
                  "push.failed", "post_merge.failed", "install.failed"):
            kind = "needs_you"
        elif ev == "train.red":
            kind = "ci_red"
        elif ev == "train.green":
            kind = "ci_green"
        elif ev == "train.merged":
            kind = "merged"
        else:
            kind = "other"
    else:
        kind = "other"
    if kind == "ci_green" and merge_mode == "auto":
        return kind, False
    return kind, kind not in NO_WAKE_KINDS


class News(str):
    """DL543: a news line that tells one ledger event; `key` names that event (event_key)."""
    def __new__(cls, text, key=None):
        obj = super().__new__(cls, text)
        obj.key = key
        return obj


def event_key(e) -> str:
    """DL543: one ledger event's identity: its time, kind, ref and writer."""
    return "%s|%s|%s|%s" % (e.get("at") or "", e.get("kind") or "", e.get("ref") or "", e.get("by") or "")


def logged_event_keys(root) -> set:
    """DL543: the ledger events already told in events.jsonl."""
    return {e["event"] for e in read_events(root) if isinstance(e.get("event"), str)}


def read_events(root):
    out = []
    try:
        with open(state_dir(root) / "events.jsonl", encoding="utf-8") as f:
            for line in f:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and isinstance(e.get("seq"), int):
                    out.append(e)
    except OSError:
        pass
    return out


def last_seq(root) -> int:
    """The last seq in events.jsonl, read from the end of the file."""
    path = state_dir(root) / "events.jsonl"
    try:
        with open(path, "rb") as f:
            size = f.seek(0, 2)
            f.seek(max(0, size - 8192))
            lines = f.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return 0
    for line in reversed(lines):
        try:
            return int(json.loads(line)["seq"])
        except (ValueError, KeyError, TypeError):
            continue
    return 0


def append_events(root, news, now=None) -> int:
    """Append one line per news item, seq +1 each. Only the writer calls this. Returns how many were written."""
    if not news:
        return 0
    path = state_dir(root) / "events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    seq = last_seq(root)
    lines = []
    mode = cfg_merge_mode(root)
    for text in news:
        seq += 1
        kind, wake = classify(text, mode)
        row = {"seq": seq, "at": iso(now or utcnow()), "kind": kind, "wake": wake, "text": str(text)}
        if wake and kind in BATCH_KINDS:
            row["batch"] = True
        if getattr(text, "key", None):
            row["event"] = text.key           # DL543: the ledger event this line tells
        lines.append(json.dumps(row, ensure_ascii=False))
    with open(path, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return len(lines)


def safe_id(session) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", str(session or "default"))[:80]


def mark_path(root, session) -> Path:
    return state_dir(root) / "marks" / ("%s.json" % safe_id(session))


def get_mark(root, session):
    m = load_json(mark_path(root, session), None)
    return m.get("seq") if isinstance(m, dict) and isinstance(m.get("seq"), int) else None


def set_mark(root, session, seq):
    write_json_atomic(mark_path(root, session), {"seq": seq})


def claims_by_others(root, session) -> set:
    """DL547: the seqs another session holds in claims.json."""
    data = load_json(state_dir(root) / "claims.json", {})
    if not isinstance(data, dict):
        return set()
    return {k for k, v in data.items() if isinstance(v, dict) and v.get("by") and v["by"] != session}


def pending_events(root, session, limit=READ_MAX, now=None):
    """(events, mark): the wake events after the session's mark, and the mark to store.

    DL547: a session with no mark starts at the newest event and gets none of the old ones (`--catchup` is the
    way to see them). Events another session has claimed, or older than READ_MAX_AGE_H, are skipped; the mark
    still moves past them, so they are never read again."""
    allv = read_events(root)
    mark = get_mark(root, session)
    if mark is None:
        return [], (allv[-1]["seq"] if allv else 0)
    held = claims_by_others(root, session)
    cutoff = (now or utcnow()) - timedelta(hours=READ_MAX_AGE_H)
    evs, new_mark = [], mark
    held_at = None                       # DL617: the first batch event still waiting: (seq, time)
    for e in allv:
        if e["seq"] <= mark:
            continue
        if len(evs) >= limit:
            break
        new_mark = e["seq"]
        at = parse_iso(e.get("at"))
        if e.get("wake") and str(e["seq"]) not in held and (at is None or at >= cutoff):
            if e.get("batch") and held_at is None:
                held_at = (e["seq"], at)
            evs.append(e)
    if held_at is not None:
        urgent = any(not e.get("batch") for e in evs)
        age_min = ((now or utcnow()) - held_at[1]).total_seconds() / 60.0 if held_at[1] else 1e9
        if not urgent and age_min < batch_min(root):
            return [], max(mark, held_at[0] - 1)    # young batch news only: hold it, the mark stays before it
    return evs, new_mark


def batch_min(root) -> float:
    """DL617: `wake.batch_min` (default 10): how long batch news (quiet, no push) waits for company."""
    cfg = load_json(Path(root) / ".delivery" / "config.json", {})
    w = cfg.get("wake") if isinstance(cfg, dict) and isinstance(cfg.get("wake"), dict) else {}
    try:
        return float(w.get("batch_min")) if w.get("batch_min") is not None else DEFAULT_BATCH_MIN
    except (TypeError, ValueError):
        return DEFAULT_BATCH_MIN


def do_read_events(root, session, now=None) -> list:
    """The wake events after the session's mark (up to 20, oldest first); the mark advances."""
    had = get_mark(root, session)
    evs, mark = pending_events(root, session, now=now)
    if mark != had:
        set_mark(root, session, mark)
    return evs


def do_catchup(root, session) -> list:
    """The last 10 wake events for a session with no mark yet; sets the mark to the newest event."""
    allv = read_events(root)
    evs = [e for e in allv if e.get("wake")][-CATCHUP_N:]
    set_mark(root, session, allv[-1]["seq"] if allv else 0)
    return evs


def claim(root, seq, session):
    """(True, holder) when this session holds the claim for event seq now; (False, holder) when another does."""
    path = state_dir(root) / "claims.json"
    with guard(str(path) + ".lock"):
        data = load_json(path, {})
        if not isinstance(data, dict):
            data = {}
        cur = data.get(str(seq))
        if isinstance(cur, dict) and cur.get("by") and cur["by"] != session:
            return False, cur["by"]
        if not cur:
            data[str(seq)] = {"by": session, "at": iso(utcnow())}
            write_json_atomic(path, data)
        return True, session


def print_events(evs):
    for e in evs:
        print(json.dumps(e, ensure_ascii=False), flush=True)


def wake_loop(root, session, poll=WAKE_POLL_S, max_s=WAKE_MAX_S) -> int:
    """Background wait, no model: a heartbeat file every poll seconds; exit with the events as soon as there are any."""
    hb = state_dir(root) / ("wake-heartbeat-%s" % safe_id(session))
    end = time.time() + max_s
    while True:
        try:
            hb.parent.mkdir(parents=True, exist_ok=True)
            hb.write_text(iso(utcnow()) + "\n", encoding="utf-8")
        except OSError:
            pass
        evs = do_read_events(root, session)
        if evs:
            print_events(evs)
            return 0
        if time.time() >= end:
            return 0
        time.sleep(poll)


PANE_FRESH_S = 2 * 300 + 60      # the pane module checks every 300 s; two missed cycles and a minute of slack
WAKE_HEARTBEAT_FRESH_S = 90


def pane_marker(root, session) -> Path:
    return state_dir(root) / ("wake-pane-%s" % safe_id(session))


def touch_pane_marker(root, session):
    try:
        m = pane_marker(root, session)
        m.parent.mkdir(parents=True, exist_ok=True)
        m.write_text(iso(utcnow()) + "\n", encoding="utf-8")
    except OSError:
        pass


def file_age_s(path):
    try:
        return time.time() - path.stat().st_mtime
    except OSError:
        return None


def pane_alive(root, session) -> bool:
    """DL-142: the pane module wakes this session itself (no model call); another waker would read the same events."""
    age = file_age_s(pane_marker(root, session))
    return age is not None and age <= PANE_FRESH_S


def wake_heartbeat_fresh(root, session) -> bool:
    age = file_age_s(state_dir(root) / ("wake-heartbeat-%s" % safe_id(session)))
    return age is not None and age <= WAKE_HEARTBEAT_FRESH_S


def wake_rewake(root, session, poll=WAKE_POLL_S, max_s=WAKE_MAX_S) -> int:
    """DL-142: the wait for a hook with asyncRewake. Exit 0 with no output when the pane module wakes this session or
    another wait of this session is live. Else the same wait as --wake; on news it prints the events to stderr and
    exits 2, which is how Claude Code wakes the session (the hook starts again at the next turn end)."""
    if pane_alive(root, session) or wake_heartbeat_fresh(root, session):
        return 0
    hb = state_dir(root) / ("wake-heartbeat-%s" % safe_id(session))
    end = time.time() + max_s
    while True:
        try:
            hb.parent.mkdir(parents=True, exist_ok=True)
            hb.write_text(iso(utcnow()) + "\n", encoding="utf-8")
        except OSError:
            pass
        if pane_alive(root, session):
            return 0
        evs = do_read_events(root, session)
        if evs:
            print("luismc-delivery wake:", file=sys.stderr)
            for e in evs:
                print(json.dumps(e, ensure_ascii=False), file=sys.stderr)
            sys.stderr.flush()
            try:
                hb.unlink()      # the wait is over: the next turn end starts a new one at once
            except OSError:
                pass
            return 2
        if time.time() >= end:
            return 0
        time.sleep(poll)


def writer_cycle(w, args) -> list:
    info = [] if args.no_takeover else w.takeover()
    news = w.tick()
    w.save()
    append_events(w.root, info + news, w.now())
    w.write_status(news, throttle=True)
    w.save()
    return news


def progress_poll(w) -> list:
    """DL566: between ticks, sync the progress branch when the record changed. One cheap fingerprint per poll."""
    news = w.progress_branch_sync()
    if news:
        append_events(w.root, news, w.now())
    w.save()
    return news


def run_writer(w, args) -> int:
    try:
        import delivery_ledger as _L
        version = _L.plugin_version()
    except Exception:   # noqa: BLE001
        version = ""
    if not take_lock(w.root, w.every, version):
        return 0                                  # a live writer holds this repo: quiet exit
    try:
        while True:
            writer_cycle(w, args)
            if args.once:
                return 0
            left = max(1, w.every)
            while left > 0:
                step = min(PROGRESS_POLL_S, left)
                time.sleep(step)
                left -= step
                if left > 0:
                    progress_poll(w)
            if not take_lock(w.root, w.every, version):
                return 0                          # lost the lock: another writer took over
    finally:
        drop_lock(w.root)


def claim_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="delivery_wake.py claim")
    ap.add_argument("--root")
    ap.add_argument("--seq", type=int, required=True)
    ap.add_argument("--session", required=True)
    a = ap.parse_args(argv)
    root = Path(a.root) if a.root else find_root()
    if root is None:
        print("delivery_wake: no .delivery/ folder found", file=sys.stderr)
        return 2
    ok, by = claim(root, a.seq, a.session)
    if not ok:
        print("event %d is held by %s" % (a.seq, by))
        return 1
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "claim":
        return claim_main(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", help="repository root (default: nearest with .delivery/)")
    ap.add_argument("--every", type=int, help="seconds between checks (default wake.every_s, else 300)")
    ap.add_argument("--quiet-min", type=float, help="minutes without a push that count as ended (default 20)")
    ap.add_argument("--forever", action="store_true", help="print each batch and keep going (for a monitor)")
    ap.add_argument("--status", action="store_true", help="print the whole status in one line and exit (no check)")
    ap.add_argument("--once", action="store_true", help="one check, print, exit")
    ap.add_argument("--seed", action="store_true", help="record what is on origin now, print nothing, exit")
    ap.add_argument("--no-takeover", action="store_true", help="never run a watcher pass")
    ap.add_argument("--writer", action="store_true", help="the one writer of the pane files and events (runs forever)")
    ap.add_argument("--read-events", action="store_true", help="print this session's unread wake events")
    ap.add_argument("--catchup", action="store_true", help="print the last 10 wake events, set the session's mark")
    ap.add_argument("--wake", action="store_true", help="wait in the background until there are events to read")
    ap.add_argument("--wake-rewake", action="store_true", help="--wake for an asyncRewake hook: news on stderr, exit 2")
    ap.add_argument("--pane", action="store_true", help="with --read-events: the pane module reads, mark the session as woken by it")
    ap.add_argument("--pane-mark", action="store_true", help="mark the session as woken by the pane module and exit")
    ap.add_argument("--session", help="the session id (for --read-events, --catchup, --wake)")
    ap.add_argument("--poll", type=float, default=WAKE_POLL_S, help=argparse.SUPPRESS)
    ap.add_argument("--max-s", type=float, default=WAKE_MAX_S, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    root = Path(args.root) if args.root else find_root()
    if root is None:
        print("delivery_wake: no .delivery/ folder found", file=sys.stderr)
        return 2
    if args.read_events or args.catchup or args.wake or args.wake_rewake or args.pane_mark:
        if not args.session:
            print("delivery_wake: --session ID is required", file=sys.stderr)
            return 2
        if args.pane or args.pane_mark:
            touch_pane_marker(root, args.session)
        if args.pane_mark:
            return 0
        if args.wake_rewake:
            return wake_rewake(root, args.session, args.poll, args.max_s)
        if args.wake:
            return wake_loop(root, args.session, args.poll, args.max_s)
        print_events(do_catchup(root, args.session) if args.catchup else do_read_events(root, args.session))
        return 0
    w = Wake(root)
    if args.every:
        w.every = args.every
    if args.quiet_min:
        w.quiet_min = args.quiet_min
    if args.status:
        print(w.status_one_line())
        return 0
    if args.seed:
        w.first = True
        w.tick()
        w.save()
        return 0
    if args.writer:
        return run_writer(w, args)
    if args.once:
        got = take_lock(root, w.every, "")             # the same lock, for this one cycle
        try:
            info = [] if args.no_takeover else w.takeover()
            news = w.tick()
            w.save()
            if got:
                append_events(root, info + news, w.now())
            w.write_status(news)
            w.save()
            if news or any(x.startswith("WATCHER pass failed") for x in info):
                print("\n".join(info + news), flush=True)
        finally:
            if got:
                drop_lock(root)
        return 0
    while True:
        # The takeover line is information: it rides with real news and never ends the wait by itself.
        info = [] if args.no_takeover else w.takeover()
        news = w.tick()
        w.save()
        if not args.seed:
            w.write_status(news)
        if news or any(x.startswith("WATCHER pass failed") for x in info):
            print("\n".join(info + news), flush=True)
            if not args.forever:
                return 0
        if args.once:
            return 0
        time.sleep(max(5, w.every))


if __name__ == "__main__":
    sys.exit(main())
