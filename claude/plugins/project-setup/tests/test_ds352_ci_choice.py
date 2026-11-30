"""DS352: claude-setup asks which CI service; the GitHub Actions asset takes its runner from variables."""
import re
import unittest
from pathlib import Path

CS = Path(__file__).resolve().parent.parent / "skills/claude-setup"
ASSET = CS / "assets/ci/github-actions/dev-standards.yml"
CHAIN = ("${{ fromJSON(vars.RUNNER_LINUX || vars.CRSP_RUNS_ON_LINUX || vars.CI_RUNS_ON "
         "|| '\"ubuntu-latest\"') }}")


def skill_text():
    return "\n".join(p.read_text("utf-8") for p in [CS / "SKILL.md", *sorted((CS / "references").glob("*.md"))])


class RunsOn(unittest.TestCase):
    def test_asset_moved(self):
        self.assertTrue(ASSET.is_file())
        self.assertFalse((CS / "assets/ci/dev-standards.yml").exists())

    def test_runs_on_is_variable_chain(self):
        lines = [l.strip() for l in ASSET.read_text("utf-8").splitlines()
                 if l.strip().startswith("runs-on:")]
        self.assertTrue(lines)
        for l in lines:
            self.assertEqual(l, "runs-on: " + CHAIN)

    def test_no_hosted_runner_literal(self):
        self.assertNotRegex(ASSET.read_text("utf-8"),
                            r"runs-on:\s*['\"]?(ubuntu|windows|macos)-[\w.]+['\"]?\s*$")


class Question(unittest.TestCase):
    def test_ci_question_lists_both_options(self):
        text = skill_text()
        m = re.search(r"\*\*CI service\*\*: which CI service does the project use\?[^\n]*", text)
        self.assertIsNotNone(m)
        self.assertIn("`GitHub Actions`", m.group(0))
        self.assertIn("`Another service`", m.group(0))

    def test_another_service_writes_no_workflow(self):
        text = skill_text()
        self.assertIn("**CI, Another service** — write no workflow", text)
        self.assertIn("Left for you", text)
        self.assertIn("Skip it for `Another service`", text)

    def test_no_old_asset_path(self):
        self.assertNotIn("assets/ci/dev-standards.yml", skill_text())


if __name__ == "__main__":
    unittest.main()
