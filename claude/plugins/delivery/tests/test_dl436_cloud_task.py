"""DL436: a cloud routine with no ```delivery block still gets a ledger row, with its task read from the
routine name or the prompt, so DL-124 does not flag the task it works on."""
import json
import unittest
from pathlib import Path

from _helpers import make_root, L
import hook_post_tool as P
import hook_stop as S


def registry(root, rows):
    d = Path(root) / "docs" / "project"
    d.mkdir(parents=True, exist_ok=True)
    (d / "registry.json").write_text(json.dumps({"tasks": rows}))


def create(root, name, message, action="create"):
    inp = {"action": action, "body": {"name": name, "job_config": {"ccr": {"events": [{"data": {"message": {"content": message}}}]}}}}
    data = {"hook_event_name": "PostToolUse", "tool_name": "RemoteTrigger", "cwd": str(root), "session_id": "s1",
            "tool_input": inp, "tool_response": {"content": [{"type": "text", "text": "Created trigger trig_01ABCdef"}]}}
    P.handle(data, root=root)
    return L.load(root)


class CloudTask(unittest.TestCase):
    def test_task_from_the_routine_name(self):
        root = make_root()
        registry(root, [{"id": "CRSP545", "status": "Running"}])
        led = create(root, "CRSP545 wave 6 layout", "Read your brief and start.")
        rows = [a for a in led["agents"] if a.get("where") == "cloud"]
        self.assertEqual([(a["task"], a["id"]) for a in rows], [("CRSP545", "trig_01ABCdef")])

    def test_task_from_the_prompt_when_the_name_has_none(self):
        root = make_root()
        registry(root, [{"id": "DS7", "status": "Running"}])
        led = create(root, "wave 6 layout", "Task DS7: read docs/work/briefs/DS7.md")
        self.assertEqual([a["task"] for a in led["agents"]], ["DS7"])

    def test_an_id_not_in_the_record_is_not_taken(self):
        root = make_root()
        registry(root, [{"id": "DS7", "status": "Running"}])
        led = create(root, "XX999 something", "no task here")
        self.assertEqual(led["agents"], [])

    def test_the_task_is_busy_so_dl124_stays_quiet(self):
        root = make_root()
        registry(root, [{"id": "CRSP545", "status": "Running"}])
        led = create(root, "CRSP545 wave 6 layout", "go")
        self.assertEqual(S.check_running_idle(root, led, {}), [])

    def test_dl124_names_the_routine_case(self):
        root = make_root()
        registry(root, [{"id": "DS1", "status": "Running"}])
        got = S.check_running_idle(root, L.load(root), {})
        self.assertIn("cloud routine", got[0][1])
        self.assertIn("task ID", got[0][1])


if __name__ == "__main__":
    unittest.main()
