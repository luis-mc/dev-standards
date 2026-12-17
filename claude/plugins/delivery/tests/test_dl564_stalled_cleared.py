"""DL564 (D460): agent-check clears a stall when the agent is alive; the Stop hook then does not block."""
import contextlib
import io
import json
import unittest
from pathlib import Path

from _helpers import make_root, L
import hook_stop

AT = "2026-11-13T11:00:00Z"


def run(root, *argv):
    with contextlib.redirect_stdout(io.StringIO()):
        return L.main(["--root", str(root)] + list(argv))


def agent(root):
    return json.loads((Path(root) / ".delivery" / "ledger.json").read_text())["agents"][0]


def seed(root, **kw):
    row = {"id": "a1", "task": "T1", "state": "stalled", "stalled": True, "check_note": "STALLED: idle",
           "started": "2026-11-13T09:00:00Z", "last_checked": "2026-11-13T09:30:00Z"}
    row.update(kw)
    L.update(root, lambda led: led["agents"].append(row))


class StalledCleared(unittest.TestCase):
    def test_newer_event_clears_stall(self):
        root = make_root()
        seed(root)
        self.assertEqual(run(root, "agent-check", "T1", "--last-event-at", "2026-11-13T10:00:00Z"), 0)
        a = agent(root)
        self.assertEqual(a["state"], "running")
        self.assertFalse(a["stalled"])
        self.assertNotIn("check_note", a)

    def test_note_clears_stall_unless_stalled_flag(self):
        root = make_root()
        seed(root)
        run(root, "agent-check", "T1", "--note", "stalled", "--stalled")
        self.assertEqual(agent(root)["state"], "stalled")
        run(root, "agent-check", "T1", "--note", "CI running")
        self.assertEqual(agent(root)["state"], "running")

    def test_old_event_keeps_stall(self):
        root = make_root()
        seed(root)
        run(root, "agent-check", "T1", "--last-event-at", "2026-11-13T09:00:00Z")
        self.assertEqual(agent(root)["state"], "stalled")

    def test_hook_ignores_stall_older_than_alive_check(self):
        cfg = {"check_min": 10_000}
        at = hook_stop.H.parse_ts(AT)
        row = {"id": "a1", "task": "T1", "state": "stalled", "started": "2026-11-13T09:00:00Z",
               "last_checked": "2026-11-13T10:00:00Z", "alive_checked_at": "2026-11-13T10:00:00Z"}
        self.assertFalse(any("stalled" in m for _, m in hook_stop.check_agents({"agents": [row]}, cfg, at)))
        row["last_checked"] = "2026-11-13T10:30:00Z"      # a later check flags it again
        self.assertTrue(any("stalled" in m for _, m in hook_stop.check_agents({"agents": [row]}, cfg, at)))


if __name__ == "__main__":
    unittest.main()
