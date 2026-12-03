#!/usr/bin/env python3
"""DL438: the rule file never reaches a target with a raw {{SUBAGENT_EFFORT}}."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "render_rules.py"
sys.path.insert(0, str(SCRIPT.parent))
import render_rules as R  # noqa: E402


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


class RenderRules(unittest.TestCase):
    def test_template_holds_the_placeholder(self):
        self.assertIn("{{SUBAGENT_EFFORT}}", R.TEMPLATE.read_text(encoding="utf-8"))

    def test_render_fills_every_occurrence(self):
        out = R.render(R.TEMPLATE.read_text(encoding="utf-8"), "high")
        self.assertNotIn("{{", out)
        self.assertIn('effort: "high"', out)

    def test_an_unknown_marker_is_refused(self):
        with self.assertRaises(ValueError):
            R.render("a {{OTHER}} b", "medium")

    def test_bad_effort_is_refused(self):
        with self.assertRaises(ValueError):
            R.render("x", "low")

    def test_cli_writes_and_checks(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / ".claude/rules/agents-and-integration.md"
            r = run("--effort", "medium", "--out", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(run("--effort", "medium", "--check", str(out)).returncode, 0)
            out.write_text("Sonnet at {{SUBAGENT_EFFORT}} effort", encoding="utf-8")
            self.assertEqual(run("--effort", "medium", "--check", str(out)).returncode, 1)


if __name__ == "__main__":
    unittest.main()
