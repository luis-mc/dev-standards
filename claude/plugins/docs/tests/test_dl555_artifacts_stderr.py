#!/usr/bin/env python3
"""DL555: errors and refusals of project_artifacts.py go to stderr only (ARTIFACTSPEC R4.50).

Run:  python -I claude/plugins/docs/tests/test_dl555_artifacts_stderr.py
Standard library only. Prints "N passed, M failed" and exits 0 when all pass.
"""
import os
import sys
import tempfile
import traceback
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_project_artifacts as T

TESTS = []
ENV = None


def case(fn):
    TESTS.append(fn)
    return fn


@case
def over_long_item_is_stderr_only():
    p = ENV.baseline()
    r = p.run('task-add', '--owner', 'project', '--item', 'x' * 81, '--detail', 'd', '--expected', '15 Oct')
    assert r.code != 0, r.all
    assert r.out == '', repr(r.out)
    assert 'R4.8' in r.err, r.err


@case
def over_long_item_json_is_stderr_only():
    p = ENV.baseline()
    r = p.run('task-add', '--owner', 'project', '--item', 'x' * 81, '--detail', 'd', '--expected', '15 Oct', '--json')
    assert r.code != 0, r.all
    assert r.out == '', repr(r.out)
    assert 'R4.8' in r.err, r.err


@case
def good_task_add_prints_only_the_id():
    p = ENV.baseline()
    r = p.run('task-add', '--owner', 'project', '--item', 'Fine', '--detail', 'd', '--expected', '15 Oct')
    assert r.code == 0, r.all
    lines = r.out.strip().splitlines()
    assert lines and lines[-1].split()[0].isalnum() and ' ' not in lines[-1].strip(), r.out
    assert len(lines) == 1, r.out


def main():
    global ENV
    T.TMP = Path(tempfile.mkdtemp(prefix='ptest555-'))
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
