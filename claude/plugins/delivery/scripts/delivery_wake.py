#!/usr/bin/env python3
"""Delivery wake: watch every agent's work on its own timer, with no model, and wake the session only on news.

The session starts it once with run_in_background and starts it again after each wake. While it waits, no model
runs: it uses git, gh and local files only. It prints one line per piece of news, then exits, so the session wakes
once per change and needs no cron or loop of its own.

    delivery_wake.py [--root DIR] [--every SECONDS] [--quiet-min N] [--forever] [--seed] [--once] [--no-takeover]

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
             NO PUSH for such a row.
  shared     an agent row whose `branch` is a shared branch (no `<task>-` name, for example a join agent working
             on an integration branch): a push there speaks for the row's task, and the row is never NO PUSH.
  local      a local agent row with a log_path: a final READY / NOT READY line, or a quiet log.
  CI         every workflow run on the head of an open, non-draft pull request finished: green or red, once
             per head.
  events     ledger events of the kinds in `wake.kinds` (default: agent.needs_you, agent.stalled, agent.lost,
             agent.head_mismatch, train.green, train.red, train.merged, merge.failed, push.failed,
             post_merge.failed, install.failed, install.done).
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
  pop-up     each piece of news also shows a desktop notification (Windows toast, notify-send, osascript).
             `wake.notify: false` in .delivery/config.json, or --no-notify, turns it off.
"""
from __future__ import annotations

import argparse
import contextlib
import fnmatch
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import forge  # noqa: E402  the one place that starts the forge program (DS349)

DEFAULT_EVERY_S = 300
DEFAULT_QUIET_MIN = 20
DEFAULT_CLOUD_CHECK_MIN = 12      # the p75 of a cloud agent run; DL458
CLOUD_CHECK_MAX = 4
ENDED_RECORD = ("Built", "Live", "Dropped")
ACTIVE = ("queued", "running", "pushed", "stalled")
DEFAULT_KINDS = ("agent.needs_you", "agent.stalled", "agent.lost", "agent.head_mismatch", "train.green",
                 "train.red", "train.merged", "merge.failed", "push.failed", "post_merge.failed",
                 "install.failed", "install.done")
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
        self.kinds = tuple(w.get("kinds") or DEFAULT_KINDS)
        self.ignore = tuple(w.get("ignore_branches") or DEFAULT_IGNORE)
        self.state_path = self.root / ".delivery" / "state" / "wake.json"
        self.state = load_json(self.state_path, {})
        self.first = not self.state
        for k in ("heads", "told", "pushed_at", "verdict"):
            self.state.setdefault(k, {})
        self.git = ["git", "-c", "maintenance.auto=false", "-c", "gc.auto=0"]
        self.notify_on = w.get("notify", True) is not False
        self.status_path = self.root / ".delivery" / "state" / "wake-status.txt"
        self._act = {}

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

    def pr_verdict(self, branch, sha):
        """Verdict from the body of the pull request whose head is this branch at sha."""
        rc, out = self.sh.run(forge.command(["pr", "list", "--head", branch, "--state", "all", "--limit", "5", "--json",
                                           "body,headRefOid"]), cwd=str(self.root), timeout=60)
        try:
            prs = json.loads(out or "[]") if rc == 0 else []
        except ValueError:
            prs = []
        for p in prs:
            if p.get("headRefOid") == sha:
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
        news += self.ci(act)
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

    def no_push(self, heads, act):
        news = []
        now = self.now()
        for t, info in act.items():
            if any(b == t or b.startswith(t + "-") for b in heads) or any("@" in k and k.startswith(t + "@")
                                                                          for k in self.state["pushed_at"]):
                continue
            for a in info["rows"]:
                if a.get("where") == "local" and a.get("log_path"):
                    continue
                if a.get("branch") in heads:
                    continue                    # it works on a shared branch that exists (DL458)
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
        rc, out = self.sh.run(forge.command(["pr", "list", "--state", "open", "--limit", "100", "--json",
                                           "number,headRefName,headRefOid,isDraft"]), cwd=str(self.root), timeout=60)
        try:
            prs = json.loads(out or "[]") if rc == 0 else []
        except ValueError:
            prs = []
        news = []
        for p in prs:
            sha = p.get("headRefOid") or ""
            if self.state["told"].get("ci:%s" % p["number"], "").startswith(sha + ":"):
                continue
            rc, out = self.sh.run(forge.command(["run", "list", "--commit", sha, "--limit", "100", "--json",
                                               "name,status,conclusion"]), cwd=str(self.root), timeout=60)
            try:
                runs = json.loads(out or "[]") if rc == 0 else []
            except ValueError:
                runs = []
            if not runs or any(r.get("status") != "completed" for r in runs):
                continue
            # A cancelled run is held (delivery_watch cancels a branch's CI while a train's CI runs and re-runs it
            # after): no result yet, so nothing is told and the head is read again next tick.
            if any(r.get("conclusion") == "cancelled" for r in runs):
                continue
            m = TASK_RE.match(p.get("headRefName") or "")
            quiet = p.get("isDraft") and not (m and m.group(1) in act)   # an old draft is not news
            bad = sorted({r.get("name") for r in runs
                          if r.get("conclusion") not in ("success", "skipped", "neutral")})
            res = ("red: " + ", ".join(bad)) if bad else "green (%d runs)" % len(runs)
            self.state["told"]["ci:%s" % p["number"]] = "%s:%s" % (sha, res)
            if quiet:
                continue
            news.append("CI %s %sPR #%s %s %s" % (res, "draft " if p.get("isDraft") else "", p["number"],
                                                p.get("headRefName"), sha[:9]))
        return news

    def events(self, led):
        evs = led.get("events") or []
        cur = self.state.get("event_cursor")
        if cur is None:
            self.state["event_cursor"] = evs[-1].get("at") if evs else iso(self.now())
            self.state["event_seen"] = [json.dumps(e, sort_keys=True) for e in evs if e.get("at") == self.state["event_cursor"]]
            return []
        seen = set(self.state.get("event_seen") or [])
        news = []
        for e in evs:
            at = e.get("at") or ""
            sig = json.dumps(e, sort_keys=True)
            if at < cur or (at == cur and sig in seen):
                continue
            if e.get("kind") in self.kinds:
                news.append("EVENT %s %s" % (e.get("kind"), e.get("ref") or ""))
            if at > cur:
                cur, seen = at, set()
            seen.add(sig)
        self.state["event_cursor"], self.state["event_seen"] = cur, sorted(seen)
        return news

    # -- what the owner sees, with no model --
    def status_text(self, news):
        """One line: the check time, the active agents with their age, and the news count or 'ok'."""
        now = self.now()
        tz = self.cfg.get("tz")
        try:
            from zoneinfo import ZoneInfo
            local = now.astimezone(ZoneInfo(tz)) if tz else now
        except Exception:   # noqa: BLE001 - unknown zone: show UTC
            local = now
        parts = []
        for task in sorted(self._act):
            starts = [parse_iso(r.get("started")) for r in self._act[task].get("rows") or []]
            starts = [x for x in starts if x]
            parts.append("%s %dm" % (task, (now - max(starts)).total_seconds() // 60) if starts else task)
        shown = ", ".join(parts[:5]) + (" +%d" % (len(parts) - 5) if len(parts) > 5 else "")
        head = "%s %s" % (local.strftime("%H:%M"), ("%d news: %s" % (len(news), news[0])) if news else "ok")
        return "%s | %d agents%s" % (head, len(parts), (": " + shown) if shown else "")

    def write_status(self, news):
        line = self.status_text(news)
        try:
            self.status_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.status_path.with_suffix(".tmp")
            tmp.write_text(line + "\n", encoding="utf-8")
            os.replace(tmp, self.status_path)
            log = self.status_path.with_suffix(".log")
            old = log.read_text(encoding="utf-8").splitlines()[-499:] if log.exists() else []
            log.write_text("\n".join(old + [line] + ["  " + n for n in news]) + "\n", encoding="utf-8")
        except OSError:
            pass
        return line

    def notify(self, news):
        """A desktop pop-up per batch of news. Fire and forget; never fails the wake."""
        if not self.notify_on or not news:
            return
        title = "Delivery: %d news" % len(news) if len(news) > 1 else "Delivery"
        body = "\n".join(news[:4])[:300]
        try:
            if os.name == "nt":
                q = lambda t: t.replace("'", "''")   # noqa: E731 - PowerShell single-quote escape
                ps = ("[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]>$null;"
                      "$x=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
                      "[Windows.UI.Notifications.ToastTemplateType]::ToastText02);"
                      "$t=$x.GetElementsByTagName('text');"
                      "$t.Item(0).AppendChild($x.CreateTextNode('%s'))>$null;"
                      "$t.Item(1).AppendChild($x.CreateTextNode('%s'))>$null;"
                      "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("
                      "'{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe')"
                      ".Show([Windows.UI.Notifications.ToastNotification]::new($x))") % (q(title), q(body))
                subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **NO_WINDOW)
            elif sys.platform == "darwin":
                subprocess.Popen(["osascript", "-e", 'display notification %s with title %s'
                                  % (json.dumps(body), json.dumps(title))],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                subprocess.Popen(["notify-send", title, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass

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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", help="repository root (default: nearest with .delivery/)")
    ap.add_argument("--every", type=int, help="seconds between checks (default wake.every_s, else 300)")
    ap.add_argument("--quiet-min", type=float, help="minutes without a push that count as ended (default 20)")
    ap.add_argument("--forever", action="store_true", help="print each batch and keep going (for a monitor)")
    ap.add_argument("--once", action="store_true", help="one check, print, exit")
    ap.add_argument("--seed", action="store_true", help="record what is on origin now, print nothing, exit")
    ap.add_argument("--no-takeover", action="store_true", help="never run a watcher pass")
    ap.add_argument("--no-notify", action="store_true", help="no desktop pop-up for news")
    args = ap.parse_args(argv)
    root = Path(args.root) if args.root else find_root()
    if root is None:
        print("delivery_wake: no .delivery/ folder found", file=sys.stderr)
        return 2
    w = Wake(root)
    if args.every:
        w.every = args.every
    if args.quiet_min:
        w.quiet_min = args.quiet_min
    if args.no_notify:
        w.notify_on = False
    if args.seed:
        w.first = True
        w.tick()
        w.save()
        return 0
    while True:
        # The takeover line is information: it rides with real news and never ends the wait by itself.
        info = [] if args.no_takeover else w.takeover()
        news = w.tick()
        w.save()
        if not args.seed:
            w.write_status(news)
            w.notify(news)
        if news or any(x.startswith("WATCHER pass failed") for x in info):
            print("\n".join(info + news), flush=True)
            if not args.forever:
                return 0
        if args.once:
            return 0
        time.sleep(max(5, w.every))


if __name__ == "__main__":
    sys.exit(main())
