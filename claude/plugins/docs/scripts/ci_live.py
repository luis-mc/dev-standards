#!/usr/bin/env python3
"""ci_live: live CI runs for open releases and tasks in Full Progress (DS295, R5.39 to R5.41).

`refresh(tasks, adapter, now_iso)` asks the host (through forge.py) for the workflow runs of a pull request's head commit, of its merge commit
and of a release tag, and stores them on the task as `ci_runs`. The render reads only what is stored. A missing gh,
no network or any error keeps the runs stored last. Tests pass an `adapter` with the neutral functions of forge.py; `CLAUDE_ARTIFACTS_NO_GH=1` skips the fetch.
Standard library only.
"""
import os
import re
from datetime import datetime, timezone

import forge  # the neutral host operations (DL509); a test passes its own adapter

CLOSED = ('Live', 'Dropped')
STATES = ('queued', 'running', 'passed', 'failed', 'cancelled')
FAILED = ('failure', 'timed_out', 'startup_failure', 'action_required')
STALE_AFTER_S = 600      # R5.71: a CI snapshot older than this, against the render time, is marked stale
REFRESH_AFTER_S = 120    # R5.75: progress-branch asks the host again when a snapshot with an unfinished run is older
UNFINISHED = ('queued', 'running')


def skipped() -> bool:
    return os.environ.get('CLAUDE_ARTIFACTS_NO_GH') == '1'


def state_of(status, conclusion) -> str:
    """queued / running / passed / failed / cancelled from the host's status and conclusion."""
    if status == 'completed':
        if conclusion == 'cancelled':
            return 'cancelled'
        return 'failed' if conclusion in FAILED else 'passed'
    return 'running' if status == 'in_progress' else 'queued'


def parse_runs(data, kind) -> list:
    """The stored form of the neutral run rows (forge.ci_runs_for); a malformed item is dropped."""
    out = []
    for r in data if isinstance(data, list) else []:
        if not isinstance(r, dict) or not r.get('name') or not r.get('url'):
            continue
        out.append({'name': str(r['name']), 'state': state_of(r.get('status'), r.get('conclusion')), 'url': str(r['url']),
                    'created': str(r.get('created_at') or ''), 'updated': str(r.get('updated_at') or ''),
                    'branch': str(r.get('head_branch') or ''), 'event': str(r.get('event') or ''), 'kind': kind})
    return out


def _ask(call, *args):
    """What the adapter gives, or None on any failure."""
    try:
        return call(*args)
    except Exception:
        return None


def runs_for(adapter, sha, kind) -> list:
    data = _ask(adapter.ci_runs_for, sha)
    return None if data is None else parse_runs(data, kind)


def pr_commits(adapter, number):
    """(head sha, merge commit sha or '') of a pull request, or None when the host cannot say."""
    got = _ask(adapter.pr_commits, number)
    if not isinstance(got, dict) or not got.get('head_sha'):
        return None
    return got['head_sha'], got.get('merge_sha') or ''


def wants_runs(task) -> bool:
    return isinstance(task, dict) and task.get('status') not in CLOSED and bool(task.get('id'))


def tag_of(task) -> str:
    return str(task.get('tag') or task.get('version_tag') or '')


def refresh(tasks, adapter=None, now_iso='') -> int:
    """Store `ci_runs` on every open task that has a pull request, a release tag or a pushed `<id>-*` branch.
    Returns how many tasks were updated. A task whose fetch failed keeps what it had."""
    if skipped():
        return 0
    adapter = adapter or forge
    open_tasks = [t for t in tasks if wants_runs(t)]
    if not open_tasks:
        return 0
    recent = {}                        # one call for the branch and tag runs of every task

    def all_runs():
        if 'v' not in recent:
            data = _ask(adapter.ci_runs_latest, 100)
            recent['v'] = parse_runs(data, 'branch') if data is not None else None
        return recent['v']

    by_pr, n = {}, 0
    for t in open_tasks:
        runs, ok = [], False
        pr = t.get('pr') if isinstance(t.get('pr'), int) else None
        if pr:
            if pr not in by_pr:
                got = pr_commits(adapter, pr)
                by_pr[pr] = None if got is None else (runs_for(adapter, got[0], 'pr'),
                                                      runs_for(adapter, got[1], 'merge') if got[1] else [])
            if by_pr[pr] and by_pr[pr][0] is not None:
                runs += by_pr[pr][0] + (by_pr[pr][1] or [])
                ok = True
        branch_runs = all_runs()
        if branch_runs is not None:
            tag = tag_of(t)
            for r in branch_runs:
                if tag and r['branch'] == tag:
                    runs.append(dict(r, kind='tag'))
                    ok = True
                elif not pr and r['branch'].startswith(str(t['id']) + '-'):
                    runs.append(dict(r, kind='branch'))
                    ok = True
        if not ok:
            continue                   # keep the last stored runs and their fetched time
        seen, uniq = set(), []
        for r in runs:
            if r['url'] not in seen:
                seen.add(r['url'])
                uniq.append(r)
        uniq.sort(key=lambda r: r['created'])
        entry = {'fetched_at': now_iso, 'runs': uniq}
        if t.get('ci_runs') != entry:
            t['ci_runs'] = entry
            n += 1
    return n


def _dt(text):
    try:
        return datetime.fromisoformat(str(text).replace('Z', '+00:00')).astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def clock(text) -> str:
    d = _dt(text)
    return d.strftime('%H:%M') if d else '--:--'


def span(seconds) -> str:
    s = max(0, int(seconds))
    return '%dm %02ds' % (s // 60, s % 60) if s >= 60 else '%ds' % s


def age_s(fetched_at, now):
    """Seconds from the fetch to `now`, or None when either is unknown."""
    if isinstance(now, datetime):
        b = now.astimezone(timezone.utc) if now.tzinfo else now.replace(tzinfo=timezone.utc)
    else:
        b = _dt(now) if now else None
    a = _dt(fetched_at)
    return None if a is None or b is None else max(0, int((b - a).total_seconds()))


def is_stale(fetched_at, now) -> bool:
    """R5.71: the snapshot is older than STALE_AFTER_S at `now`; False when `now` is unknown."""
    age = age_s(fetched_at, now)
    return age is not None and age > STALE_AFTER_S


def age_text(seconds) -> str:
    s = max(0, int(seconds))
    return '%d h old' % (s // 3600) if s >= 3600 else '%d min old' % (s // 60)


def snapshot_note(fetched_at, now=None, label='') -> str:
    """R5.71, R5.74: the one line both pages show under a run list: `[RELEASE-n ]CI as of 11:31 UTC`, or
    `[RELEASE-n ]CI stale: as of 11:31 UTC, 3 h old` when the snapshot is stale at `now`."""
    head = (label + ' ' if label else '') + 'CI'
    if is_stale(fetched_at, now):
        return '%s stale: as of %s UTC, %s' % (head, clock(fetched_at), age_text(age_s(fetched_at, now)))
    return '%s as of %s UTC' % (head, clock(fetched_at))


def run_time(run, fetched_at, now=None) -> str:
    """R5.72: the time cell of one run. A finished run: its duration. A running run: elapsed up to the fetch, never
    the render time; when the snapshot is stale, `running at HH:MM UTC` (the fetch time). Queued: `queued` likewise."""
    state = run.get('state')
    start = _dt(run.get('created'))
    if state in UNFINISHED:
        if is_stale(fetched_at, now):
            return '%s at %s UTC' % (state, clock(fetched_at))
        end = _dt(fetched_at)
        if state == 'running' and start is not None and end is not None:
            return 'elapsed ' + span((end - start).total_seconds())
        return ''
    end = _dt(run.get('updated'))
    return 'in ' + span((end - start).total_seconds()) if start is not None and end is not None else ''


def timing(run, fetched_at, now=None) -> str:
    """`HH:MM UTC` plus the duration of a finished run or the elapsed time of a running one (as of fetch, R5.72)."""
    start = _dt(run.get('created'))
    if start is None:
        return clock(run.get('created'))
    tail = run_time(run, fetched_at, now)
    return '%s UTC%s' % (start.strftime('%H:%M'), ' ' + tail if tail else '')


def due(tasks, now) -> bool:
    """R5.75: True when an open task holds a snapshot with a queued or running run older than REFRESH_AFTER_S, or any
    snapshot that is stale, so progress-branch asks the host again. Never True for tasks with no stored runs."""
    for t in tasks:
        stored = t.get('ci_runs') if wants_runs(t) else None
        if not isinstance(stored, dict) or not stored.get('runs'):
            continue
        age = age_s(stored.get('fetched_at'), now)
        if age is None:
            continue
        if age > STALE_AFTER_S or (age > REFRESH_AFTER_S and any(r.get('state') in UNFINISHED for r in stored['runs'])):
            return True
    return False


def any_stale(tasks, now) -> bool:
    """True when an open task's stored snapshot is stale at `now` (R5.71)."""
    return any(wants_runs(t) and isinstance(t.get('ci_runs'), dict) and t['ci_runs'].get('runs')
               and is_stale(t['ci_runs'].get('fetched_at'), now) for t in tasks)
