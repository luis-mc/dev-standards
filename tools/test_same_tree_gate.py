#!/usr/bin/env python3
"""Tests for tools/same_tree_gate.py (DL488). Run: python3 tools/test_same_tree_gate.py

The gh and git helpers are replaced, so no network and no repository is needed."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import same_tree_gate as g  # noqa: E402

SHA = "a" * 40
OLD = "b" * 40
REPO = "o/r"
ENV = {"GITHUB_SHA": SHA, "GITHUB_REPOSITORY": REPO, "GITHUB_RUN_ID": "9",
       "GITHUB_WORKFLOW_REF": f"{REPO}/.github/workflows/secret-scan.yml@refs/heads/main"}


def run(rid, head, conclusion="success", status="completed"):
    return {"id": rid, "head_sha": head, "status": status, "conclusion": conclusion}


class Gate(unittest.TestCase):
    def setUp(self):
        self.saved = (g.gh_api, g.tree_of, g.ensure_commit, g.run_really_passed)
        self.trees = {SHA: "T1", OLD: "T1"}
        self.runs = []
        self.jobs_ok = True
        self.asked = []
        g.gh_api = lambda path, **q: (self.asked.append((path, q)) or {"workflow_runs": self.runs})
        g.tree_of = lambda c: self.trees[c]
        g.ensure_commit = lambda sha, n: None
        g.run_really_passed = lambda repo, rid: self.jobs_ok

    def tearDown(self):
        g.gh_api, g.tree_of, g.ensure_commit, g.run_really_passed = self.saved

    def test_same_tree_skips(self):
        self.runs = [run(5, OLD)]
        ok, why = g.decide(dict(ENV))
        self.assertTrue(ok)
        self.assertIn("run 5", why)
        self.assertEqual(self.asked[0][0], f"repos/{REPO}/actions/workflows/secret-scan.yml/runs")

    def test_changed_tree_runs(self):
        self.trees[OLD] = "T2"
        self.runs = [run(5, OLD)]
        with self.assertRaises(g.Undecided):
            g.decide(dict(ENV))

    def test_failed_earlier_run_never_counts(self):
        for bad in ("failure", "cancelled", None):
            self.runs = [run(5, OLD, conclusion=bad)]
            with self.assertRaises(g.Undecided, msg=str(bad)):
                g.decide(dict(ENV))
        self.runs = [run(5, OLD, status="in_progress")]
        with self.assertRaises(g.Undecided):
            g.decide(dict(ENV))

    def test_run_with_no_passed_job_never_counts(self):
        self.runs = [run(5, OLD)]
        self.jobs_ok = False
        with self.assertRaises(g.Undecided):
            g.decide(dict(ENV))

    def test_own_run_is_ignored(self):
        self.runs = [run(9, OLD)]
        with self.assertRaises(g.Undecided):
            g.decide(dict(ENV))

    def test_doubt_runs_the_work(self):
        with self.assertRaises(g.Undecided):
            g.decide({})
        g.gh_api = lambda path, **q: (_ for _ in ()).throw(g.Undecided("gh down"))
        with self.assertRaises(g.Undecided):
            g.decide(dict(ENV))


if __name__ == "__main__":
    unittest.main()
