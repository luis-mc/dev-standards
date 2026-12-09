#!/usr/bin/env python3
"""Tests for DL496 (R5.52): full-progress.md and full-progress.html group tasks the same way.

Run:  python -I claude/plugins/docs/tests/test_dl496_same_grouping.py
"""
import datetime as dt
import os
import re
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))
import progress_md as PM
import progress_groups as PG
import render_artifacts as R

TESTS = []
NOW = dt.datetime(2026, 12, 8, 18, 30, tzinfo=dt.timezone.utc)


def case(fn):
    TESTS.append(fn)
    return fn


def task(id_, status, **kw):
    t = {'id': id_, 'owner': 'demo', 'status': status, 'item': 'Item ' + id_, 'detail': '', 'expected': ''}
    t.update(kw)
    return t


def md_release_ids(md, n):
    """The task ids listed inside the `### RELEASE-n` section of the md."""
    m = re.search(r'### RELEASE-%d .*?(?=\n### |\n## |\n---)' % n, md, re.S)
    return set(re.findall(r'`([A-Z]+\d+)`', m.group(0))) if m else set()


def html_groups(tasks):
    return {key: [t['id'] for t in shown] for key, _, shown, _ in R.release_groups(tasks, NOW)}


@case
def todo_release_with_running_tasks_is_in_both():
    tasks = [task('DL10', 'To do', release=10, item='RELEASE-10: Next'),
             task('DL11', 'Running', rides='DL10'), task('DL12', 'Built', rides='DL10')]
    html = html_groups(tasks)['release-10']
    assert html == ['DL10', 'DL11', 'DL12'], html
    md = PM.build({'tasks': tasks}, 'o/r', now=NOW)
    assert md_release_ids(md, 10) >= {'DL11', 'DL12'}, md_release_ids(md, 10)


@case
def live_release_is_handled_the_same():
    tasks = [task('DL20', 'Live', release=20, changed='2026-12-08T10:00', item='RELEASE-20: Done'),
             task('DL21', 'Live', rides='DL20', changed='2026-12-08T10:00')]
    assert not any(k.startswith('release-') for k in html_groups(tasks))
    groups, rest = PG.group_by_release(tasks)
    assert groups == [] and len(rest) == 2
    md = PM.build({'tasks': tasks}, 'o/r', now=NOW)
    assert '### RELEASE-20' not in md and 'Shipped in the last 48 hours (2)' in md


@case
def task_with_no_release_is_listed_the_same():
    tasks = [task('DL30', 'Running'), task('DL31', 'To do'), task('DL32', 'Built')]
    html = html_groups(tasks)
    assert set(html['now']) == {'DL30', 'DL31'} and html['built'] == ['DL32'], html
    md = PM.build({'tasks': tasks}, 'o/r', now=NOW)
    assert 'Running outside a release (1)' in md and 'To do (1)' in md and 'Built, not released (1)' in md
    for i in ('DL30', 'DL31', 'DL32'):
        assert md.count('`%s`' % i) == 1, i


@case
def rider_of_an_open_release_is_not_listed_twice():
    tasks = [task('DL40', 'Running', release=40, item='RELEASE-40: Now'), task('DL41', 'Running', rides='DL40')]
    md = PM.build({'tasks': tasks}, 'o/r', now=NOW)
    assert md.count('`DL41`') == 1 and 'Running outside a release' not in md


def main():
    passed = failed = 0
    for fn in TESTS:
        try:
            fn()
            passed += 1
        except Exception:
            failed += 1
            print('FAIL', fn.__name__)
            traceback.print_exc()
    print('%d passed, %d failed' % (passed, failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
