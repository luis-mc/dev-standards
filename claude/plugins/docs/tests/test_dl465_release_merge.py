#!/usr/bin/env python3
"""DL465: `set-task-status --release none` removes a release number; `--merge-into` merges one release into another.

Run:  python -I claude/plugins/docs/tests/test_dl465_release_merge.py
Standard library only. Prints "N passed, M failed" and exits 0 when all pass.
"""
import os
import sys
import tempfile
import traceback
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))
import test_project_artifacts as T          # the throwaway-repository harness

TESTS = []
NOW = {'CLAUDE_ARTIFACTS_NOW': '2026-10-14T10:02:00+01:00'}


def case(fn):
    TESTS.append(fn)
    return fn


def two_releases(p):
    """RELEASE-1 is in the baseline; add RELEASE-2 and a rider on each."""
    r2 = p.ok('task-add', '--owner', 'artifacts', '--item', 'R2', '--detail', 'd', '--release', '--status', 'To do',
              env=NOW).out.strip()
    a = p.ok('task-add', '--owner', 'artifacts', '--item', 'A', '--detail', 'd', '--status', 'Running',
             '--rides', 'RELEASE-1', env=NOW).out.strip()
    b = p.ok('task-add', '--owner', 'artifacts', '--item', 'B', '--detail', 'd', '--status', 'Running',
             '--rides', r2, env=NOW).out.strip()
    return r2, a, b


@case
def dl465_release_none_removes_the_number_and_the_release_fields():
    p = ENV.baseline()
    r2, a, b = two_releases(p)
    # riders still point at r2: refused, so no rider is left riding a task that is no release
    assert p.run('set-task-status', r2, 'To do', '--release', 'none', '--rides', 'RELEASE-1', env=NOW).code != 0
    p.ok('set-task-status', b, 'Running', '--rides', 'RELEASE-1', env=NOW)
    p.ok('set-task-status', r2, 'To do', '--release', 'none', '--rides', 'RELEASE-1', env=NOW)
    t = p.task(r2)
    assert 'release' not in t and t.get('rides') and 'phases' not in t, t
    assert p.run('check').code == 0, p.run('check').all


@case
def dl465_merge_into_moves_the_riders_and_drops_the_number():
    p = ENV.baseline()
    r2, a, b = two_releases(p)
    r1 = p.task(a)['rides']
    p.ok('set-task-status', r2, 'To do', '--merge-into', 'RELEASE-1', env=NOW)
    assert 'release' not in p.task(r2), p.task(r2)
    assert p.task(r2).get('rides') == r1, p.task(r2)
    assert p.task(b).get('rides') == r1 and p.task(a).get('rides') == r1, (p.task(a), p.task(b))
    assert p.run('check').code == 0, p.run('check').all


@case
def dl465_merge_into_refuses_a_non_release_or_itself():
    p = ENV.baseline()
    r2, a, b = two_releases(p)
    assert p.run('set-task-status', r2, 'To do', '--merge-into', r2, env=NOW).code != 0
    assert p.run('set-task-status', a, 'Running', '--merge-into', 'RELEASE-1', env=NOW).code != 0   # a is no release
    assert p.run('set-task-status', r2, 'To do', '--merge-into', a, env=NOW).code != 0              # a is no release
    assert p.run('set-task-status', r2, 'To do', '--merge-into', 'RELEASE-1', '--release', '3', env=NOW).code != 0


def main():
    global ENV
    T.TMP = Path(tempfile.mkdtemp(prefix='ptestdl465-'))
    (T.TMP / 'nullconfig').write_text('', encoding='utf-8')
    ENV = T.Env()
    passed = failed = 0
    try:
        for fn in TESTS:
            try:
                fn()
                passed += 1
            except Exception:
                failed += 1
                print('FAIL %s' % fn.__name__)
                traceback.print_exc()
    finally:
        T._rmtree(T.TMP)
    print('%d passed, %d failed' % (passed, failed))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
