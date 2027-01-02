#!/usr/bin/env python3
"""Tests for DL476 (Full Progress on the orphan progress branch; R5.42 to R5.47 of the artifacts feature).

Run:  python -I claude/plugins/docs/tests/test_progress_branch.py
Standard library only, temporary git repos, no network (no push). Prints "N passed, M failed".
"""
import contextlib
import datetime as dt
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(HERE), 'scripts')
sys.path.insert(0, SCRIPTS)
import progress_md as PM
import progress_branch as PB
import project_artifacts as PA

TESTS = []
NOW = dt.datetime(2026, 12, 8, 18, 30, tzinfo=dt.timezone.utc)


def case(fn):
    TESTS.append(fn)
    return fn


def sh(cwd, *a):
    return subprocess.run(['git', '-C', cwd, '-c', 'user.email=t@t', '-c', 'user.name=t', *a],
                          capture_output=True, text=True, check=True).stdout


def registry():
    return {'tasks': [
        {'id': 'DL1', 'owner': 'demo', 'status': 'Needs you', 'item': 'Decide the colour', 'expected': '08 Dec ~19:00',
         'expected_basis': 'owner answer'},
        {'id': 'DL2', 'owner': 'demo', 'status': 'Running', 'item': 'RELEASE-7: Ship it', 'release': 7, 'pr': 12,
         'expected': '08 Dec ~19:30',
         'phases': [{'name': 'ci', 'start': '2026-12-08T18:00+00:00', 'end': '2026-12-08T18:20+00:00'},
                    {'name': 'merge', 'start': '2026-12-08T18:20+00:00', 'end': '2026-12-08T19:00+00:00'}],
         'ci_runs': {'fetched_at': '2026-12-08T18:29+00:00', 'runs': [
             {'name': 'spec-lint', 'state': 'running', 'created': '2026-12-08T18:25:00Z', 'updated': '2026-12-08T18:29:00Z',
              'url': 'https://github.com/o/r/actions/runs/99', 'event': 'pull_request', 'branch': 'DL2'}]}},
        {'id': 'DL3', 'owner': 'demo', 'status': 'Running', 'item': 'Rider', 'rides': 'DL2'},
        {'id': 'DL4', 'owner': 'other', 'status': 'To do', 'item': 'Later'},
        {'id': 'DL5', 'owner': 'demo', 'status': 'Live', 'item': 'Done lately', 'release': 6, 'changed': '2026-12-08T10:00'},
    ]}


def make_repo(init_record=True):
    d = tempfile.mkdtemp(prefix='progress-')
    work = os.path.join(d, 'work')
    os.makedirs(work)
    sh(work, 'init', '-q', '-b', 'main')
    with open(os.path.join(work, 'README.md'), 'w') as f:
        f.write('x\n')
    sh(work, 'add', '-A')
    sh(work, 'commit', '-q', '-m', 'init')
    if init_record:
        cwd = os.getcwd()
        os.chdir(work)
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                assert PA.main(['init', '--project', 'demo']) == 0
                assert PA.main(['feature-new', '--key', 'demo', '--title', 'Demo', '--prefix', 'DM', '--apps', 'web']) == 0
        finally:
            os.chdir(cwd)
    return d, work


def run_cmd(work, *argv):
    cwd = os.getcwd()
    os.chdir(work)
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = PA.main(list(argv))
    finally:
        os.chdir(cwd)
    return code, out.getvalue(), err.getvalue()


@case
def md_has_the_sections_and_badges():
    md = PM.build(registry(), 'o/r', now=NOW)
    assert md.startswith('# Full Progress\n'), md[:40]
    for heading in ('## Releases in flight (1)', '### RELEASE-7 — Ship it', '## Needs you (1)',
                    '## Running outside a release (0)' if False else '## To do (1)',
                    '## Shipped in the last 48 hours (1)', '## All tasks by feature (5)'):
        assert heading in md, heading
    assert 'img.shields.io/badge/Needs%20you' in md or 'img.shields.io/badge/1%20need%20you' in md
    assert '[PR #12](https://github.com/o/r/pull/12)' in md
    assert '```mermaid' in md and 'gantt' in md and 'R7 ci' in md
    assert '| CI workflow |' in md and 'spec-lint run 99' in md
    assert '| Phase |' in md and '| Task | Status | Work |' in md      # phases and riders tables
    assert md.count('<details') == md.count('</details>')
    assert '> [!' not in md       # no alert boxes


@case
def md_without_a_repo_has_plain_pr_text():
    md = PM.build(registry(), None, now=NOW)
    assert 'PR #12' in md and 'github.com/o/r/pull' not in md and 'github.com/None' not in md


@case
def version_ignores_clock_stamps():
    a = PM.build(registry(), 'o/r', now=NOW)
    b = PM.build(registry(), 'o/r', now=NOW + dt.timedelta(minutes=3))
    page = '<html><body><p>Updated 08 Dec 2026, 18:30</p><time datetime="2026-12-08T18:30:00+00:00"></time></body></html>'
    page2 = page.replace('18:30', '18:33')
    assert PB.version_of(a, page) == PB.version_of(b, page2)
    reg = registry()
    reg['tasks'][0]['status'] = 'Running'
    c = PM.build(reg, 'o/r', now=NOW)
    assert PB.version_of(c, page) != PB.version_of(a, page)


@case
def html_has_the_twenty_second_reload():
    html = PB.with_reload('<html><body><details><summary>a</summary></details></body></html>', 'abc')
    assert 'setInterval(check,20000)' in html and 'full-progress.version.js' in html and '"abc"' in html
    assert html.index('<script>') < html.index('</body>')
    assert 'sessionStorage' in html and 'scrollTo' in html


@case
def command_writes_files_and_commits_only_on_the_progress_branch():
    d, work = make_repo()
    try:
        before = sh(work, 'log', '--format=%H', 'main')
        code, out, err = run_cmd(work, 'progress-branch')
        assert code == 0, (out, err)
        clone = os.path.join(d, 'work-progress')
        assert sorted(os.listdir(clone)) == ['.git', 'README.md', 'full-progress.html', 'full-progress.md',
                                             'full-progress.version.js'], os.listdir(clone)
        assert sh(clone, 'rev-parse', '--abbrev-ref', 'HEAD').strip() == 'progress'
        assert sh(clone, 'rev-list', '--count', 'HEAD').strip() == '1'
        assert sh(clone, 'rev-list', '--max-parents=0', 'HEAD').strip() == sh(clone, 'rev-parse', 'HEAD').strip()  # orphan
        assert sh(work, 'log', '--format=%H', 'main') == before            # the project branch got no commit
        assert 'setInterval(check,20000)' in open(os.path.join(clone, 'full-progress.html'), encoding='utf-8').read()
        assert open(os.path.join(clone, 'full-progress.md'), encoding='utf-8').read().startswith('# Full Progress')
    finally:
        shutil.rmtree(d, ignore_errors=True)


@case
def unchanged_data_commits_nothing_and_a_change_commits_once():
    d, work = make_repo()
    try:
        clone = os.path.join(d, 'work-progress')
        assert run_cmd(work, 'progress-branch')[0] == 0
        code, out, _ = run_cmd(work, 'progress-branch')
        assert code == 0 and 'unchanged' in out, out
        assert sh(clone, 'rev-list', '--count', 'HEAD').strip() == '1'
        code, out, err = run_cmd(work, 'task-add', '--owner', 'demo', '--item', 'New thing', '--detail', 'd',
                                 '--status', 'Running', '--no-release', 'docs only', '--expected', '08 Dec ~23:00')
        assert code == 0, (out, err)
        code, out, _ = run_cmd(work, 'progress-branch')
        assert code == 0 and 'written' in out, out
        assert sh(clone, 'rev-list', '--count', 'HEAD').strip() == '2'
        assert 'New thing' in open(os.path.join(clone, 'full-progress.md'), encoding='utf-8').read()
        code, out, _ = run_cmd(work, 'progress-branch')
        assert 'unchanged' in out and sh(clone, 'rev-list', '--count', 'HEAD').strip() == '2'
    finally:
        shutil.rmtree(d, ignore_errors=True)


@case
def manifest_key_sets_branch_and_clone_dir_and_enabled_default_is_off():
    st = PA.progress_settings({}, '/x/repo')
    assert st['enabled'] is False and st['branch'] == 'progress'
    assert st['clone_dir'].replace('\\', '/').endswith('/x/repo-progress'), st
    st = PA.progress_settings({'progress_branch': {'enabled': True, 'branch': 'pg', 'clone_dir': '/y/z'}}, '/x/repo')
    assert st == {'enabled': True, 'branch': 'pg', 'clone_dir': '/y/z'} or st['clone_dir'].endswith('z'), st
    assert PA.progress_enabled({'progress_branch': {'enabled': True}}) and not PA.progress_enabled({'progress_branch': {}})


@case
def enabled_progress_branch_stops_the_publish_ask():
    d, work = make_repo()
    try:
        code, out, _ = run_cmd(work, 'pending', '--json')
        found = json.loads(out)
        assert any(a['key'] == 'full-progress' for a in found['artifacts'] + found.get('settling', [])), out
        mpath = os.path.join(work, 'docs', 'project', 'manifest.json')
        m = json.load(open(mpath, encoding='utf-8'))
        m['progress_branch'] = {'enabled': True}
        json.dump(m, open(mpath, 'w', encoding='utf-8'), indent=2)
        code, out, _ = run_cmd(work, 'pending', '--json')
        found = json.loads(out)
        assert found['artifacts'] == [] and not found.get('settling'), out
        import hook_stop_artifacts as H
        assert H.progress_branch_on(m) and not H.progress_branch_on({})
    finally:
        shutil.rmtree(d, ignore_errors=True)


@case
def pending_refresh_ignores_a_stray_dot_folder_in_content():
    d, work = make_repo()
    try:
        os.makedirs(os.path.join(work, 'docs', 'project', 'content', 'demo', '.claude'))
        with open(os.path.join(work, 'docs', 'project', 'content', 'demo', '.claude', 'x.json'), 'w') as f:
            f.write('{}')
        import render_artifacts as R
        R.load_content(os.path.join(work, 'docs', 'project'), 'demo')      # raised "not a content file" before DL476
        code, out, err = run_cmd(work, 'pending', '--json', '--refresh')
        assert 'not a content file' not in out + err, (out, err)
        assert 'content/demo/.claude' not in out + err
    finally:
        shutil.rmtree(d, ignore_errors=True)


@case
def plugin_version_is_in_the_md_and_the_html():
    """The page says which plugin version wrote it, in both files."""
    import progress_md
    import progress_branch
    stamp = progress_md.plugin_stamp()
    assert stamp.startswith("luismc-docs "), stamp
    md = progress_md.build({"tasks": []}, None, None, "demo")
    assert "by " + stamp in md, md[:200]
    html = progress_branch.with_reload("<html><body>x</body></html>", "v1")
    assert "Generated by " + stamp in html


@case
def publisher_pushes_the_progress_branch_and_never_calls_claude_ai_when_on():
    # DL479 R5.48: the module source, since it runs inside Claude Code
    ts = open(os.path.join(HERE, '..', 'hooks', 'full-progress-publisher.ts'), encoding='utf-8').read()
    assert "['progress-branch', '--push', '--defer-to-watcher']" in ts
    assert "progress_branch?.enabled === true" in ts
    body = ts[ts.index('async function pushBranch'):ts.index('async function publish(')]
    assert 'mcp.call' not in body and 'mark-published' not in body and 'get_artifact' not in body
    pub = ts[ts.index('async function publish('):]
    assert pub.index('progressOn($)') < pub.index('get_artifact')     # the branch path returns before any claude.ai call


@case
def publisher_paths_are_resolved_against_the_repo_root():
    # DL479 R5.49: no relative .claude/ path is used without the root
    ts = open(os.path.join(HERE, '..', 'hooks', 'full-progress-publisher.ts'), encoding='utf-8').read()
    assert "'rev-parse', '--show-toplevel'" in ts
    for rel in ('LOG_REL', 'ALIVE_REL', 'REGISTRY_REL', 'MANIFEST_REL'):
        # DL622: the record folder is set once from `project_artifacts.py path`; those lines assign, every other use is at(...)
        uses = [l for l in ts.splitlines() if rel in l and not l.startswith(('const ', 'let ')) and not l.strip().startswith(rel + ' =')]
        assert uses and all('at(' in l or 'for (const mark' in l for l in uses), (rel, uses)
    assert "$.fs.stat('docs/docs.json')" not in ts


@case
def publisher_settles_then_writes_the_branch_while_the_session_is_open():
    # DL491 R5.71: settle timer, busy guard, unchanged-hash skip (source text: the module runs inside Claude Code)
    ts = open(os.path.join(HERE, '..', 'hooks', 'full-progress-publisher.ts'), encoding='utf-8').read()
    tick = ts[ts.index('async function settleTick'):ts.index('async function pushBranch')]
    assert 'settle_sec' in ts and 'SETTLE_DEFAULT_SEC = 60' in ts
    assert 'now - dirtyAt < (await settleMs($))' in tick
    assert 'busy' in tick and tick.index('busy') < tick.index('pushBranch(')
    assert 'h === lastHash' in tick and tick.index('h === lastHash') < tick.index('pushBranch(')
    assert 'catch' in tick and 'throw' not in tick
    assert 'if (await progressOn($)) await settleTick($, moved)' in ts
    assert "else if (moved && !busy) void publish($, 'change')" in ts    # the claude.ai path is untouched
    body = ts[ts.index('async function pushBranch'):ts.index('async function publish(')]
    assert 'if (busy || !script) return' in body and 'get_artifact' not in body and 'mcp.call' not in body


@case
def ds358_two_stamps_one_commit():
    """DS358 (a): the same record written by two generator versions is one commit."""
    import threading
    d, work = make_repo(init_record=False)
    try:
        clone = os.path.join(d, 'clone')
        md1 = PM.build(registry(), 'o/r', now=NOW) + '\nby luismc-docs 2.45.0\n'
        md2 = PM.build(registry(), 'o/r', now=NOW) + '\nby luismc-docs 2.46.1 (latest)\n'
        h1 = '<html><body><p>Generated by luismc-docs 2.45.0 (latest)</p></body></html>'
        h2 = '<html><body><p>Generated by luismc-docs 2.46.1 (latest)</p></body></html>'
        assert PB.version_of(md1, h1) == PB.version_of(md2, h2)
        r1 = PB.write(work, md1, h1, clone, push=False)
        r2 = PB.write(work, md2, h2, clone, push=False)
        assert r1['state'] == 'written' and r2['state'] == 'unchanged', (r1, r2)
        assert len(sh(clone, 'log', '--format=%h').split()) == 1
    finally:
        shutil.rmtree(d, ignore_errors=True)


@case
def ds358_older_writer_keeps_newer_page():
    """DS358 (b): an older generator never overwrites a page made by a newer one."""
    d, work = make_repo(init_record=False)
    try:
        clone = os.path.join(d, 'clone')
        md = PM.build(registry(), 'o/r', now=NOW)
        PB.write(work, md, '<html><body>a</body></html>', clone)
        with open(os.path.join(clone, 'full-progress.html'), 'a', encoding='utf-8') as f:
            f.write('<p>Generated by luismc-docs 99.0.0</p>')
        sh(clone, 'add', '-A')
        sh(clone, 'commit', '-q', '-m', 'newer')
        before = open(os.path.join(clone, 'full-progress.html'), encoding='utf-8').read()
        md2 = md.replace('Ship it', 'Ship it now')
        assert md2 != md
        r = PB.write(work, md2, '<html><body>b</body></html>', clone)
        assert r['state'] == 'skipped-newer', r
        assert open(os.path.join(clone, 'full-progress.html'), encoding='utf-8').read() == before
        assert len(sh(clone, 'log', '--format=%h').split()) == 2
    finally:
        shutil.rmtree(d, ignore_errors=True)


@case
def ds358_lock_serializes():
    """DS358 (c): a held lock makes a second writer wait, then skip; a stale or dead-pid lock is taken over."""
    d, work = make_repo(init_record=False)
    try:
        clone = os.path.join(d, 'clone')
        md = PM.build(registry(), 'o/r', now=NOW)
        PB.ensure_clone(work, clone, 'progress')
        lock = PB._lock_path(clone)
        assert PB.acquire_lock(lock, wait=1)
        assert not PB.acquire_lock(lock, wait=0.5)           # same live pid holds it
        r = PB.write(work, md, '<html><body>a</body></html>', clone, lock_wait=0.5)
        assert r['state'] == 'skipped-locked', r
        PB.release_lock(lock)
        with open(lock, 'w') as f:
            json.dump({'pid': 99999999, 'at': 0}, f)          # dead holder
        r = PB.write(work, md, '<html><body>a</body></html>', clone, lock_wait=2)
        assert r['state'] == 'written', r
        assert not os.path.exists(lock)
    finally:
        shutil.rmtree(d, ignore_errors=True)


@case
def ds358_defers_to_live_watcher():
    """DS358 (d): a fresh heartbeat with a live pid defers; a stale or dead one does not."""
    d = tempfile.mkdtemp(prefix='ds358-')
    try:
        os.makedirs(os.path.join(d, '.delivery'))
        now = dt.datetime(2026, 12, 9, 18, 0, tzinfo=dt.timezone.utc)

        def ledger(beat):
            with open(os.path.join(d, '.delivery', 'ledger.json'), 'w') as f:
                json.dump({'watchers': [{'pid': 4242, 'kind': 'delivery_watch', 'heartbeat_at': beat}]}, f)
        ledger('2026-12-09T17:59:30+00:00')
        assert PB.watcher_live(d, now=now, alive=lambda p: True)
        assert not PB.watcher_live(d, now=now, alive=lambda p: False)
        ledger('2026-12-09T17:50:00+00:00')
        assert not PB.watcher_live(d, now=now, alive=lambda p: True)
        assert not PB.watcher_live(os.path.join(d, 'none'), now=now)
        os.makedirs(os.path.join(d, '.delivery', 'state'))      # DL575: the beat is in its own file, the ledger row is old
        with open(os.path.join(d, '.delivery', 'state', 'watch-4242.json'), 'w') as f:
            json.dump({'pid': 4242, 'kind': 'delivery_watch', 'heartbeat_at': '2026-12-09T17:59:30Z'}, f)
        assert PB.watcher_live(d, now=now, alive=lambda p: True)
    finally:
        shutil.rmtree(d, ignore_errors=True)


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
