#!/usr/bin/env python3
"""Tests for tools/eval_check.py on a fake repository. Run: python3 -I tools/test_eval_check.py"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_check as ec  # noqa: E402

CASE = """schema_version: "1.1"
name: demo-case
plugins: ["../../../claude/plugins/demo"]
context:
  scaffold_script: fixture.sh
execution:
  allowed_tools: [Read, Skill, Bash]
  prompt: Say hello.
graders:
  - name: skill-fired
    type: tool_used
    tool: Skill
    input_match: '"skill"\\s*:\\s*"(?:[\\w-]+:)?demo-skill"'
  - name: says-hello
    type: regex
    pattern: 'hello'
  - name: no-secret
    type: regex
    pattern: 'SECRET'
    match: not_contains
"""
PROOF = {"cases": {"demo-case": {"run": ["python3", "{plugin}/scripts/run.py"], "graders": ["says-hello", "no-secret"]}}}


def make(root: Path, case=CASE, proof=PROOF, script="print('hello')\n"):
    plugin = root / "claude" / "plugins" / "demo"
    (plugin / ".claude-plugin").mkdir(parents=True)
    (plugin / ".claude-plugin" / "plugin.json").write_text('{"name": "demo", "version": "1.0.0"}')
    (plugin / "skills" / "demo-skill").mkdir(parents=True)
    (plugin / "skills" / "demo-skill" / "SKILL.md").write_text("---\ndescription: d\n---\n")
    (plugin / "scripts").mkdir()
    (plugin / "scripts" / "run.py").write_text(script)
    d = root / "evals" / "demo" / "case"
    d.mkdir(parents=True)
    (d / "case.yaml").write_text(case)
    (d / "fixture.sh").write_text("#!/usr/bin/env bash\ntrue\n")
    (root / "evals" / "proof.json").write_text(json.dumps(proof))
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / ".github" / "workflows" / "a.yml").write_text("name: a\n# claude plugin eval . is run by hand\n")
    return root


@unittest.skipUnless(shutil.which("bash"), "needs bash")
class EvalCheckTest(unittest.TestCase):
    def problems(self, **kw):
        with tempfile.TemporaryDirectory() as d:
            make(Path(d), **kw)
            return ec.check(Path(d))

    def test_good_suite(self):
        self.assertEqual(self.problems(), [])

    def test_llm_grader_is_refused(self):
        bad = CASE.replace("type: regex\n    pattern: 'hello'", "type: llm\n    pattern: 'hello'")
        self.assertTrue(any("not script-graded" in p for p in self.problems(case=bad)))

    def test_unknown_skill(self):
        bad = CASE.replace("demo-skill", "other-skill")
        self.assertTrue(any("ships no skill other-skill" in p for p in self.problems(case=bad)))

    def test_bad_regex(self):
        bad = CASE.replace("'hello'", "'(hello'")
        self.assertTrue(any("bad regex" in p for p in self.problems(case=bad)))

    def test_missing_plugin(self):
        bad = CASE.replace("plugins/demo", "plugins/none")
        self.assertTrue(any("no .claude-plugin/plugin.json" in p for p in self.problems(case=bad)))

    def test_schema_version(self):
        bad = CASE.replace('"1.1"', '"1.0"')
        self.assertTrue(any("schema_version" in p for p in self.problems(case=bad)))

    def test_no_graders(self):
        bad = CASE.split("graders:")[0]
        self.assertTrue(any("no graders" in p for p in self.problems(case=bad)))

    def test_proof_fails_when_output_lacks_match(self):
        self.assertTrue(any("does not hold" in p for p in self.problems(script="print('bye')\n")))

    def test_proof_fails_when_not_contains_is_broken(self):
        self.assertTrue(any("no-secret" in p for p in self.problems(script="print('hello SECRET')\n")))

    def test_proof_exit_code(self):
        self.assertTrue(any("script exit 1" in p for p in self.problems(script="import sys\nprint('hello')\nsys.exit(1)\n")))

    def test_workflow_running_eval_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root = make(Path(d))
            (root / ".github" / "workflows" / "b.yml").write_text("jobs:\n  x:\n    steps:\n      - run: claude plugin eval .\n")
            self.assertTrue(any("b.yml:4" in p for p in ec.check(root)))

    def test_parser_handles_the_case_format(self):
        case = ec.parse_yaml(CASE)
        self.assertEqual(case["execution"]["allowed_tools"], ["Read", "Skill", "Bash"])
        self.assertEqual(case["graders"][0]["input_match"], '"skill"\\s*:\\s*"(?:[\\w-]+:)?demo-skill"')
        self.assertEqual(case["graders"][2]["match"], "not_contains")
        self.assertEqual(len(case["graders"]), 3)

    def test_parser_agrees_with_pyyaml_on_the_shipped_suite(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML not installed")
        root = Path(__file__).resolve().parent.parent
        for path in ec.find_cases(root):
            text = path.read_text(encoding="utf-8")
            self.assertEqual(ec.parse_yaml(text), yaml.safe_load(text), path.name)

    def test_shipped_suite_passes(self):
        self.assertEqual(ec.check(Path(__file__).resolve().parent.parent), [])


if __name__ == "__main__":
    unittest.main()
