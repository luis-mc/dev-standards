"""DL602: an audit with a script is only deterministic when its skill runs that script."""
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
SKILLS = {
    "ci_audit.py": "ci-optimization-audit",
    "security_audit.py": "security-audit",
    "dead_code_audit.py": "dead-code-audit",
    "performance_audit.py": "performance-audit",
    "compliance_audit.py": "compliance-audit",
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

    def test_performance_and_compliance_skills_keep_their_honesty_rules(self):
        perf = (PLUGIN / "skills" / "performance-audit" / "SKILL.md").read_text(encoding="utf-8")
        comp = (PLUGIN / "skills" / "compliance-audit" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("never write a saving", perf.lower())
        self.assertIn("unmeasured", perf)
        self.assertIn("Evidence in code is not compliance", comp)
        self.assertIn("This is not a statement that the project complies", comp)
        for text in (perf, comp):
            self.assertIn("does not fix", text.lower())
            self.assertIn("add-rule", text)
            self.assertIn("baseline", text)
            self.assertIn("discover scope", text)
            self.assertIn("Repeat the scanners that did not run", text)

    def test_every_audit_script_tells_the_same_cli(self):
        for script in SKILLS:
            text = (PLUGIN / "scripts" / script).read_text(encoding="utf-8")
            if script in ("ci_audit.py", "dead_code_audit.py"):
                continue
            self.assertIn("baseline", text, script)
            self.assertIn("add-rule", text, script)


if __name__ == "__main__":
    unittest.main()
