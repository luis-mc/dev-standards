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


def timing(run, fetched_at) -> str:
    """`HH:MM UTC` plus the duration of a finished run or the elapsed time of a running one (as of fetch)."""
    start = _dt(run.get('created'))
    if start is None:
        return clock(run.get('created'))
    end = _dt(run.get('updated')) if run.get('state') in ('passed', 'failed', 'cancelled') else _dt(fetched_at)
    tail = ''
    if end is not None and run.get('state') != 'queued':
        tail = ' %s %s' % ('elapsed' if run.get('state') == 'running' else 'in', span((end - start).total_seconds()))
    return '%s UTC%s' % (start.strftime('%H:%M'), tail)
