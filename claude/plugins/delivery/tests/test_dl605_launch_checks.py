"""DL605: read-only agents are exempt from DL-36/DL-89, DL-11 ignores a prohibition, DL-139 needs sources,
and a cloud launch is registered under its trig_ id."""
import argparse
import unittest

from _helpers import L, make_root
import hook_post_tool as PT
import hook_pre_tool as PRE
from test_pre_tool import run, JOIN_BRIEF
import hooklib as HL

BLOCK = "```delivery\ntask: DV152\nbranch: DV152-x\n```\nDo it"
TASK = "```delivery\ntask: DV152\n```\n"


def cfg_with_markers(root):
    cfg = HL.load_config(str(root))
    cfg["brief_markers"] = ["no attribution"]
    return cfg


class ReadOnlyAgents(unittest.TestCase):
    def setUp(self):
        self.root = make_root()
        self.cfg = cfg_with_markers(self.root)

    def agent(self, **kw):
        ti = {"prompt": TASK + "PC-bound: docs lookup tool. Look up how hooks load in the docs.", "model": "sonnet", "effort": "medium"}
        ti.update(kw)
        return run(self.root, "Agent", ti, cfg=self.cfg)

    def test_guide_agent_is_exempt(self):
        self.assertIsNone(self.agent(subagent_type="claude-code-guide"))

    def test_explore_and_plan_are_exempt(self):
        self.assertIsNone(self.agent(subagent_type="Explore"))
        self.assertIsNone(self.agent(subagent_type="Plan"))

    def test_read_only_tools_list_is_exempt(self):
        self.assertIsNone(self.agent(tools=["Read", "Grep", "Glob"]))

    def test_writing_agent_still_checked(self):
        self.assertIn("DL-89", self.agent(subagent_type="general-purpose"))
        self.assertIn("DL-89", self.agent(tools=["Read", "Edit"]))
        self.assertIn("DL-89", self.agent())

    def test_markers_still_checked_for_writers(self):
        r = self.agent(subagent_type="general-purpose", prompt=TASK + "PC-bound: x. no UI change. do it")
        self.assertIn("DL-36", r)


class JoinProhibition(unittest.TestCase):
    def setUp(self):
        self.root = make_root()

    def join(self, text):
        body = {"clear_mcp_connections": True, "session_context": {"effort_level": "medium", "model": "sonnet",
                "sources": [{"type": "git_repository", "url": "u"}]},
                "events": [{"data": {"message": {"content": "```delivery\ntask: RELEASE-1\nbranch: release/1\n```\n" + text + " (no UI change)"}}}]}
        return run(self.root, "RemoteTrigger", {"action": "create", "body": body})

    def test_prohibition_may_name_the_gate(self):
        self.assertIsNone(self.join("Join the branches. Do not run check:branch on the joined head."))
        self.assertIsNone(self.join("Never run pnpm check:branch here; push instead."))
        self.assertIsNone(self.join("Join, without check:branch or --full."))

    def test_request_to_run_it_is_refused(self):
        self.assertIn("DL-11", self.join("Join the branches, then run pnpm check:branch."))
        self.assertIn("DL-11", self.join("Do not skip tests. Run check:branch --full."))
        self.assertIn("DL-11", self.join("Do not wait. Run branch_gate.py now"))

    def test_existing_join_brief_still_refused(self):
        self.assertIn("DL-11", run(self.root, "Agent", {"prompt": JOIN_BRIEF, "model": "s", "effort": "medium"}))


class Sources(unittest.TestCase):
    def setUp(self):
        self.root = make_root()

    def create(self, sources, text=BLOCK + " (no UI change)", nested=False):
        sc = {"effort_level": "medium", "model": "sonnet"}
        if sources is not None:
            sc["sources"] = sources
        body = {"clear_mcp_connections": True, "session_context": sc,
                "events": [{"data": {"message": {"content": text}}}]}
        return run(self.root, "RemoteTrigger", {"action": "create", "body": body})

    def test_no_sources_refused(self):
        self.assertIn("DL-139", self.create(None))
        self.assertIn("DL-139", self.create([]))

    def test_with_sources_passes(self):
        self.assertIsNone(self.create([{"type": "git_repository", "url": "https://example.test/r"}]))

    def test_brief_without_repository_work_passes(self):
        self.assertIsNone(self.create(None, text="Summarise the docs. (no UI change)"))

    def test_update_is_not_a_launch(self):
        body = {"session_context": {}, "events": [{"data": {"message": {"content": BLOCK}}}]}
        self.assertIsNone(run(self.root, "RemoteTrigger", {"action": "update", "body": body}))


class Registration(unittest.TestCase):
    def post(self, root, resp):
        body = {"action": "create", "body": {"events": [{"data": {"message": {"content": BLOCK}}}]}}
        PT.handle({"hook_event_name": "PostToolUse", "tool_name": "RemoteTrigger", "tool_input": body,
                   "tool_response": resp}, root)

    def test_row_answers_to_trigger_id_behind_other_ids(self):
        for resp in ({"id": "env_1", "trigger": {"id": "trig_abc"}},
                     {"trigger": {"id": "trig_abc"}, "session_id": "cse_9"}):
            root = make_root()
            self.post(root, resp)
            rows = L.load(root)["agents"]
            self.assertEqual((len(rows), rows[0]["id"]), (1, "trig_abc"))
            ns = argparse.Namespace(agent="trig_abc", setup=5, work=30, checks=10, basis="x")
            self.assertEqual(L._cmd_agent_eta(root, ns), 0)
            self.assertEqual(L.load(root)["agents"][0]["eta"]["total_min"], 45)

    def test_other_ids_are_linked(self):
        root = make_root()
        self.post(root, {"trigger": {"id": "trig_abc"}, "session_id": "cse_9"})
        self.assertIn("cse_9", L.load(root)["agents"][0]["run_ids"])


if __name__ == "__main__":
    unittest.main()
