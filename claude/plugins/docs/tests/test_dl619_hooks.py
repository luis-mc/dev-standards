"""DL619: the hooks cost nothing in a project that never adopted the plugin, start without a fork, run one process
per event, read `pending` once at Stop, keep parallel state writes, send a short docs rule and cache the
SessionStart pull request list."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _helpers  # noqa: F401,E402  (puts scripts on the path)

PLUGIN = Path(__file__).resolve().parent.parent
SCRIPTS = PLUGIN / 'scripts'


def repo(adopted=False, files=None):
    d = tempfile.mkdtemp(prefix='dl619-')
    subprocess.run(['git', '-C', d, 'init', '-q', '-b', 'main'], check=True)
    if adopted:
        os.makedirs(os.path.join(d, 'docs', 'project'))
        Path(d, 'docs', 'project', 'manifest.json').write_text('{"default_branch": "main"}', encoding='utf-8')
        Path(d, 'docs', 'project', 'registry.json').write_text('{"tasks": []}', encoding='utf-8')
    for rel, text in (files or {}).items():
        p = Path(d, rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8')
    return d


def git_shim(folder):
    """A `git` on PATH that logs every call and then runs the real git."""
    real = subprocess.run(['which', 'git'], capture_output=True, text=True).stdout.strip()
    log = os.path.join(folder, 'git-calls.log')
    shim = os.path.join(folder, 'git')
    Path(shim).write_text('#!/bin/sh\necho "$@" >> "%s"\nexec "%s" "$@"\n' % (log, real), encoding='utf-8')
    os.chmod(shim, os.stat(shim).st_mode | stat.S_IEXEC)
    return log


def run_script(name, cwd, payload, env=None, args=()):
    e = dict(os.environ, **(env or {}))
    return subprocess.run([sys.executable, '-I', str(SCRIPTS / name), *args], cwd=cwd, env=e, capture_output=True,
                          text=True, input=json.dumps(payload))


class NotAdopted(unittest.TestCase):
    def test_every_hook_exits_on_files_alone(self):
        d = repo(adopted=False, files={'docs/a.md': 'x', '.claude/keep': ''})
        tools = tempfile.mkdtemp(prefix='dl619-bin-')
        log = git_shim(tools)
        env = {'PATH': tools + os.pathsep + os.environ['PATH']}
        payload = {'session_id': 's1', 'cwd': d, 'hook_event_name': 'PostToolUse', 'tool_name': 'Bash',
                   'tool_input': {'command': 'gh pr merge 5', 'run_in_background': True}, 'tool_response': {}}
        before = sorted(os.listdir(os.path.join(d, '.claude')))
        for name, args in (('hook_post_tool_use.py', ()), ('hook_user_prompt_submit.py', ()),
                           ('hook_stop_artifacts.py', ()), ('hook_session_start_artifacts.py', ()),
                           ('hook_dispatch.py', ('stop',)), ('hook_dispatch.py', ('session-start',))):
            r = run_script(name, d, payload, env, args)
            self.assertEqual((r.returncode, r.stdout), (0, ''), (name, r.stderr))
        self.assertFalse(os.path.exists(log), 'a git call was made: ' + (open(log).read() if os.path.exists(log) else ''))
        self.assertEqual(sorted(os.listdir(os.path.join(d, '.claude'))), before)      # no state file, no cache
        self.assertFalse(os.path.exists(os.path.join(d, '.claude', 'artifacts-stop-state.json')))

    def test_a_prompt_in_a_docs_only_project_writes_no_state(self):
        d = repo(adopted=False, files={'docs/a.md': 'x'})
        run_script('hook_user_prompt_submit.py', d, {'session_id': 's1', 'cwd': d})
        self.assertFalse(os.path.exists(os.path.join(d, '.claude')))

    def test_an_adopted_project_still_stamps_the_turn(self):
        d = repo(adopted=True)
        run_script('hook_user_prompt_submit.py', d, {'session_id': 's1', 'cwd': d})
        state = json.load(open(os.path.join(d, '.claude', 'artifacts-stop-state.json'), encoding='utf-8'))
        self.assertIn('turn:s1', state)

    def test_adopt_test_by_each_marker(self):
        import hook_adopt as A
        for rel in ('docs/docs.json', '.claude/artifacts.json', 'docs/project/manifest.json',
                    'docs/artifacts/manifest.json'):
            d = repo(files={rel: '{}'})
            self.assertTrue(A.is_adopted(d), rel)
            self.assertFalse(A.not_adopted({'cwd': d}), rel)
        self.assertTrue(A.not_adopted({'cwd': repo()}))


class Launcher(unittest.TestCase):
    def commands(self):
        hooks = json.loads((PLUGIN / 'hooks' / 'hooks.json').read_text(encoding='utf-8'))['hooks']
        return hooks, [h['command'] for groups in hooks.values() for g in groups for h in g['hooks']]

    def test_no_fork_launcher(self):
        _, cmds = self.commands()
        for c in cmds:
            self.assertTrue(c.startswith('if hash python3'), c)
            self.assertIn('exec python3', c)
            self.assertIn('exec python ', c)
            self.assertNotIn('|', c.replace('||', ''), c)          # no pipeline, so no extra process
            self.assertNotIn('command -v', c)

    def test_one_process_per_event(self):
        hooks, _ = self.commands()
        for event in ('Stop', 'SessionStart', 'UserPromptSubmit', 'PostToolUse', 'PostToolUseFailure'):
            cmds = [h['command'] for g in hooks[event] for h in g['hooks']]
            self.assertEqual(len(cmds), 1, event)
        self.assertIn('hook_dispatch.py" stop', hooks['Stop'][0]['hooks'][0]['command'])
        self.assertIn('hook_dispatch.py" session-start', hooks['SessionStart'][0]['hooks'][0]['command'])

    def test_the_command_runs_and_passes_the_exit_code(self):
        hooks, _ = self.commands()
        d = repo()
        cmd = hooks['Stop'][0]['hooks'][0]['command']
        r = subprocess.run(['bash', '-c', cmd], cwd=d, input='{}', capture_output=True, text=True,
                           env=dict(os.environ, CLAUDE_PLUGIN_ROOT=str(PLUGIN)))
        self.assertEqual((r.returncode, r.stdout), (0, ''), r.stderr)


class Dispatch(unittest.TestCase):
    def test_combine_joins_answers(self):
        import hook_dispatch as X
        out = X.combine([{'systemMessage': 'a'}, {'decision': 'block', 'reason': 'r1', 'systemMessage': 'b'},
                         {'decision': 'block', 'reason': 'r2'}])
        self.assertEqual(out, {'decision': 'block', 'reason': 'r1\n\nr2', 'systemMessage': 'a\nb'})
        out = X.combine([{'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': 'x'}},
                         {'hookSpecificOutput': {'hookEventName': 'SessionStart', 'additionalContext': 'y'}}])
        self.assertEqual(out['hookSpecificOutput']['additionalContext'], 'x\n\ny')

    def test_session_start_gives_both_rules_in_one_answer(self):
        d = repo(adopted=True, files={'docs/docs.json': '{}'})
        r = run_script('hook_dispatch.py', d, {'session_id': 's1', 'cwd': d}, args=('session-start',))
        self.assertEqual(r.returncode, 0, r.stderr)
        text = json.loads(r.stdout)['hookSpecificOutput']['additionalContext']
        self.assertIn('luismc-docs (DOCSPEC)', text)
        self.assertIn('rules for work in this project', text)

    def test_one_handler_failing_does_not_stop_the_other(self):
        import hook_dispatch as X
        text, code = X.run_handler('no_such_handler_module', b'{}')
        self.assertEqual((text, code), ('', 0))


class StopReadsPendingOnce(unittest.TestCase):
    def test_settling_comes_from_the_one_read(self):
        d = repo(adopted=True)
        counter = os.path.join(d, 'pending-calls.txt')
        fake = os.path.join(d, 'fake_pa.py')
        Path(fake).write_text(
            'import json, sys\nopen(%r, "a").write("x")\n'
            'print(json.dumps({"artifacts": [], "queue": [], "settling": [{"wait_sec": 7}]}))\n' % counter,
            encoding='utf-8')
        r = run_script('hook_stop_artifacts.py', d, {'session_id': 's1', 'cwd': d}, {'CLAUDE_ARTIFACTS_SCRIPT': fake})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(open(counter).read(), 'x', 'pending ran more than once')
        self.assertIn('waiting 7 s', json.loads(r.stdout)['systemMessage'])

    def test_in_process_pending_is_read_once(self):
        import hook_stop_artifacts as S
        d = repo(adopted=True)
        calls = []
        old = S.run_pending_in_process
        S.run_pending_in_process = lambda root: calls.append(root) or (0, json.dumps({'settling': [{'wait_sec': 2}]}), '')
        try:
            extra = {}
            found = S.pending_items(d, str(SCRIPTS / 'project_artifacts.py'), extra)
        finally:
            S.run_pending_in_process = old
        self.assertEqual((found, len(calls), extra['settling']), (([], [], [], []), 1, [{'wait_sec': 2}]))


class StateKeepsParallelWrites(unittest.TestCase):
    def test_twelve_prompts_at_once_keep_twelve_entries(self):
        d = repo(adopted=True)
        procs = [subprocess.Popen([sys.executable, '-I', str(SCRIPTS / 'hook_user_prompt_submit.py')], cwd=d,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                 for _ in range(12)]
        for i, p in enumerate(procs):
            p.stdin.write(json.dumps({'session_id': 'sess%d' % i, 'cwd': d}))
            p.stdin.close()
        for p in procs:
            p.wait(30)
        state = json.load(open(os.path.join(d, '.claude', 'artifacts-stop-state.json'), encoding='utf-8'))
        self.assertEqual(sorted(state), sorted('turn:sess%d' % i for i in range(12)))
        left = [n for n in os.listdir(os.path.join(d, '.claude')) if n.endswith('.lock') or n.endswith('.tmp')]
        self.assertEqual(left, [])

    def test_a_write_applies_only_what_the_process_changed(self):
        import hook_post_tool_use as P
        d = repo(adopted=True)
        path = os.path.join(d, '.claude', 'artifacts-stop-state.json')
        state = P.read_state(path)
        state['mine'] = {'blocks': 1}
        os.makedirs(os.path.dirname(path), exist_ok=True)
        Path(path).write_text(json.dumps({'other': {'blocks': 2}}), encoding='utf-8')      # another hook wrote meanwhile
        P.write_state(path, state)
        self.assertEqual(json.load(open(path, encoding='utf-8')), {'other': {'blocks': 2}, 'mine': {'blocks': 1}})
        state = P.read_state(path)
        del state['other']
        P.write_state(path, state)
        self.assertEqual(sorted(json.load(open(path, encoding='utf-8'))), ['mine'])

    def test_a_stale_lock_does_not_block(self):
        import hook_post_tool_use as P
        d = repo(adopted=True)
        path = os.path.join(d, '.claude', 'artifacts-stop-state.json')
        os.makedirs(os.path.dirname(path))
        lock = path + '.lock'
        Path(lock).write_text('', encoding='utf-8')
        old = time.time() - 60
        os.utime(lock, (old, old))
        state = P.read_state(path)
        state['k'] = 1
        P.write_state(path, state)
        self.assertEqual(json.load(open(path, encoding='utf-8')), {'k': 1})


class ShortDocsRule(unittest.TestCase):
    def rule(self, files):
        d = repo(adopted=True, files=dict({'docs/docs.json': '{}'}, **files))
        r = run_script('hook_session_start_docs.py', d, {'cwd': d})
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)['hookSpecificOutput']['additionalContext']

    def test_short_when_agents_md_has_the_docs_section(self):
        text = self.rule({'AGENTS.md': '## Documentation (DOCSPEC)\n- Before you finish: `docs_check.py`.\n'})
        self.assertIn('AGENTS.md', text)
        self.assertNotIn('Never hand-edit generated files', text)
        self.assertLess(len(text), 260)

    def test_full_when_agents_md_has_none(self):
        text = self.rule({})
        self.assertIn('Never hand-edit generated files', text)
        self.assertGreater(len(text), 600)

    def test_short_rule_points_at_the_ux_rules_only_with_a_design_system(self):
        agents = {'AGENTS.md': '(DOCSPEC) docs_check.py'}
        self.assertNotIn('CORE-1', self.rule(agents))
        self.assertIn('CORE-1', self.rule(dict(agents, **{'docs/design-system/ux-rules.md': '# x'})))


class GhCache(unittest.TestCase):
    def setUp(self):
        import hook_session_start_artifacts as H
        self.H = H
        self.root = repo(adopted=True)
        self.calls = []
        self.fake = type('F', (), {})()
        H.forge, self._forge = type('M', (), {'ForgeError': H.forge.ForgeError, 'prs_all': self._prs_all}), H.forge
        self.result = [{'number': 1, 'head_ref': 'AB1-x', 'state': 'MERGED', 'merged_at': 'z'}]
        self._env = dict(os.environ)
        os.environ.pop('CLAUDE_ARTIFACTS_GH', None)
        os.environ['CLAUDE_ARTIFACTS_GH_CACHE_SECONDS'] = '600'
        self.addCleanup(self.restore)

    def restore(self):
        self.H.forge = self._forge
        os.environ.clear()
        os.environ.update(self._env)

    def _prs_all(self, *a, **k):
        self.calls.append(1)
        if self.result is None:
            raise self._forge.ForgeError('x', returncode=1)
        return self.result

    def test_second_start_reads_the_cache(self):
        first = self.H.list_pull_requests(self.root)
        second = self.H.list_pull_requests(self.root)
        self.assertEqual(first, second)
        self.assertEqual(first[0][0]['headRefName'], 'AB1-x')
        self.assertEqual(len(self.calls), 1)

    def test_an_old_cache_is_fetched_again(self):
        self.H.list_pull_requests(self.root)
        path = os.path.join(self.root, self.H.GH_CACHE_NAME)
        data = json.load(open(path))
        data['at'] -= 3600
        Path(path).write_text(json.dumps(data))
        self.H.list_pull_requests(self.root)
        self.assertEqual(len(self.calls), 2)

    def test_a_failure_is_not_cached(self):
        self.result = None
        self.assertIsNone(self.H.list_pull_requests(self.root)[0])
        self.assertFalse(os.path.exists(os.path.join(self.root, self.H.GH_CACHE_NAME)))

    def test_the_test_seam_is_not_cached_by_default(self):
        del os.environ['CLAUDE_ARTIFACTS_GH_CACHE_SECONDS']
        os.environ['CLAUDE_ARTIFACTS_GH'] = 'fake-gh'
        self.H.list_pull_requests(self.root)
        self.H.list_pull_requests(self.root)
        self.assertEqual(len(self.calls), 2)


if __name__ == '__main__':
    unittest.main()
