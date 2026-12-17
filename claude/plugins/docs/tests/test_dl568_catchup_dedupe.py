"""DL568: the session-start catch-up does not queue a cleared merge again, and suggests Built for a release."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _helpers  # noqa: F401,E402  (puts scripts on the path)
import artifact_queue as Q  # noqa: E402
import hook_session_start_artifacts as H  # noqa: E402


def pr(number, branch, merged=True):
    return {'number': number, 'headRefName': branch, 'state': 'MERGED' if merged else 'OPEN',
            'mergedAt': '2026-01-01T00:00:00Z' if merged else None}


class CatchUp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.addCleanup(self.tmp.cleanup)
        self.prs = []
        self._old = H.list_pull_requests
        H.list_pull_requests = lambda root, adapter=None: (self.prs, None)
        self.addCleanup(setattr, H, 'list_pull_requests', self._old)

    def run_catch_up(self, tasks, manifest=None):
        old = H.load_registry
        H.load_registry = lambda root, branch: {'tasks': tasks}
        try:
            H.catch_up(self.root, manifest or {'merged_status': 'Live'})
        finally:
            H.load_registry = old
        return Q.read_queue(self.root)

    def test_outcomes_carry_the_number(self):
        self.assertEqual(H.merged_prs_by_task([pr(7, 'AB1-x'), pr(9, 'AB1-y'), pr(3, 'AB2-z', False)]),
                         {'AB1': [7, 9]})

    def test_cleared_merge_is_not_queued_again(self):
        tasks = [{'id': 'AB1', 'status': 'Running'}]
        self.prs = [pr(7, 'AB1-x')]
        ev = self.run_catch_up(tasks)
        self.assertEqual((ev[0]['suggested_status'], ev[0]['prs']), ('Live', [7]))
        Q.remove_events(self.root, 'AB1')                       # queue clear
        self.assertEqual(Q.read_queue(self.root), [])
        self.assertEqual(self.run_catch_up(tasks), [])           # stays quiet
        self.prs.append(pr(8, 'AB1-more'))                       # a new merged PR queues as before
        self.assertEqual(self.run_catch_up(tasks)[0]['prs'], [7, 8])

    def test_accepted_status_is_not_dismissed(self):
        Q.append_event(self.root, 'AB1', 'Live', 'pull request merged', prs=[7])
        Q.remove_events(self.root, 'AB1', accepted_status='Live')
        self.assertEqual(Q.read_dismissed(self.root), [])
        Q.append_event(self.root, 'AB1', 'Live', 'pull request merged', prs=[7])
        Q.remove_events(self.root, 'AB1', accepted_status='Waiting')
        self.assertEqual(Q.read_dismissed(self.root), [['AB1', 7]])

    def test_release_and_rider_get_built(self):
        tasks = [{'id': 'AB1', 'status': 'Running', 'release': 5},
                 {'id': 'AB2', 'status': 'Running', 'rides': 'AB1'},
                 {'id': 'AB3', 'status': 'Running', 'rides': 'AB9'},
                 {'id': 'AB9', 'status': 'Live', 'release': 4}]
        self.prs = [pr(1, 'AB1-a'), pr(2, 'AB2-a'), pr(3, 'AB3-a')]
        got = {e['id']: e for e in self.run_catch_up(tasks)}
        self.assertEqual({k: v['suggested_status'] for k, v in got.items()},
                         {'AB1': 'Built', 'AB2': 'Built', 'AB3': 'Live'})
        self.assertIn('release is not out yet', got['AB1']['event'])

    def test_release_stays_built_under_the_stop_hook(self):
        import hook_stop_artifacts as S
        tasks = [{'id': 'AB1', 'status': 'Running', 'release': 5}]
        self.prs = [pr(1, 'AB1-a')]
        self.run_catch_up(tasks)
        out = S.merge_queue(self.root, [], {'merged_status': 'Live'})
        self.assertEqual(out[0]['suggested_status'], 'Built')

    def test_queue_file_keeps_events_list(self):
        Q.append_event(self.root, 'AB1', 'Live', 'x', prs=[1])
        Q.remove_events(self.root)
        with open(Q.queue_path(self.root)) as f:
            data = json.load(f)
        self.assertEqual(data, {'events': [], 'dismissed': [['AB1', 1]]})


if __name__ == '__main__':
    unittest.main()
