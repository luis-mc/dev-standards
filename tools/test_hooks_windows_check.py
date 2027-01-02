#!/usr/bin/env python3
"""Tests for tools/hooks_windows_check.py on a fake plugins tree. Run: python3 -I tools/test_hooks_windows_check.py"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hooks_windows_check as hwc  # noqa: E402

CMD = 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/hook.py"'


def make(root, script, event="Stop", name="p"):
    p = root / name
    (p / "hooks").mkdir(parents=True)
    (p / "scripts").mkdir()
    (p / "hooks" / "hooks.json").write_text(json.dumps(
        {"hooks": {event: [{"hooks": [{"type": "command", "command": CMD}]}]}}))
    (p / "scripts" / "hook.py").write_text(script)
    return p


@unittest.skipUnless(shutil.which("bash") and shutil.which("python3"), "needs bash and python3")
class HooksWindowsCheckTest(unittest.TestCase):
    def run_hook(self, script, event="Stop"):
        with tempfile.TemporaryDirectory() as d:
            make(Path(d), script, event)
            return hwc.check(Path(d), shutil.which("bash"), timeout=30)

    def test_silent_hook_passes(self):
        res = self.run_hook("import sys\nsys.stdin.read()\n")
        self.assertEqual(list(res.values()), [[]])

    def test_json_object_passes(self):
        res = self.run_hook("import json\nprint(json.dumps({'decision': 'approve'}))\n")
        self.assertEqual(list(res.values()), [[]])

    def test_event_reaches_stdin(self):
        src = ("import json, sys\nd = json.load(sys.stdin)\n"
               "sys.exit(0 if d['hook_event_name'] == 'SessionStart' and d['cwd'] else 3)\n")
        self.assertEqual(list(self.run_hook(src, "SessionStart").values()), [[]])

    def test_plugin_root_is_set(self):
        src = "import os, sys\nsys.exit(0 if os.environ.get('CLAUDE_PLUGIN_ROOT') else 4)\n"
        self.assertEqual(list(self.run_hook(src).values()), [[]])

    def test_nonzero_exit_fails(self):
        res = self.run_hook("import sys\nsys.exit(2)\n")
        self.assertTrue(list(res.values())[0][0].startswith("exit 2"))

    def test_plain_text_output_fails(self):
        res = self.run_hook("print('hello')\n")
        self.assertIn("stdout is not JSON", list(res.values())[0][0])

    def test_json_array_fails(self):
        res = self.run_hook("print('[1]')\n")
        self.assertEqual(list(res.values())[0], ["stdout JSON is not an object"])

    def test_traceback_fails(self):
        res = self.run_hook("raise SystemExit(0) if False else print(1/0)\n")
        problems = list(res.values())[0]
        self.assertTrue(any(p.startswith("exit 1") for p in problems))

    def test_timeout_fails(self):
        with tempfile.TemporaryDirectory() as d:
            make(Path(d), "import time\ntime.sleep(20)\n")
            res = hwc.check(Path(d), shutil.which("bash"), timeout=1)
        self.assertEqual(list(res.values())[0], ["timed out after 1 s"])

    def test_no_hooks_is_an_empty_result(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "bare").mkdir()
            self.assertEqual(hwc.check(Path(d), "bash"), {})
            self.assertEqual(hwc.main([d]), 1)

    def test_fixture_event_names(self):
        for ev in ("PreToolUse", "PostToolUse", "PostToolUseFailure", "UserPromptSubmit", "Stop", "SessionStart"):
            self.assertEqual(hwc.fixture_event(ev, "/x")["hook_event_name"], ev)
        self.assertIn("tool_name", hwc.fixture_event("PreToolUse", "/x"))

    def test_shipped_plugins_pass(self):
        root = Path(__file__).resolve().parent.parent / "claude" / "plugins"
        res = hwc.check(root, shutil.which("bash"))
        self.assertTrue(res)
        self.assertEqual({k: v for k, v in res.items() if v}, {})


if __name__ == "__main__":
    unittest.main()
