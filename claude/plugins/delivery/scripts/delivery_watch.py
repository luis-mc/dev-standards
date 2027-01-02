#!/usr/bin/env python3
"""Delivery watcher: a background loop with no model that acts on time-critical steps.

DELIVERYSPEC section 4(a) and owner decisions D5, D6. Each pass, against .delivery/ledger.json:

  agents    git ls-remote of the agent's branch, an injectable routine-status fetcher and the
            log file's mtime give head_sha, last_activity and state; an agent whose branch has
            been idle for more than twice its work estimate is `stalled`.
  trains    CI is read for the PR's CURRENT head (`gh pr view` then `gh run list --commit SHA
            --workflow ci.yml`), never from the PR's check list. When it is green and the train
            has no hold: `gh pr merge N --merge` (never --auto), then the next joined train is
            pushed and its ready PR opened. CI runs of the same branch for an older head are
            cancelled (`gh run cancel`).
  CI runs   while a train's CI runs, runs of other (non-train) branches, such as dependabot/*,
            are cancelled and recorded in held_runs; when no train's CI runs, they are re-run
            (`gh run rerun`).
  installs  configured update-state files (install_state_files: [{product, path}]).
  watchers  a heartbeat row.

.delivery/config.json decides what is allowed (delivery_config.py): `watcher.push_trains`,
`watcher.open_prs`, `watcher.merge_on_green`, `runner_plan.cancel_replaced_runs`,
`runner_plan.hold_dependabot_during_train`. All default to true, which is the 0.1.0 behaviour. A merge
runs only when the PR head is still the commit whose CI was green: `gh pr merge N --merge
--match-head-commit SHA`, never --auto.

Every gh and git call goes through one injectable Shell, so tests mock them. --once runs a single
pass; --dry-run prints the actions and performs none. Standard library only.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import delivery_ledger as L  # noqa: E402
import delivery_config as C  # noqa: E402
import ci_runs as CR  # noqa: E402
import hooklib as H  # noqa: E402
import forge  # noqa: E402  the one place that starts the forge program (DS349)

DEFAULT_INTERVAL = 60
DEFAULT_CHECK_MIN = 15
WORKFLOW = "ci.yml"
DEFAULT_LOST_AFTER_MIN = 15  # DL443: a cloud row whose branch never reached origin is lost after this
NEEDS_YOU_WINDOW_H = 24      # DL443: only rows closed this recently raise agent.needs_you (old ledgers stay quiet)
ENDED_STATES = ("done", "failed", "stopped", "empty")
NOT_READY_QUIET_MIN = 10     # DL396: a terminal NOT READY closes the row only after this many quiet minutes
_NOT_READY_FINAL_RE = re.compile(r"^NOT READY(?::\s+\S.*)?$")
_IN_PROGRESS_RE = re.compile(r"\b(in[ -]progress|wip|working)\b", re.I)
ACTIVE_CI_STATES = ("pushed", "ci")
CI_RUNS_MIN_INTERVAL_S = 60
# DS260: a failed first step with one of these names means no project step ran
INFRA_SETUP_STEPS = ("set up job", "set up runner", "initialize containers", "checkout", "run actions/checkout")
# DS260: a pattern that is only an infrastructure sign next to one of these words in the log
INFRA_PATTERN_CONTEXT = {"The operation was canceled": r"docker pull|pulling from|\bapt(-get)?\b|\bdpkg\b|layer"}


# DL109: on Windows a console child of a process with no visible console opens its own window; every gh and git
# call the watcher makes would flash one. CREATE_NO_WINDOW keeps them hidden.
NO_WINDOW = {"creationflags": 0x08000000} if os.name == "nt" else {}


class Shell:
    """The one seam for gh and git. run(argv, cwd) -> (returncode, stdout, stderr). A forge argv goes through forge."""

    def run(self, argv: list[str], cwd=None, timeout: int = 120):
        args = forge.args_of(argv)
        kw = dict(cwd=cwd, text=True, encoding="utf-8", errors="replace", timeout=timeout, **NO_WINDOW)
        try:
            p = forge.run(args, **kw) if args is not None else subprocess.run(argv, capture_output=True, **kw)
            return p.returncode, p.stdout, p.stderr
        except (OSError, subprocess.SubprocessError) as exc:
            return 127, "", str(exc)

    def spawn(self, argv: list[str], cwd=None):
        """Start a long-running child without waiting; None when it cannot start."""
        try:
            return subprocess.Popen(argv, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, **NO_WINDOW)
        except OSError:
            return None


OK_CONCLUSIONS = ("success", "skipped")      # a skipped run counts as success (DL-03)
HARD_FAIL_CONCLUSIONS = ("failure", "timed_out", "startup_failure")  # DL560: never hidden by a newer run
_ON_PR_RE = re.compile(r"\bpull_request(?:_target)?\b")


_PR_HEAD_TYPES = ("opened", "synchronize", "reopened")


def _runs_on_every_pr_commit(block: list) -> bool:
    """True when the `on:` block (its lines) starts the workflow for every commit pushed to a pull request: a
    pull_request trigger with no paths filter and, when types are given, opened, synchronize or reopened among them.
    A closed-only trigger (cleanup) or a paths filter (runs only when some files change) never has a run to wait for
    on most heads, so such a workflow is not required (DL-03)."""
    text = "\n".join(block)
    if not _ON_PR_RE.search(text):
        return False
    pr_at = None
    for i, ln in enumerate(block):
        if re.match(r"^\s*pull_request(?:_target)?\s*:", ln):
            pr_at = i
            break
    if pr_at is None:                     # inline form: `on: [push, pull_request]` or `on: pull_request`
        return True
    indent = len(block[pr_at]) - len(block[pr_at].lstrip())
    sub = []
    for ln in block[pr_at + 1:]:
        if ln.strip() and len(ln) - len(ln.lstrip()) <= indent:
            break
        sub.append(ln)
    body = "\n".join(sub)
    if re.search(r"^\s*paths(?:-ignore)?\s*:", body, re.M):
        return False
    m = re.search(r"^\s*types\s*:\s*(.*)$", body, re.M)
    if m:
        kinds = set(re.findall(r"[a-z_]+", m.group(1)))
        if not kinds:                     # a block list on the next lines
            kinds = set(re.findall(r"^\s*-\s*([a-z_]+)", body[m.end():], re.M))
        return bool(kinds & set(_PR_HEAD_TYPES))
    return True


def pr_workflows(root) -> list:
    """The workflow files under .github/workflows that run on every pull-request commit (DL-03). A workflow that
    runs only on push, only when a pull request closes, or only when some paths change is not in the list."""
    out = []
    d = Path(root) / ".github" / "workflows"
    try:
        files = sorted(p for p in d.iterdir() if p.suffix in (".yml", ".yaml"))
    except OSError:
        return out
    for p in files:
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        block, inside = [], False
        for ln in lines:
            m = re.match(r"""^["']?on["']?\s*:(.*)$""", ln)
            if m:
                inside = True
                block.append(m.group(1))
            elif inside and (not ln.strip() or ln[:1] in " \t#-"):
                block.append(ln.split("#")[0])
            elif inside:
                break
        if _runs_on_every_pr_commit(block):
            out.append(p.name)
    return out


def ci_wall(runs: list, state: str) -> dict:
    """DL168: when the CI runs of one commit started and ended, for the ledger. Empty unless the state is final."""
    if state not in ("success", "failure"):
        return {}
    starts = [r.get("started_at") or r.get("created_at") for r in runs if isinstance(r, dict)]
    ends = [r.get("updated_at") for r in runs if isinstance(r, dict)]
    starts = [x for x in starts if isinstance(x, str) and x]
    ends = [x for x in ends if isinstance(x, str) and x]
    if not starts or not ends:
        return {}
    return {"run_started_at": min(starts), "run_completed_at": max(ends)}


def ci_state_from_runs(runs: list[dict], required: list[str] | None = None) -> str:
    """queued (a required workflow has no run yet), running, success or failure for the runs of one commit.
    Success needs every required workflow's latest run completed with conclusion success (DL-03); a sibling
    workflow that finished first never counts for another. Runs carry `_workflow` (the file asked for)."""
    required = required or [WORKFLOW]
    latest: dict[str, dict] = {}
    for r in runs or []:
        key = r.get("_workflow") or r.get("workflow") or WORKFLOW
        if key not in latest or (r.get("id") or 0) >= (latest[key].get("id") or 0):
            latest[key] = r
    mine = [latest[w] for w in required if w in latest]
    # DL560: a run that failed on this head stays red. Only a re-run of that same run (same id, a new
    # attempt) can clear it; a newer run of the workflow (a PR edit, reopen or base change, often with
    # its jobs skipped) never hides it.
    for r in runs or []:
        key = r.get("_workflow") or r.get("workflow") or WORKFLOW
        if key in required and r is not latest.get(key) and r.get("id") != (latest.get(key) or {}).get("id") \
                and r.get("status") == "completed" and r.get("conclusion") in HARD_FAIL_CONCLUSIONS:
            return "failure"
    if any(r.get("status") != "completed" for r in mine):
        return "running"
    if any(r.get("conclusion") not in OK_CONCLUSIONS for r in mine):
        return "failure"
    if len(mine) < len(required):
        return "queued" if not mine else "running"
    return "success"


DOCS_SUMMARIES = ".delivery/docs-summaries.md"


BATCH_MAX_S = 10.0         # DL575: a waiting ledger change is written at the latest this long after it was made
LEDGER_BEAT_MIN = 10.0     # DL575: minutes between refreshes of the watcher's ledger row


class Watcher:
    def __init__(self, root, sh=None, dry_run=False, now=None, routine_fetcher=None,
                 out=print, repo=None, ci_runs=True):
        self.root = Path(root)
        self.sh = sh or Shell()
        self.dry = dry_run
        self._now = now or L.utcnow
        self.routine_fetcher = routine_fetcher or (lambda agent: None)
        self.out = out
        self.cfg = L.load_config(self.root)
        self.flags = C.watcher_flags(self.cfg)
        self.rp = C.runner_plan_flags(self.cfg)
        self._bad_ci_logged: set = set()
        self._extras_logged: set = set()
        self._extra_required: list = []
        self._ready_cache: dict = {}
        self.repo = repo
        self.ci_runs = ci_runs
        self.repo_args = ["--repo", repo] if repo else []
        self.actions: list[list[str]] = []
        self._batch: list | None = None       # DL575: changes waiting for one ledger write; None = write at once
        self._batch_since = 0.0

    # -- seams --
    def now(self) -> datetime:
        return self._now()

    def read(self, argv: list[str]):
        return self.sh.run(argv, cwd=str(self.root))

    def act(self, argv: list[str]):
        """A write (merge, push, cancel, rerun, pr create). Dry run only prints it."""
        if forge.args_of(argv) is not None and argv[1:3] == ["pr", "merge"] and any(a.startswith("--auto") for a in argv):
            raise AssertionError("gh pr merge --auto is never used (D5)")
        self.actions.append(argv)
        if self.dry:
            self.out("dry-run: " + " ".join(argv))
            return 0, "", ""
        return self.sh.run(argv, cwd=str(self.root))

    def _forge(self, args):
        """The runner for forge.via (DL504): a neutral operation goes through the same seams as the raw
        calls did. Writes go through act (dry run, action list); the rest through read. --repo as before."""
        args = list(args)
        if self.repo_args and args[:1] in (["pr"], ["run"]):
            args += self.repo_args
        argv = forge.command(args)
        writes = (["run", "cancel"], ["run", "rerun"], ["pr", "merge"], ["pr", "update-branch"], ["pr", "create"])
        return self.act(argv) if args[:2] in writes else self.read(argv)

    def _neutral(self, name, *args, **kw):
        """forge.<name>(*args) through the seams; None when the host failed."""
        try:
            with forge.via(self._forge):
                return getattr(forge, name)(*args, **kw)
        except forge.ForgeError:
            return None

    def _forge_write(self, name, *args, **kw):
        """A neutral write through act: (rc, stdout, stderr) as the raw call gave them."""
        try:
            with forge.via(self._forge):
                getattr(forge, name)(*args, **kw)
            return 0, "", ""
        except forge.ForgeError as exc:
            return exc.returncode or 1, exc.stdout or "", exc.stderr or ""

    def _cancel_run(self, run_id):
        return self._forge_write("run_cancel", run_id)[0]

    def _rerun_run(self, run_id, failed_only=False):
        return self._forge_write("run_rerun", run_id, failed_only=failed_only)

    def mut(self, fn) -> None:
        if self.dry:
            return
        if self._batch is None:
            L.update(self.root, fn, wait=5)
            return
        if not self._batch:
            self._batch_since = time.monotonic()
        self._batch.append(fn)
        if time.monotonic() - self._batch_since >= BATCH_MAX_S:
            self.flush()

    # -- one write for many changes (DL575) --
    @contextlib.contextmanager
    def batched(self):
        """Collect the changes made inside and write the ledger once, at the end or every BATCH_MAX_S seconds, so a
        slow pass hides nothing from the hooks for long. No lock is held while git or the host is asked. Each change
        runs on the ledger as freshly loaded. The train passes never batch: a merge or push is recorded at once."""
        self._batch = []
        try:
            yield
        finally:
            try:
                self.flush()
            finally:
                self._batch = None

    def flush(self) -> None:
        fns, self._batch = self._batch or [], []
        if not fns:
            return

        def every(led):
            for fn in fns:
                fn(led)
        try:
            L.update(self.root, every, wait=5)
        except L.LockBusy:
            raise                                  # nothing was written; the next pass finds the same changes
        except Exception as exc:  # noqa: BLE001 - one bad change must not lose the others
            if len(fns) == 1:
                raise
            self.out("delivery_watch: a batch of %d changes failed (%s); writing them one by one" % (len(fns), exc))
            for fn in fns:
                try:
                    L.update(self.root, fn, wait=5)
                except L.LockBusy:
                    raise
                except Exception as one:  # noqa: BLE001
                    self.out("delivery_watch: change refused: %s" % one)

    def view(self) -> dict:
        """The ledger with the waiting changes applied (in memory), for a pass that reads what the last one changed."""
        led = L.load(self.root)
        for fn in self._batch or []:
            with contextlib.suppress(Exception):
                fn(led)
        return led

    # -- agents --
    def pass_agents(self) -> None:
        led = L.load(self.root)
        now = self.now()
        self._fetched = False
        self._default = None
        for idx, a in enumerate(led["agents"]):
            if a.get("state") not in ("queued", "running", "pushed", "stalled"):
                continue
            changes: dict = {}
            activity = L.parse_iso(a.get("last_activity")) or L.parse_iso(a.get("started"))
            branch = a.get("branch")
            remote_seen = None
            if branch and a.get("where") != "cloud-skip":
                rc, out, _ = self.read(["git", "ls-remote", "origin", "refs/heads/%s" % branch])
                sha = out.split()[0] if rc == 0 and out.strip() else None
                remote_seen = bool(sha) if rc == 0 else None
                if sha and a.get("head_sha") and sha != a.get("head_sha") and self._head_mismatch(a["head_sha"], sha):
                    self._event("agent.head_mismatch", "%s %s reported %s, origin %s" % (
                        a.get("task") or a.get("id"), branch, a["head_sha"][:7], sha[:7]))
                if sha and sha != a.get("head_sha"):
                    changes["head_sha"] = sha
                    activity = now
                    if a.get("state") in ("queued", "running", "stalled"):
                        changes["state"] = "pushed"
            lp = a.get("log_path")
            if lp:
                try:
                    m = datetime.fromtimestamp(os.stat(lp).st_mtime, tz=now.tzinfo)
                    if not activity or m > activity:
                        activity = m
                except OSError:
                    pass
            routine = self.routine_fetcher(a) if a.get("where") == "cloud" else None
            if isinstance(routine, dict):
                if routine.get("state") in ("done", "failed", "stopped", "running", "empty"):
                    changes["state"] = routine["state"]
                ra = L.parse_iso(routine.get("last_activity"))
                if ra and (not activity or ra > activity):
                    activity = ra
            if activity:
                changes["last_activity"] = L.iso(activity)
            state = changes.get("state", a.get("state"))
            work = ((a.get("eta") or {}).get("breakdown") or {}).get("work")
            if state in ("running", "pushed", "stalled") and work and activity:
                idle = (now - activity).total_seconds() / 60.0
                if idle > 2 * float(work):
                    changes["state"] = "stalled"
                elif state == "stalled":
                    changes["state"] = "running"
            if (changes.get("state") or a.get("state")) in ("queued", "running", "pushed", "stalled"):
                closed = self.branch_signal(a, changes.get("head_sha") or a.get("head_sha"), branch, remote_seen)
                if closed:
                    changes.update(closed)
            if self._is_lost(a, changes, remote_seen, now):
                changes.update({"state": "lost", "lost_at": L.iso(now),
                                "close_reason": "no push to %s after %d min" % (branch, self.lost_after_min())})
            changes = {k: v for k, v in changes.items() if k not in a or a[k] != v}     # DL575: only what differs
            if changes:
                self._apply_agent(idx, a, changes)
        self.pass_needs_you()

    # -- lost agents and owner hand-offs (DL443, D399) --
    def lost_after_min(self) -> float:
        w = self.cfg.get("watcher") if isinstance(self.cfg.get("watcher"), dict) else {}
        try:
            return float(w.get("lost_after_min") or DEFAULT_LOST_AFTER_MIN)
        except (TypeError, ValueError):
            return float(DEFAULT_LOST_AFTER_MIN)

    def _is_lost(self, a: dict, changes: dict, remote_seen, now) -> bool:
        """A running cloud row with a branch that origin has never had, started lost_after_min or more ago.
        A branch the ledger saw before is `deleted` (DL-32a), not lost; a row with no branch is not judged."""
        if a.get("where") != "cloud" or a.get("state") != "running" or not a.get("branch"):
            return False
        if remote_seen is not False or a.get("head_sha") or changes.get("state") not in (None, "running"):
            return False
        started = L.parse_iso(a.get("started"))
        return bool(started) and (now - started).total_seconds() >= self.lost_after_min() * 60

    def _head_mismatch(self, reported: str, origin: str) -> bool:
        """True when origin's head does not build on the head last reported for the row (a rewrite or a wrong
        report). A normal push, whose new head descends from the old one, is no mismatch."""
        self._fetch_once()
        rc, _, _ = self.read(["git", "merge-base", "--is-ancestor", reported, origin])
        return rc != 0

    def _event(self, kind: str, ref: str) -> None:
        self.mut(lambda led: L.add_event(led, kind, ref, "delivery_watch"))
        if self.dry:
            self.out("dry-run: event %s %s" % (kind, ref))

    def _needs_you_reason(self, a: dict):
        """Why a closed row needs the owner, or None: a final NOT READY, or an end with no push."""
        if a.get("done_by") == "report-not-ready" or a.get("result") == "not-ready":
            return a.get("close_reason") or "NOT READY"
        if a.get("state") in ENDED_STATES and a.get("branch") and not a.get("head_sha"):
            return "ended with no push"
        return None

    def pass_needs_you(self) -> None:
        """DL443: each row that closed NOT READY or ended with no push gets one agent.needs_you event, which wakes
        the session. DL-137: it changes no task status; the session decides what the owner must do. Rows closed
        long ago are left alone."""
        led = self.view()
        now = self.now()
        for a in led["agents"]:
            if a.get("needs_you_at") or a.get("state") not in ENDED_STATES:
                continue
            closed = L.parse_iso(a.get("done_at") or a.get("finished_at") or a.get("last_activity"))
            if closed and (now - closed).total_seconds() > NEEDS_YOU_WINDOW_H * 3600:
                continue
            reason = self._needs_you_reason(a)
            if not reason:
                continue
            task = str(a.get("task") or a.get("id"))
            ident = (a.get("id"), a.get("branch"), a.get("task"))

            def fn(led2, ident=ident, task=task, reason=reason):
                row = next((x for x in led2["agents"] if (x.get("id"), x.get("branch"), x.get("task")) == ident), None)
                if row is None or row.get("needs_you_at"):
                    return
                row["needs_you_at"] = L.iso(now)
                row["needs_you_reason"] = reason
                L.add_event(led2, "agent.needs_you", "%s %s" % (task, reason), "delivery_watch")
            self.mut(fn)
            if self.dry:
                self.out("dry-run: needs you %s: %s" % (task, reason))

    # -- branch signals (DL14, D20): how a finished agent row is closed without claude.ai --
    def _default_branch(self) -> str:
        if getattr(self, "_default", None) is None:
            rc, out, _ = self.read(["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"])
            name = out.strip().split("/", 1)[1] if rc == 0 and "/" in out.strip() else "main"
            self._default = name
        return self._default

    def _fetch_once(self) -> None:
        """One fetch per tick, only when a row needs it."""
        if not getattr(self, "_fetched", False):
            self._fetched = True
            self.read(["git", "fetch", "--quiet", "origin"])

    def _report_verdict(self, a: dict, branch: str):
        """'ready', 'not-ready' or None from the last non-empty line of the branch's report file."""
        ref = "origin/%s" % branch
        paths = [a["report"]] if a.get("report") else []
        if not paths and a.get("task"):
            rc, out, _ = self.read(["git", "ls-tree", "-r", "--name-only", ref, "--", "docs/work/"])
            if rc == 0:
                # DS320 (RD-C3): match the task ID anywhere in the path, so docs/work/<task>/<name>.md is found too
                tid = re.compile(r"(?:^|/)%s(?![0-9])" % re.escape(str(a["task"])))
                paths = [x for x in out.split() if tid.search(x) and x.endswith(".md")]
        for path in paths:
            rc, out, _ = self.read(["git", "show", "%s:%s" % (ref, path)])
            lines = [x.strip() for x in out.splitlines() if x.strip()] if rc == 0 else []
            if lines and lines[-1].startswith("NOT READY"):
                last = lines[-1]       # DL396: only a terminal form is final; an in-progress form keeps the row open
                if _NOT_READY_FINAL_RE.match(last) and not _IN_PROGRESS_RE.search(last):
                    self._report_line = last          # DL443: the reason the needs-you event carries
                    return "not-ready"
                return None
            if lines and lines[-1].startswith("READY"):
                return "ready"
        return None

    def branch_signal(self, a: dict, head, branch, remote_seen):
        """Fields that close an open agent row, or None. Signals: merged, deleted, report-ready, report-not-ready.
        `remote_seen` is False when ls-remote failed (nothing is concluded then)."""
        if not branch or a.get("where") == "cloud-skip" or remote_seen is None:
            return None
        done = lambda by: {"state": "done", "done_by": by, "needs_check": by == "report-not-ready",
                           "done_at": L.iso(self.now()), "finished_at": L.iso(self.now())}
        if not remote_seen:                               # ls-remote answered, no such branch
            # Only a branch the ledger saw before counts as deleted. A branch that never appeared is an agent that
            # has not pushed yet (a late start is common); the session check after the ETA covers it (DL-32a).
            return done("deleted") if a.get("head_sha") else None
        self._fetch_once()
        default = self._default_branch()
        if head and a.get("head_sha"):                    # the ledger saw the branch before this tick
            rc, tip, _ = self.read(["git", "rev-parse", "origin/%s" % default])
            if rc == 0 and tip.strip() != head:
                rc, _, _ = self.read(["git", "merge-base", "--is-ancestor", head, "origin/%s" % default])
                if rc == 0:
                    return done("merged")
        verdict = self._report_verdict(a, branch)
        if not verdict:
            return None
        out = done("report-" + verdict)
        rc, when, _ = self.read(["git", "log", "-1", "--format=%cI", "origin/%s" % branch])   # DL168: the report push
        stamp = L.parse_iso(when.strip()) if rc == 0 and when.strip() else None
        if verdict == "not-ready" and stamp and (self.now() - stamp).total_seconds() < NOT_READY_QUIET_MIN * 60:
            return None                                   # DL396: commits still arrive; close on a quiet pass
        out["finished_at"] = L.iso(stamp) if stamp else out["done_at"]
        if verdict == "not-ready":
            out["close_reason"] = getattr(self, "_report_line", None) or "NOT READY"
        return out

    def _apply_agent(self, idx: int, before: dict, changes: dict) -> None:
        def fn(led):
            row = next((x for x in led["agents"] if x.get("id") == before.get("id") and
                        x.get("branch") == before.get("branch") and x.get("task") == before.get("task")), None)
            if row is None or row.get("state") != before.get("state"):
                return                  # closed or moved by a hook since it was read: the next pass looks again
            if changes.get("state") and changes["state"] != row.get("state"):
                by = changes.get("done_by")
                L.add_event(led, "agent.%s" % changes["state"],
                            str(row.get("task") or row.get("id")) + (" by %s" % by if by else ""), "delivery_watch")
            row.update(changes)
        self.mut(fn)
        if self.dry:
            self.out("dry-run: agent %s -> %s" % (before.get("task"), changes))

    # -- agent checks (DS33, DL-32) --
    def check_interval_min(self) -> float:
        w = self.cfg.get("watcher") if isinstance(self.cfg.get("watcher"), dict) else {}
        try:
            return float(w.get("check_interval_min") or self.cfg.get("check_interval_min") or DEFAULT_CHECK_MIN)
        except (TypeError, ValueError):
            return float(DEFAULT_CHECK_MIN)

    def _cloud_pr(self, a: dict):
        """The agent's newest PR: by its branch, else by the task id prefix claude/<task>-*. None when unknown."""
        branch = a.get("branch")
        found = None
        if branch:
            found = self._neutral("prs_cloud", head=branch)
        if not found and a.get("task"):
            found = self._neutral("prs_cloud", search="head:claude/%s-" % a["task"])
        if not isinstance(found, list):
            return None
        return max(found, key=lambda p: p.get("number") or 0) if found else None

    def check_agent(self, a: dict) -> dict:
        """Read one running agent's real signs of life. Returns the fields to record. It never returns a
        state: only the routine fetcher in pass_agents may say an agent ended (no done by guess)."""
        now = self.now()
        ch: dict = {"last_checked": L.iso(now)}
        newest = L.parse_iso(a.get("last_activity")) or L.parse_iso(a.get("started"))
        notes = []

        def see(dt):
            nonlocal newest
            if dt and (not newest or dt > newest):
                newest = dt

        if str(a.get("id", "")).startswith("trig_") or a.get("where") == "cloud":
            pr = self._cloud_pr(a)
            if pr is None:
                notes.append("no PR yet")
            else:
                ch["head_sha"] = pr.get("head_sha") or a.get("head_sha")
                ch["branch"] = pr.get("head_ref") or a.get("branch")
                ch["pr"] = pr.get("number")
                dates = [L.parse_iso(d) for d in pr.get("commit_dates") or []]
                see(max([d for d in dates if d], default=None))
                notes.append("PR #%s %s" % (pr.get("number"),
                                            "draft" if pr.get("draft") else str(pr.get("state") or "").lower()))
                if ch["head_sha"]:
                    runs = self._neutral("runs_list", commit=ch["head_sha"], limit=20)
                    if isinstance(runs, list) and runs:
                        open_ = [r for r in runs if r.get("status") != "completed"]
                        bad = [r for r in runs if r.get("status") == "completed"
                               and r.get("conclusion") not in ("success", "skipped", "neutral")]
                        notes.append("runs %d, %d open, %d failed" % (len(runs), len(open_), len(bad)))
                        for r in runs:
                            see(L.parse_iso(r.get("updated_at")) or L.parse_iso(r.get("created_at")))
                        if open_:
                            see(now)    # CI in progress for its head is activity
        else:
            lp = a.get("log_path")
            if lp:
                try:
                    see(datetime.fromtimestamp(os.stat(lp).st_mtime, tz=now.tzinfo))
                    notes.append("log updated")
                except OSError:
                    notes.append("log missing")
            if a.get("branch"):
                rc, out, _ = self.read(["git", "ls-remote", "origin", "refs/heads/%s" % a["branch"]])
                if rc == 0 and out.strip():
                    ch["head_sha"] = out.split()[0]
                    notes.append("branch head %s" % ch["head_sha"][:7])
        if newest:
            ch["last_activity"] = L.iso(newest)
        eta = (a.get("eta") or {}).get("breakdown") or {}
        limit = float(eta.get("work") or 0) + float(eta.get("checks") or 0)
        idle = (now - newest).total_seconds() / 60.0 if newest else None
        ch["stalled"] = bool(limit and idle is not None and idle > limit)
        if ch["stalled"]:
            notes.append("STALLED: no activity for %d min (limit %d)" % (idle, limit))
        ch["check_note"] = "; ".join(notes)[:300]
        return ch

    def pass_checks(self) -> None:
        """Every check_interval_min (default 15) each `running` agent row is checked and last_checked recorded,
        independent of the session (its cron only fires when the session is idle: DL-32)."""
        led = self.view()
        now = self.now()
        every = self.check_interval_min()
        for a in led["agents"]:
            if a.get("state") != "running":
                continue
            last = L.parse_iso(a.get("last_checked"))
            if last and (now - last).total_seconds() / 60.0 < every:
                continue
            ch = self.check_agent(a)
            ident = (a.get("id"), a.get("branch"), a.get("task"))

            def fn(led2, ident=ident, ch=ch):
                row = next((x for x in led2["agents"]
                            if (x.get("id"), x.get("branch"), x.get("task")) == ident), None)
                if row is None or row.get("state") != "running":
                    return
                row.update(ch)
                L.add_event(led2, "agent.checked", "%s %s" % (row.get("task") or row.get("id"), ch.get("check_note", "")),
                            "delivery_watch")
            self.mut(fn)
            if self.dry:
                self.out("dry-run: check %s -> %s" % (a.get("task") or a.get("id"), ch))

    # -- trains --
    def current_head(self, train: dict):
        pr = train.get("pr")
        data = self._neutral("pr_get", pr)
        if not isinstance(data, dict):
            return None, None
        return data.get("head_sha"), (data.get("state") or "").upper() or None

    def runs_for_commit(self, sha: str, train: dict | None = None, ready_at: datetime | None = None):
        """The runs that count for one commit; None when gh failed. The configured workflows (watcher.ci_workflows)
        are listed one by one. DL298: one more listing without --workflow adds every other workflow that has a
        pull_request run on the head (a path-filtered one that never started adds nothing). Runs created before
        `ready_at` (draft-time runs) are dropped."""
        self._extra_required = []
        out = []
        needed = self.workflows_needed()
        for wf in needed:
            data = self._neutral("runs_list", commit=sha, workflow=wf, limit=100)
            if not isinstance(data, list):
                return None
            out += [dict(r, _workflow=wf) for r in data
                    if isinstance(r, dict) and str(r.get("head_sha", sha)).startswith(sha[:7])]
        if needed:
            everything = self._neutral("runs_list", commit=sha, limit=100, workflow_ids=True)
            if not isinstance(everything, list):
                return None
            out += self._extra_runs(sha, out, everything, train)
        if ready_at is not None:
            out = [r for r in out if not self._before(r, ready_at)]
        contexts = C.cloud_contexts(self.root, self.cfg)
        if contexts:
            statuses = self.statuses_for_commit(sha, contexts)
            if statuses is None:
                return None
            out += statuses
        return out

    @staticmethod
    def _before(run: dict, when: datetime) -> bool:
        made = L.parse_iso(run.get("created_at"))
        return made is not None and made < when

    def _extra_runs(self, sha: str, configured: list, everything: list, train) -> list:
        """Runs of workflows that are not configured: event pull_request only, not in watcher.ignore_workflows."""
        known_ids = {r.get("id") for r in configured}
        known_wf = {r.get("workflow_id") for r in configured if r.get("workflow_id")}
        known_names = {str(r.get("workflow")).lower() for r in configured if r.get("workflow")}
        ignored = self._ignored_names()
        extra = []
        for r in everything:
            if not isinstance(r, dict) or not str(r.get("head_sha", sha)).startswith(sha[:7]):
                continue
            name = str(r.get("workflow") or "")
            if r.get("event") != "pull_request" or not name or r.get("id") in known_ids \
                    or r.get("workflow_id") in known_wf or name.lower() in known_names \
                    or name.lower() in ignored:
                continue
            extra.append(dict(r, _workflow="extra:" + name))
        names = sorted({r["_workflow"] for r in extra})
        self._extra_required = names
        key = (train or {}).get("id") or sha
        if names and key not in self._extras_logged:
            self._extras_logged.add(key)
            self.out("train %s: extra workflows joined the required set: %s" %
                     ((train or {}).get("id") or sha[:7], ", ".join(n[6:] for n in names)))
        return extra

    def _ignored_names(self) -> set:
        """watcher.ignore_workflows as lower-case workflow names; a file entry is read as the `name:` of that file."""
        names = set()
        for item in C.ignore_workflows(self.cfg):
            names.add(item.lower())
            if item.lower().endswith((".yml", ".yaml")):
                names.add(Path(item).stem.lower())
                try:
                    text = (self.root / ".github" / "workflows" / item).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                m = re.search(r"""^name\s*:\s*["']?([^"'#\n]+?)["']?\s*(?:#.*)?$""", text, re.M)
                if m:
                    names.add(m.group(1).strip().lower())
        return names

    def ready_info(self, train: dict, head: str):
        """(is_draft, ready_at) for the train's PR. ready_at is the last ready_for_review event when there was
        one, else the PR's createdAt; None when unknown (then no run is dropped)."""
        pr = train.get("pr")
        data = self._neutral("pr_facts", pr)
        if not isinstance(data, dict):
            return False, None
        draft = data.get("draft") is True
        ready = L.parse_iso(data.get("created_at"))
        key = (pr, head)
        if key in self._ready_cache and not draft:
            return draft, self._ready_cache[key]
        texts = self._neutral("pr_ready_stamps", self.repo or "{owner}/{repo}", pr)
        if texts is not None:
            stamps = [x for x in (L.parse_iso(t) for t in texts) if x]
            if stamps:
                ready = max(stamps)
        if not draft:
            self._ready_cache[key] = ready
        return draft, ready

    def head_ci(self, train: dict, head: str):
        """(runs, state) for the train's head; (None, None) when gh failed. A PR that is still a draft is never green."""
        draft, ready = self.ready_info(train, head)
        runs = self.runs_for_commit(head, train, ready)
        if runs is None:
            return None, None
        state = ci_state_from_runs(runs, self.ci_required())
        if draft and state == "success":
            state = "queued"
        return runs, state

    def ci_required(self) -> list:
        """What must be green for a train: the workflow files (options a and b) and the commit-status contexts of
        the cloud shards (option c). The same rule for all three: the newest result of each is success (DL15)."""
        return self.workflows_needed() + list(self._extra_required) + C.cloud_contexts(self.root, self.cfg)

    def workflows_needed(self) -> list:
        """The workflow files to read. Empty when every chosen OS is cloud: option c uses no GitHub Actions."""
        opts = C.ci_options(self.cfg)
        if opts and all(v == "cloud" for v in opts.values()):
            return []
        if C._section(self.cfg, "watcher").get("ci_workflows"):
            return list(C.ci_workflows(self.cfg))   # the owner's list is the required set (DL-03)
        found = pr_workflows(self.root)
        # nothing configured: every workflow that runs on each pull-request commit; else the default guess
        return found or list(C.ci_workflows(self.cfg))

    def statuses_for_commit(self, sha: str, contexts: list):
        """Option c results as run-shaped rows, one per posted context; None when gh failed. A context with no status
        yet has no row, which the state rule reads as queued."""
        data = self._neutral("commit_statuses", self.repo or "{owner}/{repo}", sha)
        if not isinstance(data, list):
            return None
        out = []
        for st in data:
            if st.get("context") not in contexts:
                continue
            state = st.get("state")
            out.append({"_workflow": st["context"], "id": st.get("id") or 0, "head_sha": sha,
                        "status": "completed" if state in ("success", "failure", "error") else "in_progress",
                        "conclusion": "success" if state == "success" else "failure"})
        return out

    def _head_is_bot(self, head: str):
        """DL381: True/False for the author and committer of `head`; None when the lookup fails."""
        logins = self._neutral("commit_logins", self.repo or "{owner}/{repo}", head)
        if not logins:
            return None
        return any(x.endswith("[bot]") or x == "github-actions" for x in logins)

    def _run_has_failed_job(self, run_id):
        """DL381: True/False for a failed job in the run; None when `gh run view` fails."""
        data = self._neutral("run_get", run_id)
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            return None
        return any(isinstance(j, dict) and j.get("conclusion") in ("failure", "timed_out", "startup_failure")
                   for j in data["jobs"])

    def cancel_superseded(self, train: dict, head: str) -> list[int]:
        """DL381: cancel an older run only when the newer head has its own run, is not a bot push,
        and the older run has no failed job (unless ci_watch.cancel_on_red). Every skip is logged."""
        data = self._neutral("runs_list", branch=train["branch"], workflow=WORKFLOW, limit=50) or []
        older = [r for r in data if r.get("status") in ("queued", "in_progress", "waiting", "pending")
                 and not str(r.get("head_sha", "")).startswith(head[:7])]
        if not older:
            return []
        logged = self.__dict__.setdefault("_cancel_skip_logged", set())

        def skip(run_id, reason):
            if (run_id, reason) not in logged:
                logged.add((run_id, reason))
                self.mut(lambda led: L.add_event(led, "ci.cancel_skipped", "%s %s %s" % (train["id"], run_id, reason),
                                                 "delivery_watch"))

        ids = [r["id"] for r in older]
        if not any(str(r.get("head_sha", "")).startswith(head[:7]) for r in data):
            for i in ids:
                skip(i, "no_newer_run")
            return []
        bot = self._head_is_bot(head)
        if bot is not False:
            for i in ids:
                skip(i, "bot_head" if bot else "unknown")
            return []
        sec = self.cfg.get("ci_watch") if isinstance(self.cfg, dict) else None
        on_red = isinstance(sec, dict) and sec.get("cancel_on_red") is True
        done = []
        for i in ids:
            if not on_red:
                red = self._run_has_failed_job(i)
                if red is None:
                    skip(i, "unknown")
                    continue
                if red:
                    skip(i, "red_run")
                    continue
            self._cancel_run(i)
            done.append(i)
        if done:
            self.mut(lambda led: L.add_event(led, "ci.cancel_superseded", "%s %s" % (train["id"], done), "delivery_watch"))
        return done

    def adopt_pr(self, train: dict) -> bool:
        """DS95: a train pushed by hand whose pull request was opened (or made ready) before the
        train was known has no PR number, so its CI is never read. Adopt the one open pull
        request whose head is the train's branch; none or several: leave it."""
        if L.hold_active(train, self.now()):
            return False
        found = self._neutral("prs_for_head", train["branch"], "open")
        if not isinstance(found, list) or len(found) != 1 or not found[0].get("number"):
            return False
        pr = int(found[0]["number"])
        item = {"number": found[0]["number"], "headRefOid": found[0].get("head_sha"), "isDraft": found[0].get("draft")}
        # DS97: results match by head from now on. CO688: a draft PR is adopted but does not start CI.
        self.mut(lambda led: L.adopt_open_pr(led, train["id"], item, "delivery_watch"))
        train["pr"] = pr
        return True

    def repoint_if_moved(self, train: dict) -> None:
        """CO688: a train that has a PR but has not reached `pushed` (the push happened where the hook could not see
        it, for example in a backgrounded command) is compared with the PR head; when they differ the train points
        at the PR head with empty runs, as `_rec_push` does for a re-push. pushed/ci/green/red trains are re-pointed
        by the rest of pass_trains."""
        data = self._neutral("pr_get", train["pr"])
        if not isinstance(data, dict) or not data.get("head_sha") or data.get("state") == "merged":
            return
        head = data["head_sha"]
        if head == (self._train_ci(train).get("head_sha")):
            return

        def fn(led):
            t = L.find_train(led, train["id"])
            if t is None or t.get("merged_at"):
                return
            if not isinstance(t.get("ci"), dict):
                t["ci"] = {}
            t["ci"].update({"head_sha": head, "run_ids": [], "state": "queued", "started_at": None})
            t["green_at"] = None
            if not data.get("draft") and t.get("state") in ("planned", "joining", "joined"):
                t["pushed_at"] = t.get("pushed_at") or L.iso(self.now())
                L.set_train_state(t, "ci", L.iso(self.now()))
            L.add_event(led, "train.repushed", t["id"], "delivery_watch")
        self.mut(fn)

    def pass_trains(self) -> None:
        led = L.load(self.root)
        for train in led["trains"]:
            # CO688: PR 847 sat in `planned` for ever because only pushed/ci trains were adopted
            adopted = False
            if train.get("state") in ("planned", "joining", "joined", "pushed", "ci", "red") and not train.get("pr"):
                adopted = self.adopt_pr(train)
                if adopted:
                    fresh = L.find_train(L.load(self.root), train["id"])
                    if fresh is not None:
                        train.clear()
                        train.update(fresh)
            if train.get("pr") and not adopted and train.get("state") in ("planned", "joining", "joined"):
                self.repoint_if_moved(train)
            if train.get("state") not in ("pushed", "ci", "green", "red") or not train.get("pr"):
                continue
            self._train_ci(train)
            if train.get("state") == "red":
                self._recheck_red(train)
                continue
            head, pr_state = self.current_head(train)
            if not head:
                continue
            if pr_state == "MERGED":
                self._set_train(train, "merged", ci=None)
                continue
            if self.rp["cancel_replaced_runs"]:
                self.cancel_superseded(train, head)
            runs, state = self.head_ci(train, head)
            if runs is None:
                continue
            ci = {"head_sha": head, "run_ids": [r["id"] for r in runs], "state": state, **ci_wall(runs, state)}
            if state == "success" and train.get("state") != "green":
                self._set_train(train, "green", ci=ci)
            elif state == "failure" and train.get("state") != "red":
                if self.retry_infra(train, head, runs):      # DS260: one re-run for an infrastructure failure
                    self._set_train(train, None, ci={**ci, "state": "running", "retried": head})
                    continue
                self._set_train(train, "red", ci=ci)
            elif state in ("running", "queued") and train.get("state") == "green":
                self._revoke_green(train, ci)     # a required run is not done: not green (DL-03)
            else:
                self._set_train(train, None, ci=ci)
            if state == "success" and self.may_merge(train, head):
                self.maybe_merge(train, head)

    def _train_ci(self, train: dict) -> dict:
        """The train's ci block as a dict. A ledger row whose ci is not a dict (a string was seen in the wild)
        is treated as unknown, logged once per train, and read as empty; it never raises."""
        ci = train.get("ci")
        if isinstance(ci, dict):
            return ci
        if ci is not None and train.get("id") not in self._bad_ci_logged:
            self._bad_ci_logged.add(train.get("id"))
            self.out("train %s: ci is %s, not a dict; treated as unknown" % (train.get("id"), type(ci).__name__))
        return {}

    def _recheck_red(self, train: dict) -> None:
        """A red train leaves red when the runs of its head commit conclude green for every required workflow
        (the owner re-ran a failed run: same run id, newer attempt, or a new run), or when the branch head moved
        (a fix was pushed): the train is re-pointed to the new head and judged by that head's runs. One cheap
        check per cycle; a still-failing or missing run on the same head writes nothing. Green takes the normal
        path (merge on green, never --auto)."""
        stored = self._train_ci(train).get("head_sha")
        head, pr_state = self.current_head(train)
        if pr_state == "MERGED":
            self._set_train(train, "merged", ci=None)
            return
        if not head:
            return
        moved = head != stored
        runs, state = self.head_ci(train, head)
        if runs is None:
            return
        if not moved and state != "success":
            return
        ci = {"head_sha": head, "run_ids": [r["id"] for r in runs], "state": state, **ci_wall(runs, state)}
        if state == "success":
            self._set_train(train, "green", ci=ci)
            if self.may_merge(train, head):
                self.maybe_merge(train, head)
        elif state == "failure":
            self._set_train(train, None, ci=ci)         # red on the new head: stays red, now pointing at it
        else:
            self._set_train(train, "ci", ci=ci)         # the new head's runs are queued or running

    def _revoke_green(self, train: dict, ci: dict) -> None:
        def fn(led):
            t = L.find_train(led, train["id"])
            if t is None or t.get("merged_at"):
                return
            if not isinstance(t.get("ci"), dict):
                t["ci"] = {}
            t["ci"].update(ci)
            t["state"], t["green_at"] = "ci", None
            L.add_event(led, "train.green_revoked", t["id"], "delivery_watch")
        self.mut(fn)
        train["state"] = "ci"

    def _set_train(self, train: dict, state, ci=None) -> None:
        def fn(led):
            t = L.find_train(led, train["id"])
            if t is None:
                return
            if ci is not None:
                if not isinstance(t.get("ci"), dict):
                    t["ci"] = {}
                prev = t["ci"].get("head_sha")
                t["ci"].update(ci)
                if prev != ci.get("head_sha") or not t["ci"].get("started_at"):
                    t["ci"]["started_at"] = L.iso(self.now())
            if state and t.get("state") != state:
                L.set_train_state(t, state, L.iso(self.now()))
                L.add_event(led, "train.%s" % state, t["id"], "delivery_watch")
        self.mut(fn)
        if state:
            train["state"] = state

    def may_merge(self, train: dict, head: str) -> bool:
        """Merge at green? `watcher.merge_mode`, unless .delivery/risk.json is on (DL618, off by default): then the
        risk of this change picks the mode. An explicit `merge_on_green: false` stops every merge."""
        risk = C.load_risk(self.root)
        if not risk:
            return bool(self.flags["merge_on_green"])
        w = self.cfg.get("watcher") if isinstance(self.cfg.get("watcher"), dict) else {}
        if w.get("merge_on_green") is False:
            return False
        files, lines = self.changed_size(head)
        mode = C.risk_merge_mode(self.cfg, risk, files, lines)
        if mode != C.merge_mode(self.cfg):
            self.out("train %s: risk %s, merge mode %s" % (train.get("id"), C.risk_level(risk, files, lines), mode))
        return mode == "auto"

    def changed_size(self, head: str):
        """([paths], changed lines) of `head` against the default branch, from `git diff --numstat`."""
        self._fetch_once()
        rc, out, _ = self.read(["git", "diff", "--numstat", "origin/%s...%s" % (self._default_branch(), head)])
        files, lines = [], 0
        for ln in (out if rc == 0 else "").splitlines():
            parts = ln.split("\t", 2)
            if len(parts) == 3:
                files.append(parts[2].split(" => ")[-1].strip("{}"))
                lines += sum(int(x) for x in parts[:2] if x.isdigit())
        return files, lines

    def maybe_merge(self, train: dict, head: str) -> bool:
        """D5: merge at green on the current head, unless held. Never --auto."""
        fresh = L.find_train(L.load(self.root), train["id"]) or train
        if L.hold_active(fresh, self.now()):
            return False
        if self.cfg.get("measure_globs") and fresh.get("measure", {}).get("state") == "regressions":
            return False
        now_head, _ = self.current_head(train)
        if now_head != head:    # D5: only the commit whose CI was green is merged
            self.mut(lambda led: L.add_event(led, "merge.head_moved", "%s %s -> %s" % (
                train["id"], head[:7], (now_head or "?")[:7]), "delivery_watch"))
            return False
        if not self.merge_result_ok(train, head):
            return False
        res = self._neutral("pr_merge_try", train["pr"], head) or {"merged": False, "text": ""}
        if not res["merged"]:
            self.mut(lambda led: L.add_event(led, "merge.failed", "%s %s" % (train["id"], res["text"].strip()[:120]),
                                             "delivery_watch"))
            return False
        self._set_train(train, "merged")
        self.release_fold(train)         # DL-133: a fold failure is recorded and never blocks what follows
        if self.after_merge(train):      # DP6: cleanup and smoke first; a failure stops the next push
            self.push_next(exclude=train["id"])
        return True

    # -- DS260: retry an infrastructure failure once --
    def job_infra_class(self, run: dict, job: dict, patterns: list, log: list):
        """The infrastructure class of one failed job, or None (a test or build failure). Classes: startup_failure,
        runner_lost (no step ran), before_project_step (the first failed step is runner or checkout set-up), or
        log:<text> (a failed step's log holds a configured text). `log` caches the run's failed-step log."""
        if job.get("conclusion") == "startup_failure":
            return "startup_failure"
        steps = [s for s in job.get("steps") or [] if isinstance(s, dict)]
        if not steps:
            return "runner_lost"
        failed = [s for s in steps if s.get("conclusion") not in (None, "", "success", "skipped", "neutral")]
        first = str(failed[0].get("name") or "").lower() if failed else ""
        if first.startswith(INFRA_SETUP_STEPS):
            return "before_project_step"
        if not log:
            log.append(self._neutral("run_log_failed", run.get("id")) or "")
        text = log[0]
        if re.search(r"runner has received a shutdown signal|lost communication with the server", text, re.I):
            return "runner_lost"
        for pat in patterns:
            if pat not in text:
                continue
            need = INFRA_PATTERN_CONTEXT.get(pat)
            if need is None or re.search(need, text, re.I):
                return "log:" + pat
        return None

    def infra_class(self, runs: list):
        """The class when EVERY failed job of EVERY failed run is infrastructure, else None. A test failure anywhere
        means no retry (DL-99 G3)."""
        failed_runs = [r for r in runs if r.get("status") == "completed" and r.get("conclusion") not in OK_CONCLUSIONS]
        if not failed_runs or any(not isinstance(r.get("id"), int) for r in failed_runs):
            return None
        patterns = C.infra_retry_patterns(self.cfg)
        found = []
        for run in failed_runs:
            if run.get("conclusion") == "startup_failure":
                found.append("startup_failure")
                continue
            jobs = self._neutral("run_jobs_timed", run["id"])
            bad = [j for j in jobs or [] if isinstance(j, dict) and j.get("status", "completed") == "completed"
                   and j.get("conclusion") not in ("success", "skipped", "neutral")]
            if not bad:
                return None
            log: list = []
            for job in bad:
                cls = self.job_infra_class(run, job, patterns, log)
                if cls is None:
                    return None
                found.append(cls)
        return found[0] if found else None

    def retry_infra(self, train: dict, head: str, runs: list) -> bool:
        """DS260: when `watcher.infra_retry` is on and the failed runs of `head` failed only for infrastructure, run
        `gh run rerun --failed` once per head and record a `ci.retry` event naming the class. True when it re-ran."""
        if not C.infra_retry(self.cfg):
            return False
        if self._train_ci(train).get("retried") == head:
            return False
        fresh = L.find_train(L.load(self.root), train["id"]) or train
        if self._train_ci(fresh).get("retried") == head:
            return False
        cls = self.infra_class(runs)
        if cls is None:
            return False
        ids = [r["id"] for r in runs if r.get("status") == "completed" and r.get("conclusion") not in OK_CONCLUSIONS]
        for rid in ids:
            rc, out, err = self._rerun_run(rid, failed_only=True)
            if rc != 0:
                self.mut(lambda led: L.add_event(led, "ci.retry_failed", "%s %s %s" % (train["id"], rid, (err or out).strip()[:100]),
                                                 "delivery_watch"))
                return False
        self.mut(lambda led: L.add_event(led, "ci.retry", "%s %s class=%s runs=%s" % (train["id"], head[:7], cls, ids),
                                         "delivery_watch"))
        self.out("train %s: CI failed for an infrastructure reason (%s); re-ran the failed jobs once" % (train["id"], cls))
        return True

    # -- DS259: test what will merge --
    def commits_behind(self, base: str, head: str):
        """How many commits `base` has that `head` lacks (GitHub compare API); None when it cannot be read."""
        return self._neutral("compare_behind", self.repo or "{owner}/{repo}", base, head)

    def merge_tree(self, base: str, head: str):
        """The tree of the merge result of `head` into origin/`base` (`git merge-tree --write-tree`); None on a
        conflict, an old git, or any error."""
        self._fetch_once()
        rc, out, _ = self.read(["git", "merge-tree", "--write-tree", "origin/%s" % base, head])
        first = out.split()[0] if rc == 0 and out.strip() else ""
        return first if re.fullmatch(r"[0-9a-f]{40,64}", first) else None

    def merge_result_ok(self, train: dict, head: str) -> bool:
        """DS259: True when the watcher may merge. A head that is not behind its base was tested as it merges. A head
        that is behind has an untested merge result unless its own tree equals the merge tree. `watcher.merge_result`
        `warn` (default) prints one line and lets the merge go; `update` runs `gh pr update-branch` and waits for the
        new head's CI. Anything unreadable merges as before."""
        base = self.cfg.get("base", "main")
        behind = self.commits_behind(base, head)
        if not behind:
            return True
        tree = self.merge_tree(base, head)
        if tree:
            rc, own, _ = self.read(["git", "rev-parse", "%s^{tree}" % head])
            if rc == 0 and own.strip() == tree:
                return True
        tid = train["id"]
        key = (tid, head, "result")
        seen = self.__dict__.setdefault("_merge_result_seen", set())
        if C.merge_result(self.cfg) == "update":
            if key in seen:
                return False
            seen.add(key)
            res = self._neutral("pr_sync_branch", train["pr"], head) or {"ok": False, "text": ""}
            rc = 0 if res["ok"] else 1
            kind = "merge.branch_updated" if rc == 0 else "merge.update_failed"
            detail = "%s behind %s by %d%s" % (tid, base, behind, "" if rc == 0 else ": " + res["text"].strip()[:100])
            self.mut(lambda led: L.add_event(led, kind, detail, "delivery_watch"))
            self.out("train %s: PR head is %d commit(s) behind %s; %s" % (
                tid, behind, base, "updated the branch, waiting for CI on the merge result" if rc == 0
                else "could not update the branch, not merging"))
            return False
        if key not in seen:
            seen.add(key)
            self.mut(lambda led: L.add_event(led, "merge.untested_result", "%s behind %s by %d" % (tid, base, behind),
                                             "delivery_watch"))
            self.out("train %s: PR head is %d commit(s) behind %s, so CI did not test the merge result; merging "
                     "anyway (set watcher.merge_result to \"update\" to test it first)" % (tid, behind, base))
        return True

    def after_merge(self, train: dict) -> bool:
        """DP6 (D1): after a PR merge run the project's cleanup_command, then smoke_command ({pr} is the PR number).
        An unset command is skipped. True when both passed or were skipped. A failure is recorded as a
        post_merge.failed event and the watcher starts nothing new for that train: the agent stops."""
        for key in ("cleanup_command", "smoke_command"):
            cmd = (self.cfg.get(key) or "").strip()
            if not cmd:
                continue
            try:
                argv = shlex.split(cmd.replace("{pr}", str(train["pr"])), posix=os.name != "nt")
            except ValueError as exc:
                rc, out, err = 2, "", "bad %s: %s" % (key, exc)
            else:
                rc, out, err = self.act(argv)
            if rc != 0:
                self.mut(lambda led: L.add_event(led, "post_merge.failed", "%s %s rc=%s %s" % (
                    train["id"], key, rc, (err or out).strip()[:120]), "delivery_watch"))
                return False
            self.mut(lambda led: L.add_event(led, "post_merge.ok", "%s %s" % (train["id"], key), "delivery_watch"))
        return True

    # -- DL-133 (D362): the release fold on the default branch after a merge --
    FOLD_MESSAGE = "Release %s: fold change notes"
    FOLD_TIMEOUT = 600

    def _git_here(self, cwd, args, timeout=120):
        return self.sh.run(["git", *args], cwd=str(cwd), timeout=timeout)

    FOLD_RETRY_MINUTES = (2, 10, 30)     # DL531: then hourly, until FOLD_RETRY_CAP_H after the first attempt
    FOLD_RETRY_HOURLY = 60
    FOLD_RETRY_CAP_H = 24
    FOLD_FSCK_HINT = "local object store damaged: run git fsck"
    _CORRUPT = ("inflate:", "is corrupt", "bad object", "loose object", "packfile", "unable to read",
                "object file", "data stream error")

    def _fold_record(self, train: dict, state: str, detail: str = "") -> str:
        """The release row's `fold` field: pushed, none (nothing to fold) or pending (it failed; the watcher retries it
        later, DL531, and the Stop hook says so once per session). `first_at` and `retries` survive across attempts."""
        low = detail.lower()
        if state == "pending" and any(m in low for m in self._CORRUPT):
            detail = detail[:200 - len(self.FOLD_FSCK_HINT) - 3] + " | " + self.FOLD_FSCK_HINT
        retrying = getattr(self, "_fold_retrying", False)

        def fn(led):
            for t in led.get("trains", []):
                if t.get("id") == train["id"]:
                    old = t.get("fold") if isinstance(t.get("fold"), dict) else {}
                    now = L.iso(self.now())
                    new = {"state": state, "at": now, "detail": detail[:200],
                           "first_at": old.get("first_at") or old.get("at") or now,
                           "retries": int(old.get("retries") or 0) + (1 if retrying else 0)}
                    t["fold"] = new
            kind = "fold.retry" if retrying and state == "pending" else "fold.%s" % state
            L.add_event(led, kind, ("%s %s" % (train["id"], detail)).strip()[:300], "delivery_watch")
        self.mut(fn)
        train["fold"] = {"state": state, "detail": detail[:200]}
        return state

    def retry_folds(self) -> None:
        """DL531: a merged train whose fold is pending is folded again on a later pass: after 2, 10 and 30 minutes, then
        hourly, until 24 hours after the first attempt. Each failure is a `fold.retry` event with its error; a success
        is `fold.pushed` (or `fold.none`). The fold runs on the new head. After the cap the state stays pending and
        `fold.exhausted` is set: the Stop hook keeps saying it. Pushed and none are never retried."""
        if self.dry or not C.release_fold(self.cfg)["on"]:
            return
        now = self.now()
        for t in list(L.load(self.root).get("trains", [])):
            f = t.get("fold") if isinstance(t.get("fold"), dict) else {}
            if f.get("state") != "pending" or f.get("exhausted"):
                continue
            last, first = L.parse_iso(f.get("at")), L.parse_iso(f.get("first_at") or f.get("at"))
            if last is None or first is None:
                continue
            if (now - first).total_seconds() > self.FOLD_RETRY_CAP_H * 3600:
                def mark(led, tid=t["id"]):
                    for x in led.get("trains", []):
                        if x.get("id") == tid and isinstance(x.get("fold"), dict):
                            x["fold"]["exhausted"] = True
                    L.add_event(led, "fold.exhausted", "%s no retry after %d h" % (tid, self.FOLD_RETRY_CAP_H),
                                "delivery_watch")
                self.mut(mark)
                continue
            n = int(f.get("retries") or 0)
            wait = self.FOLD_RETRY_MINUTES[n] if n < len(self.FOLD_RETRY_MINUTES) else self.FOLD_RETRY_HOURLY
            if (now - last).total_seconds() < wait * 60:
                continue
            self._fold_retrying = True
            try:
                self.release_fold(t)
            finally:
                self._fold_retrying = False

    def _fold_commands(self, fold: dict, checkout: Path, train: dict, name: str):
        """The fold commands as argv lists, or a string that says why they cannot be read."""
        cmds = fold["commands"]
        if cmds is None:
            if not (checkout / "scripts" / "delivery" / "change_notes.py").is_file():
                return []
            cmds = ["python3 scripts/delivery/change_notes.py fold"
                    + (" --config %s" % shlex.quote(fold["config"]) if fold["config"] else "")]
        out = []
        for cmd in cmds:
            try:
                out.append(shlex.split(cmd.replace("{release}", name).replace("{pr}", str(train.get("pr"))),
                                       posix=os.name != "nt"))
            except ValueError as exc:
                return "bad fold command %r: %s" % (cmd, exc)
        return out

    def release_fold(self, train: dict):
        """DL-133 (D362): with `watcher.release_fold` on, fold the change notes on the default branch after a merge.

        A temporary clone of this repository (never a session's working tree) checks out the default branch at the
        merge commit, under the default branch's own name, so the version-edit guard of the commit hook sees the
        fold commit on the default branch. The fold commands run there. No change: nothing is committed. Else one
        commit, `Release RELEASE-n: fold change notes`, is pushed to the default branch, never forced. A refused
        push fetches, folds again once on the new head and pushes again. A failed command, commit or second push
        pushes nothing and records `fold.state` pending. Returns the recorded state, or None when the key is off."""
        fold = C.release_fold(self.cfg)
        if not fold["on"]:
            return None
        if self.dry:
            self.out("dry-run: release fold after %s" % train["id"])
            return None
        base = self._default_branch()
        name = H.release_name(train)
        if name == "the train":
            name = str(train.get("id"))
        rc, url, _ = self.read(["git", "remote", "get-url", "origin"])
        if rc != 0 or not url.strip():
            return self._fold_record(train, "pending", "no origin remote")
        merge_sha = (self._neutral("pr_merge_info", train.get("pr")) or {}).get("merge_sha")
        ident = []
        for key in ("user.name", "user.email"):
            rc, val, _ = self.read(["git", "config", "--get", key])
            if rc == 0 and val.strip():
                ident += ["-c", "%s=%s" % (key, val.strip())]
        rc, hooks, _ = self.read(["git", "config", "--get", "core.hooksPath"])
        work = self.cfg.get("work_root")
        tmp = Path(tempfile.mkdtemp(prefix="delivery-fold-", dir=work if work and os.path.isdir(work) else None))
        try:
            steps = [["clone", "--quiet", "--shared", "--no-checkout", str(self.root), str(tmp)],
                     ["remote", "set-url", "origin", url.strip()]]
            if rc == 0 and hooks.strip():
                steps.append(["config", "core.hooksPath", hooks.strip()])
            for args in steps:
                code, out, err = self._git_here(tmp if args[0] != "clone" else self.root, args)
                if code != 0:
                    return self._fold_record(train, "pending", "git %s: %s" % (args[0], (err or out).strip()))
            for attempt in (1, 2):
                code, out, err = self._git_here(tmp, ["fetch", "--quiet", "origin", base])
                if code != 0:
                    return self._fold_record(train, "pending", "fetch: %s" % (err or out).strip())
                at = merge_sha if attempt == 1 and merge_sha and not getattr(self, "_fold_retrying", False) else "FETCH_HEAD"
                code, out, err = self._git_here(tmp, ["checkout", "--quiet", "--force", "-B", base, at])
                if code != 0:
                    return self._fold_record(train, "pending", "checkout %s: %s" % (at[:12], (err or out).strip()))
                cmds = self._fold_commands(fold, tmp, train, name)
                if isinstance(cmds, str):
                    return self._fold_record(train, "pending", cmds)
                if not cmds:
                    return self._fold_record(train, "none", "no fold command")
                for argv in cmds:
                    self.actions.append(argv)
                    code, out, err = self.sh.run(argv, cwd=str(tmp), timeout=self.FOLD_TIMEOUT)
                    if code != 0:
                        return self._fold_record(train, "pending", "%s rc=%s %s" % (
                            " ".join(argv)[:80], code, (err or out).strip()[:100]))
                code, out, _ = self._git_here(tmp, ["status", "--porcelain"])
                if code == 0 and not out.strip():
                    return self._fold_record(train, "none", "nothing to fold")
                for args in (["add", "--all"], [*ident, "commit", "--quiet", "-m", self.FOLD_MESSAGE % name]):
                    self.actions.append(["git", *args])
                    code, out, err = self._git_here(tmp, args)
                    if code != 0:
                        return self._fold_record(train, "pending", "git %s: %s" % (
                            "commit" if "commit" in args else args[0], (err or out).strip()))
                push = ["push", "--quiet", "origin", "HEAD:refs/heads/%s" % base]     # never --force
                self.actions.append(["git", *push])
                code, out, err = self._git_here(tmp, push)
                if code == 0:
                    return self._fold_record(train, "pushed", name)
                if attempt == 2:
                    return self._fold_record(train, "pending", "push refused twice: %s" % (err or out).strip())
                self.mut(lambda led: L.add_event(led, "fold.retry", "%s push refused, folding again on the new head"
                                                 % train["id"], "delivery_watch"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return None

    def pr_body(self, train) -> str:
        """The ready PR body: the train line, a `Carries: #x, #y` line from `cargo[].pr` (DL-15), then .delivery/docs-summaries.md when join.py wrote it (DOCSPEC R10.3,
        the summaries of the agent reports it stripped). A missing or unreadable file adds nothing."""
        body = "Train %s: %s" % (train["id"], ", ".join(c.get("task", "") for c in train.get("cargo", [])))
        prs = [str(c["pr"]) for c in train.get("cargo", []) if isinstance(c, dict) and c.get("pr")]
        if prs:   # DL-15: the ready PR body lists the drafts it carries
            body += "\nCarries: %s" % ", ".join("#" + n for n in prs)
        try:
            extra = (self.root / DOCS_SUMMARIES).read_text(encoding="utf-8").strip()
        except OSError:
            extra = ""
        return body + ("\n\n" + extra if extra else "")

    def push_next(self, exclude=None) -> None:
        """Push the next joined train and open its ready PR (not while another train's CI runs)."""
        if not self.flags["push_trains"]:
            return
        led = L.load(self.root)
        busy = [t for t in led["trains"] if t["id"] != exclude and t.get("state") in ACTIVE_CI_STATES + ("green",)]
        if busy:
            return
        nxt = next((t for t in led["trains"] if t.get("state") == "joined" and not L.hold_active(t, self.now())), None)
        if nxt is None:
            return
        b = nxt["branch"]
        rc, _, err = self.act(["git", "push", "origin", "refs/heads/%s:refs/heads/%s" % (b, b)])
        if rc != 0:
            self.mut(lambda l2: L.add_event(l2, "push.failed", "%s %s" % (nxt["id"], err.strip()[:120]), "delivery_watch"))
            return
        self.mut(lambda l2: _stamp(l2, nxt["id"], "pushed", self.now()))
        pr = nxt.get("pr")
        if not pr:
            found = self._neutral("prs_for_head", b, "open")
            pr = found[0]["number"] if isinstance(found, list) and found else None
        if not pr and self.flags["open_prs"]:
            title = "Release %s" % (nxt.get("release_no") or b)
            body = self.pr_body(nxt)
            made = self._neutral("pr_create_in", b, self.cfg.get("base", "main"), title, body)
            pr = made["number"] if made else None
        if pr:
            def fn(l2):
                t = L.find_train(l2, nxt["id"])
                if t is not None:
                    t["pr"] = pr
                    L.set_train_state(t, "ci", L.iso(self.now()))
                    L.add_event(l2, "train.next_pushed", t["id"], "delivery_watch")
            self.mut(fn)

    # -- other CI runs --
    CLOSE_STATES = ("merged", "live", "cleaned")
    CLOSE_MAX_TRIES = 20

    def cleanup_script(self):
        """The project's cleanup.py (watcher.cleanup_script, else the delivery scripts folder), or None."""
        w = self.cfg.get("watcher") if isinstance(self.cfg.get("watcher"), dict) else {}
        for p in (w.get("cleanup_script"), "scripts/delivery/cleanup.py",
                  "claude/plugins/delivery/templates/shared/scripts/delivery/cleanup.py"):
            if p and (Path(self.root) / p).is_file():
                return Path(self.root) / p
        return None

    def pass_close(self) -> None:
        """DL467: record a merged train's cleanup (DL-14) and smoke (DL-18) from the watcher, so the Stop hook has
        nothing to block on and the session spends no turn on it. Opt in with `watcher.auto_close`. The cleanup
        script keeps any worktree with work in it; the ledger's own commands check the facts before they record."""
        w = self.cfg.get("watcher") if isinstance(self.cfg.get("watcher"), dict) else {}
        if not w.get("auto_close"):
            return
        tries = self.__dict__.setdefault("_close_tries", {})
        ledger_script = str(Path(L.__file__).resolve())
        for train in L.load(self.root).get("trains", []):
            pr = train.get("pr")
            if not isinstance(pr, int) or train.get("state") not in self.CLOSE_STATES or not train.get("merged_at"):
                continue
            tid = train.get("id")
            if not (train.get("state") == "cleaned" or train.get("cleaned_at")):
                script = self.cleanup_script()
                key = (tid, "clean")
                if script is not None and tries.get(key, 0) < 3:
                    tries[key] = tries.get(key, 0) + 1
                    self.act([sys.executable, str(script), "--pr", str(pr)])
                    rc, out, err = self.act([sys.executable, ledger_script, "cleaned", "--pr", str(pr)])
                    if rc == 0:
                        self.out("train %s: cleanup recorded by the watcher (PR %s)" % (tid, pr))
                    elif tries[key] >= 3:
                        self.mut(lambda led: L.add_event(led, "close.failed", "%s cleanup: %s" % (
                            tid, (err or out).strip()[:120]), "delivery_watch"))
            if C.smoke_required(self.cfg) and (train.get("smoke") or {}).get("state") is None:   # DL-18 opt-out
                key = (tid, "smoke")
                tries[key] = tries.get(key, 0) + 1
                rc, out, err = self.act([sys.executable, ledger_script, "smoke", "--pr", str(pr)])
                if rc == 0:
                    self.out("train %s: smoke recorded by the watcher (PR %s)" % (tid, pr))
                elif tries[key] == self.CLOSE_MAX_TRIES:
                    self.mut(lambda led: L.add_event(led, "close.failed", "%s smoke: %s" % (
                        tid, (err or out).strip()[:120]), "delivery_watch"))

    def pass_other_runs(self) -> None:
        led = L.load(self.root)
        train_branches = {t["branch"] for t in led["trains"]}
        base = self.cfg.get("base", "main")
        ci_running = any(t.get("state") in ACTIVE_CI_STATES for t in led["trains"]) and \
            self.rp["hold_dependabot_during_train"]
        seen = {h.get("id") for h in led.get("held_runs", [])}
        if ci_running:
            for status in ("in_progress", "queued"):
                data = self._neutral("runs_list", status=status, limit=50) or []
                for r in data:
                    br = r.get("head_branch")
                    if not br or br in train_branches or br == base:
                        continue
                    if r["id"] in seen:
                        continue
                    seen.add(r["id"])
                    if self._cancel_run(r["id"]) == 0:
                        row = {"id": r["id"], "branch": br, "sha": r.get("head_sha"), "at": L.iso(self.now()),
                               "state": "held"}  # DL249: a held run is not a failure
                        print("delivery_watch: HELD run %s on %s (cancelled on purpose while a train's CI runs; "
                              "it is re-run when that CI ends; not a failure)" % (row["id"], br), flush=True)
                        self.mut(lambda l2, row=row: (l2.setdefault("held_runs", []).append(row),
                                                      L.add_event(l2, "ci.hold", "%s %s" % (row["branch"], row["id"]), "delivery_watch")))
        else:
            for h in led.get("held_runs", []):
                print("delivery_watch: re-running held run %s on %s" % (h["id"], h.get("branch")), flush=True)
                self._rerun_run(h["id"])
            if led.get("held_runs"):
                n = len(led["held_runs"])
                self.mut(lambda l2: (l2.__setitem__("held_runs", []), L.add_event(l2, "ci.rerun_held", str(n), "delivery_watch")))

    # -- DL-136: task statuses from the ledger and git --
    def pass_record(self) -> None:
        """Write Built or Live on the release task, its cargo and its riders from the facts the watcher has: a merged
        train (a merge done by hand too), its smoke, its install, a release tag. One locked call of the record
        script, no model. Idempotent and forward only (the script skips a row already there). A failed write is a
        ledger event and a line, and the next pass tries again."""
        import delivery_progress as P
        rows = P.wants(self.root, led=self.view(), cfg=self.cfg)
        if not rows:
            return
        if self.dry:
            self.out("dry-run: record statuses " + ", ".join("%s->%s" % (r["task"], r["want"]) for r in rows))
            return
        rc, text = P.apply(self.root, rows)
        ids = ", ".join("%s->%s" % (r["task"], r["want"]) for r in rows)
        if rc == 0:
            self.out("delivery_watch: record statuses written: %s" % ids)
            self.mut(lambda led: L.add_event(led, "record.synced", ids[:200], "delivery_watch"))
            return
        key = (ids, text)
        logged = self.__dict__.setdefault("_record_fail_logged", set())
        if key not in logged:
            logged.add(key)
            self.out("delivery_watch: RECORD WRITE FAILED (rc=%s): %s; %s" % (rc, text, ids))
            self.mut(lambda led: L.add_event(led, "record.failed", ("%s: %s" % (ids, text))[:300], "delivery_watch"))

    # -- installs, heartbeat --
    def pass_installs(self) -> None:
        for spec in self.cfg.get("install_state_files", []) or []:
            try:
                data = json.loads(Path(spec["path"]).read_text(encoding="utf-8"))
            except (OSError, ValueError, KeyError):
                continue
            if not isinstance(data, dict):
                continue
            product = spec.get("product")

            def fn(led, product=product, data=data):
                row = next((i for i in reversed(led["installs"]) if i.get("product") == product), None)
                if row is None:
                    row = {"product": product, "version": None, "via": "state-file", "state": "queued",
                           "started": None, "ended": None, "log": None}
                    led["installs"].append(row)
                for k in ("version", "state", "started", "ended", "log"):
                    if data.get(k) is not None:
                        row[k] = data[k]
            self.mut(fn)

    def pass_ci_runs(self) -> None:
        """D48: refresh .delivery/ci-runs.json for the Full Progress CI runs section, at most once a minute.
        A failure leaves the old file and never fails the tick."""
        if self.dry or not self.ci_runs:
            return
        path = self.root / CR.OUT_REL
        try:
            if time.time() - path.stat().st_mtime < CI_RUNS_MIN_INTERVAL_S:
                return
        except OSError:
            pass
        col = CR.Collector(self.root, repo=self.repo, sh=self.sh, now=self.now)
        doc = col.collect()
        if doc is not None:
            col.write(doc)

    def heartbeat(self, started: str) -> None:
        """DL575: beat in .delivery/state/watch-<pid>.json. The ledger row is written at the first beat, then only
        when it is older than ledger_beat_min, for hooks of an older plugin version."""
        if self.dry:
            return
        now = self.now()
        row = {"pid": os.getpid(), "kind": "delivery_watch", "started": started, "heartbeat_at": L.iso(now),
               "version": WATCHER_VERSION}
        try:
            L.write_beat(self.root, row)
            beating = True
        except OSError as exc:
            self.out("delivery_watch: heartbeat file not written (%s); using the ledger" % exc)
            beating = False

        def fn(led):
            mine = [w for w in led["watchers"] if w.get("pid") == row["pid"]]
            if beating and len(mine) == 1 and mine[0].get("started") == started and not mine[0].get("ended"):
                last = L.parse_iso(mine[0].get("heartbeat_at"))
                if last and 0 <= (now - last).total_seconds() < self.ledger_beat_min() * 60:
                    return
            led["watchers"] = [w for w in led["watchers"] if w.get("pid") != row["pid"]] + [row]
            L.prune_watchers(led, now, H.pid_alive)      # DL118
            L.drop_old_beats(self.root, now)
        self.mut(fn)

    def ledger_beat_min(self) -> float:
        """Half of watcher_min (default 20), at most LEDGER_BEAT_MIN: an older hook never sees the row as dead."""
        try:
            return min(LEDGER_BEAT_MIN, float(self.cfg.get("watcher_min") or 20) / 2)
        except (TypeError, ValueError):
            return LEDGER_BEAT_MIN

    def run_once(self, started: str | None = None) -> list[list[str]]:
        self.actions = []

        def run(*steps):
            for step in steps:
                try:
                    step()
                except Exception as exc:  # noqa: BLE001 - one failing pass never stops the others
                    self.out("delivery_watch: %s failed: %s" % (step.__name__, exc))
        try:
            with self.batched():
                run(self.pass_agents, self.pass_checks)
        except Exception as exc:  # noqa: BLE001
            self.out("delivery_watch: agent changes not written: %s" % exc)
        run(self.pass_trains, self.pass_close, self.pass_other_runs, self.pass_installs, self.pass_record,
            self.pass_ci_runs, self.retry_folds)
        self.heartbeat(started or PROCESS_STARTED)
        return self.actions


# DL98: the plugin version this process started with, read once (the file on disk changes on an upgrade)
WATCHER_VERSION = L.plugin_version()
PROCESS_STARTED = L.iso()       # DL575: one `started` for a process that runs single passes (delivery_wake)


def _stamp(led, train_id, state, now):
    t = L.find_train(led, train_id)
    if t is not None:
        L.set_train_state(t, state, L.iso(now))
        L.add_event(led, "train.%s" % state, train_id, "delivery_watch")


def live_peer(led, interval: float, now=None, pid=None, alive=None):
    """DL109: another delivery_watch for this root that is still running: its pid is alive, its heartbeat is newer than
    three intervals, and its plugin version is not older than ours. A second watcher then exits."""
    alive = alive or H.pid_alive
    pid = pid or os.getpid()
    now = now or L.utcnow()
    mine = L.version_key(WATCHER_VERSION)
    for w in led.get("watchers") or []:
        other = w.get("pid")
        if w.get("kind") != "delivery_watch" or not isinstance(other, int) or other == pid:
            continue
        beat = L.parse_iso(w.get("heartbeat_at"))
        if beat is None or (now - beat).total_seconds() > 3 * interval:
            continue
        if mine and L.version_key(w.get("version")) < mine:
            continue
        if alive(other):
            return w
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", help="repository root (default: nearest with .delivery/)")
    ap.add_argument("--interval", type=float, help="seconds between passes (default: config watch_interval or 60)")
    ap.add_argument("--once", action="store_true", help="a single pass, then exit")
    ap.add_argument("--dry-run", action="store_true", help="print the actions; perform none, write nothing")
    ap.add_argument("--repo", help="OWNER/NAME for gh (default: the current repository)")
    args = ap.parse_args(argv)
    root = Path(args.root) if args.root else L.find_root()
    if root is None or not (root / L.DIR_NAME).is_dir():
        print("delivery_watch: no .delivery/ folder found", file=sys.stderr)
        return 2
    w = Watcher(root, dry_run=args.dry_run, repo=args.repo)
    interval = args.interval or float(w.cfg.get("watch_interval") or w.cfg.get("watcher_interval_s") or DEFAULT_INTERVAL)
    started = L.iso()
    if not args.once and not args.dry_run:
        peer = live_peer(L.load(root), interval)
        if peer:
            print("delivery_watch: pid %s already watches %s; this one exits" % (peer.get("pid"), root), file=sys.stderr)
            return 0
    while True:
        w.run_once(started)
        if args.once:
            return 0
        time.sleep(max(1.0, interval))


if __name__ == "__main__":
    sys.exit(main())
