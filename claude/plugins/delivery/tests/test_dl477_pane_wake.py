"""DL477 (R5.140): the Watcher pane module runs the checks and wakes the session. The module runs inside
Claude Code, so these checks read its source as text."""
import re
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parents[1] / "hooks" / "watcher-pane.tsx").read_text(encoding="utf-8")


class PaneWake(unittest.TestCase):
    def test_runs_once_every_five_minutes_and_at_start(self):
        self.assertIn("const WAKE_EVERY_MS = 300000", SRC)
        self.assertIn("void wakeCycle($)\n    $.clock.every(WAKE_EVERY_MS", SRC.replace("\r\n", "\n"))
        self.assertIn("'--once'", SRC)
        self.assertIn("'--read-events', '--pane', '--session'", SRC)
        self.assertIn("$.plugin.root", SRC)

    def test_busy_guard_and_python_fallback(self):
        self.assertIn("if (wakeBusy) return", SRC)
        self.assertIn("finally {\n    wakeBusy = false", SRC.replace("\r\n", "\n"))
        self.assertIn("['python3', 'python']", SRC)

    def test_one_prompt_never_as_user_with_pending_guard(self):
        self.assertEqual(SRC.count("$.prompt.submit("), 1)
        self.assertNotIn("asUser", SRC)
        self.assertIn("PENDING_MS = 600000", SRC)
        self.assertIn("on('turn.complete'", SRC)
        self.assertIn("pendingSince = 0", SRC)
        self.assertIn("claim --seq", SRC)

    def test_failures_become_a_dim_note_not_a_throw(self):
        body = SRC[SRC.index("async function wakeCycle"):SRC.index("export const register")]
        self.assertIn("catch (err)", body)
        self.assertIn("is missing", body)
        self.assertIn("<Text dimColor>{wakeNote}</Text>", SRC)

    def test_red_and_toasts_stay_and_events_file_not_drawn(self):
        self.assertIn("const isBad =", SRC)
        self.assertIn("$.ui.toast(", SRC)
        self.assertFalse(re.search(r"fs\.(read|stat)\([^)]*events", SRC))


if __name__ == "__main__":
    unittest.main()
