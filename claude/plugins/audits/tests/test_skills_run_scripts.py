"""DL602: an audit with a script is only deterministic when its skill runs that script."""
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
SKILLS = {
    "ci_audit.py": "ci-optimization-audit",
    "security_audit.py": "security-audit",
    "dead_code_audit.py": "dead-code-audit",
}


class SkillsRunScripts(unittest.TestCase):
    def test_every_audit_script_has_a_skill(self):
        scripts = {p.name for p in (PLUGIN / "scripts").glob("*_audit.py")}
        self.assertEqual(scripts, set(SKILLS))

    def test_every_skill_runs_its_script(self):
        for script, skill in SKILLS.items():
            text = (PLUGIN / "skills" / skill / "SKILL.md").read_text(encoding="utf-8")
            command = 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/%s" --root .' % script
            self.assertIn(command, text, skill)


if __name__ == "__main__":
    unittest.main()
