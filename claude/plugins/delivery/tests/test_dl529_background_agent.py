"""DL529: a background Agent launch is a running agent, not a done one; no 'ended with no push' alarm for it."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_watch as T   # noqa: E402
import delivery_ledger as L   # noqa: E402
import hook_post_tool as P   # noqa: E402

PROMPT = "```delivery\ntask: DL9\nbranch: DL9-x\n```\nwork"


def launch(inp_extra, resp):
    root = T.make_root({})
    data = {"hook_event_name": "PostToolUse", "tool_name": "Agent", "cwd": str(root), "session_id": "s1",
            "tool_input": dict({"prompt": PROMPT}, **inp_extra), "tool_response": resp}
    P.handle(data, root=root)
    return root, L.load(root)


def kinds(led):
    return [e["kind"] for e in led["events"]]


def watch(root):
    T.watcher(root, T.FakeShell({})).pass_needs_you()
    return L.load(root)


class BackgroundLaunch(unittest.TestCase):
    def check_running(self, inp, resp):
        root, led = launch(inp, resp)
        self.assertEqual(led["agents"][0]["state"], "running")
        self.assertNotIn("agent.done", kinds(led))
        self.assertNotIn("agent.needs_you", kinds(watch(root)))

    def test_flag_true(self):
        self.check_running({"run_in_background": True}, {"agentId": "a1"})

    def test_flag_as_string(self):
        self.check_running({"run_in_background": "true"}, {"agentId": "a1"})

    def test_result_says_async(self):
        self.check_running({}, "Async agent launched successfully.\nagentId: a1")

    def test_result_dict_async(self):
        self.check_running({}, {"agentId": "a1", "status": "async_launched"})

    def test_foreground_ended_with_no_push_needs_you(self):
        root, led = launch({}, {"agentId": "a1", "content": "finished"})
        self.assertEqual(led["agents"][0]["state"], "done")
        self.assertIn("agent.done", kinds(led))
        self.assertIn("agent.needs_you", kinds(watch(root)))


if __name__ == "__main__":
    unittest.main()
