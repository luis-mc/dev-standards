"""DL560: a failed run on the head is never hidden by a newer run of the same workflow."""
import unittest

from _helpers import make_root  # noqa: F401  (puts scripts/ on the path)

import delivery_watch as W


def run(i, conclusion, wf="ci.yml", status="completed"):
    return {"id": i, "status": status, "conclusion": conclusion, "_workflow": wf}


class RedRunBlocks(unittest.TestCase):
    def test_newer_skipped_run_does_not_hide_a_failure(self):
        # the 17 Dec case: a PR edit started a second run on the same head with its jobs skipped
        runs = [run(100, "failure"), run(200, "success")]
        self.assertEqual(W.ci_state_from_runs(runs, ["ci.yml"]), "failure")
        runs = [run(100, "failure", "extra:checks"), run(200, "skipped", "extra:checks"), run(150, "success")]
        self.assertEqual(W.ci_state_from_runs(runs, ["ci.yml", "extra:checks"]), "failure")

    def test_a_rerun_of_the_same_run_clears_it(self):
        self.assertEqual(W.ci_state_from_runs([run(100, "success")], ["ci.yml"]), "success")

    def test_a_cancelled_older_run_does_not_block(self):
        runs = [run(100, "cancelled"), run(200, "success")]
        self.assertEqual(W.ci_state_from_runs(runs, ["ci.yml"]), "success")

    def test_a_failure_in_a_workflow_not_required_is_ignored(self):
        runs = [run(100, "failure", "other.yml"), run(200, "success")]
        self.assertEqual(W.ci_state_from_runs(runs, ["ci.yml"]), "success")


if __name__ == "__main__":
    unittest.main()
