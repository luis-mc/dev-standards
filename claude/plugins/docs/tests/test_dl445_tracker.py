"""DL445: tracker error hints, reserved task IDs (task-add --id, next-id) and Built until installed."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _helpers  # noqa: F401,E402  (puts scripts on the path)
import project_artifacts as PA  # noqa: E402
import test_project_artifacts as P  # noqa: E402  (the throwaway project fixtures)

LATE = {'CLAUDE_ARTIFACTS_NOW': '2026-12-01T11:00:00+00:00'}      # after the change date of R5.41a


class Hints(unittest.TestCase):
    def test_long_basis_says_shorten(self):
        with self.assertRaises(PA.Fail) as cm:
            PA.clean_basis('x' * 81)
        self.assertIn('shorten --basis to 80 characters (what the estimate waits on, and how long)', cm.exception.msg)

    def test_phase_hint_names_the_release(self):
        hint = PA.phases_first_hint('DS9')
        self.assertIn('give the release phases first: set-task-status DS9 Running --phase NAME=HH:MM-HH:MM ...', hint)

    def test_bad_phase_name_still_lists_the_names(self):
        with self.assertRaises(PA.Fail) as cm:
            PA.parse_phases(['repair=09:00-09:10'], PA.datetime.now(PA.timezone.utc))
        self.assertIn('agents, join, ci, fix, merge', cm.exception.msg)


class MergedQueue(unittest.TestCase):
    EVENTS = [{'id': 'AR1', 'suggested_status': 'Live', 'event': 'gh pr merge'},
              {'id': 'AR1', 'suggested_status': 'Built', 'event': 'gh pr merge'},
              {'id': 'AR2', 'suggested_status': 'Live', 'event': 'vercel deploy --prod'},
              {'id': 'AR3', 'suggested_status': 'Live', 'event': 'pull request merged'}]

    def test_built_project_never_queues_live_for_a_merge(self):
        out = PA.merged_queue(self.EVENTS, {'merged_status': 'Built'})
        self.assertEqual([(e['id'], e['suggested_status']) for e in out],
                         [('AR1', 'Built'), ('AR2', 'Live'), ('AR3', 'Built')])

    def test_default_stays_live(self):
        out = PA.merged_queue(self.EVENTS, {})
        self.assertEqual([(e['id'], e['suggested_status']) for e in out],
                         [('AR1', 'Live'), ('AR2', 'Live'), ('AR3', 'Live')])

    def test_stop_hook_uses_merged_status(self):
        import hook_stop_artifacts as S
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, '.claude'))
            with open(os.path.join(root, '.claude', 'artifacts-queue.json'), 'w', encoding='utf-8') as f:
                json.dump({'events': [self.EVENTS[0]]}, f)
            out = S.merge_queue(root, [self.EVENTS[3]], {'merged_status': 'Built'})
            self.assertTrue(all(e['suggested_status'] == 'Built' for e in out), out)
            out = S.merge_queue(root, [self.EVENTS[3]], {'merged_status': 'Live'})
            self.assertTrue(all(e['suggested_status'] == 'Live' for e in out), out)


class Cli(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        why = P.real_available()
        if why:
            raise unittest.SkipTest(why)
        P.TMP = Path(tempfile.mkdtemp(prefix='dl445-'))
        (P.TMP / 'nullconfig').write_text('', encoding='utf-8')
        cls.env = P.Env()

    def test_release_without_phases_names_the_release(self):
        p = self.env.baseline()
        rel = p.ok('task-add', '--owner', 'project', '--item', 'Plain release', '--detail', 'd',
                   '--expected', '14 Oct ~18:00', '--release', rides=False, env=LATE).out.strip()
        r = p.run('set-task-status', 'SI1', 'Running', '--rides', rel, env=LATE)
        self.assertEqual(r.code, 1, r.all)
        self.assertIn('give the release phases first: set-task-status %s Running --phase NAME=HH:MM-HH:MM' % rel, r.err)
        r = p.run('set-task-status', rel, 'Running', rides=False, env=LATE)
        self.assertIn('set-task-status %s Running' % rel, r.err)

    def test_long_basis_cli(self):
        p = self.env.baseline()
        r = p.run('set-task-status', 'AR1', 'To do', '--expected', '14 Oct', '--basis', 'x' * 90)
        self.assertEqual(r.code, 1, r.all)
        self.assertIn('shorten --basis to 80 characters', r.err)

    def test_next_id_and_reserved_id(self):
        p = self.env.baseline()
        self.assertEqual(p.ok('next-id', '--prefix', 'AR').out.strip(), 'AR3')
        self.assertEqual(p.ok('next-id', '--prefix', 'DS').out.strip(), 'DS2')
        self.assertEqual(p.ok('next-id', '--prefix', 'DS', '--json').json()['id'], 'DS2')
        before = p.head()
        self.assertEqual(p.ok('next-id', '--prefix', 'AR').out.strip(), 'AR3')
        self.assertEqual(p.head(), before)          # next-id writes nothing
        # a free reserved ID is taken as given
        r = p.ok('task-add', '--owner', 'artifacts', '--id', 'AR10', '--item', 'Reserved', '--detail', 'd',
                 '--expected', '14 Oct')
        self.assertEqual(r.out.strip(), 'AR10')
        self.assertEqual(p.task('AR10')['item'], 'Reserved')
        self.assertEqual(p.ok('next-id', '--prefix', 'AR').out.strip(), 'AR11')
        # a taken ID is refused and the row that holds it is named
        r = p.run('task-add', '--owner', 'artifacts', '--id', 'AR1', '--item', 'Again', '--detail', 'd',
                  '--expected', '14 Oct')
        self.assertEqual(r.code, 1, r.all)
        self.assertIn('ID AR1 is taken', r.err)
        self.assertIn('"Spec"', r.err)
        # the prefix rule holds
        for argv in (['--owner', 'artifacts', '--id', 'SI9'], ['--owner', 'project', '--id', 'AR9'],
                     ['--owner', 'artifacts', '--id', 'ar9'], ['--owner', 'project', '--id', 'DS9', '--prefix', 'QA']):
            r = p.run('task-add', *argv, '--item', 'Bad', '--detail', 'd', '--expected', '14 Oct')
            self.assertEqual(r.code, 1, (argv, r.all))
        # without --id nothing changes
        self.assertEqual(p.ok('task-add', '--owner', 'artifacts', '--item', 'Next', '--detail', 'd',
                              '--expected', '14 Oct').out.strip(), 'AR11')
        p.ok('check')

    def test_pending_shows_built_for_a_merge(self):
        p = self.env.baseline()
        man = p.clone / 'docs' / 'artifacts' / 'manifest.json'
        m = json.loads(man.read_text(encoding='utf-8'))
        m['merged_status'] = 'Built'
        man.write_text(json.dumps(m, indent=2) + '\n', encoding='utf-8')
        q = p.clone / '.claude' / 'artifacts-queue.json'
        q.write_text(json.dumps({'events': [{'id': 'AR1', 'suggested_status': 'Live', 'event': 'gh pr merge'}]}),
                     encoding='utf-8')
        out = p.run('pending', '--json').json()
        self.assertEqual([(e['id'], e['suggested_status']) for e in out['queue']], [('AR1', 'Built')])


if __name__ == '__main__':
    unittest.main()
