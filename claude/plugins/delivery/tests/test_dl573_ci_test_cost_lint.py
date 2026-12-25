"""DL573 (D466): every CI workflow template runs the test cost lint, the same check as the branch gate."""
import unittest
from pathlib import Path

import yaml

import _helpers  # noqa: F401

PLUGIN = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((PLUGIN / "adapters" / "github-actions").glob("*/workflows/ci.yml"))


class CiRunsTestCostLint(unittest.TestCase):
    def test_every_ci_template_runs_the_lint_with_base_on_prs(self):
        self.assertEqual(len(WORKFLOWS), 4)
        for path in WORKFLOWS:
            jobs = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]
            steps = [s for j in jobs.values() for s in j.get("steps", []) if "test_cost_lint.py" in str(s.get("run", ""))]
            self.assertEqual(len(steps), 1, path)
            run = steps[0]["run"]
            self.assertIn('--base "origin/$BASE_REF"', run, path)
            self.assertNotIn("--strict", run, path)   # config test_cost.lint decides, as in the gate
            self.assertIn("hashFiles('scripts/delivery/test_cost_lint.py')", steps[0]["if"], path)


if __name__ == "__main__":
    unittest.main()
