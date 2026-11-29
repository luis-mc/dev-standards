#!/usr/bin/env python3
"""DS343 (D381, ARTIFACTSPEC R13.3): check --no-render skips only the INV-3 render comparison.

Run:  python -I claude/plugins/docs/tests/test_artifacts_ds343.py
Standard library only. Prints "N passed, M failed" and exits 0 when all pass.
"""
import json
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
SKIPPED = 'render comparison skipped (--no-render)'


def case(fn):
    TESTS.append(fn)
    return fn


def stale_page(p):
    """A page that differs from a fresh render of its record (an older template)."""
    other = p.clone_again('old-look')
    site = other / 'docs' / 'artifacts' / 'feature-the-site.html'
    site.write_text(site.read_text(encoding='utf-8') + '<!-- older template -->\n', encoding='utf-8', newline='\n')


@case
def stale_page_is_inv3_without_flag():
    p = ENV.baseline()
    stale_page(p)
    r = p.run('check')
    assert r.code == 1 and T.has_line(r.out, 'INV-3', 'feature-the-site.html'), r.all
    assert SKIPPED not in r.all, r.all


@case
def stale_page_passes_with_no_render():
    p = ENV.baseline()
    stale_page(p)
    r = p.run('check', '--no-render')
    assert r.code == 0, r.all
    assert not T.has_line(r.out, 'INV-3'), r.all
    assert r.out.count(SKIPPED) == 1, r.all


@case
def no_render_note_in_json():
    p = ENV.baseline()
    out = p.run('check', '--no-render', '--json').json()
    assert out['findings'] == [], out
    assert any(SKIPPED in n for n in out['notes']), out


def break_other_invariant(p):
    path = p.clone / 'docs' / 'artifacts' / 'registry.json'
    reg = json.loads(path.read_text(encoding='utf-8'))
    reg['tasks'][1]['detail'] = 'lost � char'
    path.write_text(json.dumps(reg, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return reg['tasks'][1]['id']


@case
def other_invariant_reported_by_both():
    p = ENV.baseline()
    tid = break_other_invariant(p)
    for args in (('check',), ('check', '--no-render')):
        r = p.run(*args)
        assert r.code == 1, (args, r.all)
        assert 'U+FFFD' in r.all and tid in r.all, (args, r.all)


def main():
    global ENV
    T.TMP = Path(tempfile.mkdtemp(prefix='ptest343-'))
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
