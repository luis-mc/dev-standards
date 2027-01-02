#!/usr/bin/env python3
"""Tests for scripts/ci_audit.py (DL588). Fixtures only: no network, no gh."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import ci_audit as ca  # noqa: E402

FIX = HERE / "fixtures"
REPO = FIX / "repo"


def fake_gh(calls=None):
    def gh(path):
        if calls is not None:
            calls.append(path)
        if path.endswith("/jobs?per_page=100"):
            rid = re.search(r"runs/(\d+)/", path).group(1)
            return json.loads((FIX / "gh" / f"jobs_{rid}.json").read_text())
        if "event=pull_request" in path:
            f = "runs_pr"
        elif "event=push" in path:
            f = "runs_main"
        elif "actions/runs?" in path:
            f = "runs_all"
        elif "actions/caches" in path:
            f = "caches"
        else:
            f = "repo"
        return json.loads((FIX / "gh" / f"{f}.json").read_text())
    return gh


def run_main(*args, gh=None):
    out = Path(tempfile.mkdtemp()) / "o.json"
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        ca.main(["--root", str(REPO), "--json", str(out), *args], gh=gh)
    return buf.getvalue(), json.loads(out.read_text())


def rules(rep):
    return {f["rule"] for f in rep["findings"]}


class Yaml(unittest.TestCase):
    def test_workflow_parse_lines(self):
        wf = ca.Workflow("ci.yml", (REPO / ".github/workflows/ci.yml").read_text(),
                         ca.parse_yaml((REPO / ".github/workflows/ci.yml").read_text()))
        self.assertTrue(wf.ok)
        self.assertEqual(set(wf.triggers), {"push", "pull_request", "merge_group"})
        self.assertEqual(wf.trigger_ln["push"], 3)
        self.assertEqual([j["id"] for j in wf.jobs], ["lint", "test", "e2e"])
        self.assertEqual(wf.needs(wf.jobs[1]), ["lint"])
        cmds = [c for s in wf.jobs[0]["steps"] for c in ca.step_cmds(s)]
        self.assertIn((17, "cargo clippy --all-targets -- -D warnings"), cmds)

    def test_broken_file_is_not_fatal(self):
        self.assertFalse(ca.Workflow("b.yml", "", None).ok)


class FilesOnly(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, cls.rep = run_main("--no-gh")

    def test_no_gh_is_said(self):
        self.assertFalse(self.rep["gh_used"])
        self.assertEqual(self.rep["api_calls"], 0)
        self.assertTrue(any("--no-gh" in x for x in self.rep["not_collected"]))
        self.assertNotIn("measure", self.rep)

    def test_detections(self):
        want = {"push-and-pr-unfiltered", "merge-group-and-push", "no-concurrency", "os-matrix-no-platform-code",
                "shard-builds", "cache-frozen-key", "cache-whole-target", "eslint-cache-metadata", "serial-tests",
                "check-then-clippy", "rustflags-differ", "tool-compiled-in-ci", "all-browsers",
                "test-after-build-no-no-build", "build-flags-differ", "continue-on-error-test", "no-affected-only",
                "workers-1", "fully-parallel-off", "trace-video-all", "trace-retain-on-failure", "retries",
                "global-dom-environment", "networkidle", "test-in-loop", "ui-signin-per-test", "only",
                "skipped-tests", "sqlx-test-per-test-db"}
        self.assertEqual(want - rules(self.rep), set())

    def test_where_is_file_line(self):
        f = {x["rule"]: x for x in self.rep["findings"]}
        self.assertEqual(f["push-and-pr-unfiltered"]["where"], ".github/workflows/ci.yml:3")
        self.assertEqual(f["tool-compiled-in-ci"]["where"], ".github/workflows/ci.yml:14")
        self.assertEqual(f["only"]["where"], "tests/a.spec.ts:11")
        self.assertEqual(f["workers-1"]["where"], "playwright.config.ts:2")

    def test_unparsed_workflow_listed(self):
        self.assertIn(".github/workflows/bad.yml", self.rep["workflows_unparsed"])

    def test_markdown_bounded_and_deterministic(self):
        self.assertLessEqual(len(self.out.splitlines()), ca.MD_MAX_LINES + 3)
        out2, rep2 = run_main("--no-gh")
        self.assertEqual(rep2, self.rep)
        self.assertEqual(out2.replace(out2.split("JSON: ")[1], ""), self.out.replace(self.out.split("JSON: ")[1], ""))

    def test_ranking_numbers_and_sort(self):
        ranks = [f["rank"] for f in self.rep["findings"]]
        self.assertEqual(ranks, list(range(1, len(ranks) + 1)))
        prios = [f["prio"] for f in self.rep["findings"]]
        self.assertEqual(prios[0], 0)  # unfiltered push, .only and the like first when nothing is measured


class WithGh(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calls = []
        cls.out, cls.rep = run_main(gh=fake_gh(cls.calls), *["--repo", "o/r"])

    def test_measure_rows(self):
        ms = self.rep["measure"]
        pr = ms["pr"][0]
        self.assertEqual(pr["workflow"], "ci")
        self.assertEqual(pr["wall_s"], 200.0)       # 0 to 200 s
        self.assertEqual(pr["job_sum_s"], 60 + 100 + 40 + 20)
        self.assertEqual(pr["chain_jobs"], ["lint", "test", "e2e"])
        self.assertEqual(pr["chain_s"], 60 + 100 + 20)
        self.assertEqual(pr["queue_max_s"], 10.0)
        self.assertTrue(ms["failed_or_rerun"])      # kept apart
        self.assertEqual(ms["slowest_jobs"][0]["s"], 100.0)

    def test_measured_findings(self):
        f = {x["rule"]: x for x in self.rep["findings"]}
        self.assertEqual(f["run-duplicated-per-sha"]["seconds"], 300.0)
        self.assertIn("reruns", f)
        self.assertEqual(f["uneven-shards"]["seconds"], 30.0)  # 100 against mean 70
        self.assertIn("no-cache-saved-on-default", f)
        self.assertIn("cache-too-large", f)
        self.assertEqual(f["tool-compiled-in-ci"]["seconds"], 45.0)   # step time joined to file:line
        self.assertIs(f["tool-compiled-in-ci"]["critical"], True)
        sb = [x for x in self.rep["findings"] if x["rule"] == "shard-builds"]
        self.assertEqual(sorted(x["seconds"] or 0 for x in sb), [0, 40.0])  # dotnet build never ran in the sample

    def test_measured_seconds_rank_first(self):
        secs = [f["seconds"] for f in self.rep["findings"] if f["seconds"] is not None]
        self.assertEqual(secs, sorted(secs, reverse=True))
        first_none = next(i for i, f in enumerate(self.rep["findings"]) if f["seconds"] is None)
        self.assertTrue(all(f["seconds"] is None for f in self.rep["findings"][first_none:]))

    def test_call_cap_and_read_only(self):
        self.assertLessEqual(len(self.calls), 30)
        self.assertTrue(all(c.startswith("repos/o/r") for c in self.calls))
        calls = []
        _, rep = run_main("--max-calls", "3", "--repo", "o/r", gh=fake_gh(calls))
        self.assertEqual(len(calls), 3)
        self.assertTrue(any("call cap 3" in x for x in rep["not_collected"]))

    def test_gh_failure_falls_back_to_files(self):
        def bad(path):
            raise ca.GhError("HTTP 401 auth")
        calls = []
        out, rep = run_main("--repo", "o/r", gh=lambda p: (calls.append(p), bad(p)))
        self.assertEqual(len(calls), 1)             # stops after the first failure
        self.assertFalse(rep["gh_used"])
        self.assertTrue(any("HTTP 401" in x for x in rep["not_collected"]))
        self.assertIn("workers-1", rules(rep))      # file checks still ran
        self.assertNotIn("measure", rep)


if __name__ == "__main__":
    unittest.main(verbosity=1)
