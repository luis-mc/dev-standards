#!/usr/bin/env python3
"""Tests for scripts/ci_audit.py (DL588, DL589). Fixtures only: no network, no gh."""
import json
import re
import shutil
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
        sevs = [f["severity"] for f in self.rep["findings"]]
        self.assertEqual(sevs, sorted(sevs))
        self.assertEqual(sevs[0], "P0")  # unfiltered push, .only and the like first when nothing is measured


class Severity(unittest.TestCase):
    class M:
        def __init__(self, ref):
            self.ref = ref

        def reference_s(self, path=None):
            return self.ref

    def f(self, rule, seconds=None, critical=None, declared=None):
        return {"rule": rule, "seconds": seconds, "critical": critical, "declared_s": declared, "_wf": None}

    def test_share_of_critical_path(self):
        m = self.M(200.0)
        sev = lambda s, c=True: ca.severity(self.f("tool-compiled-in-ci", s, c), m)
        self.assertEqual([sev(60), sev(30), sev(10), sev(1)], ["P0", "P1", "P2", "P3"])
        self.assertEqual(sev(60, False), "P3")          # off the critical path: no wall-time gain

    def test_unmeasured_uses_fixed_value(self):
        self.assertEqual(ca.severity(self.f("only"), None), "P0")
        self.assertEqual(ca.severity(self.f("eslint-cache-metadata"), None), "P3")
        self.assertEqual(ca.severity(self.f("no-such-rule"), None), "P2")

    def test_double_compile_capped_at_p2(self):
        self.assertEqual(ca.severity(self.f("check-then-clippy", 150.0, True), self.M(200.0)), "P2")
        self.assertEqual(ca.severity(self.f("check-then-clippy", 1.0, True), self.M(200.0)), "P3")

    def test_declared_sleep_seconds(self):
        sev = lambda d: ca.severity(self.f("fixed-sleep", declared=d), None)
        self.assertEqual([sev(90), sev(6), sev(1)], ["P1", "P2", "P3"])


class FalsePositives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, cls.rep = run_main("--no-gh")

    def where(self, rule):
        return {f["where"].split(":")[0] for f in self.rep["findings"] if f["rule"] == rule}

    def test_strings_comments_regex_are_not_code(self):
        files = {f["where"].split(":")[0] for f in self.rep["findings"]}
        self.assertNotIn("tests/prose.spec.ts", files)
        self.assertNotIn("tests/wait.rs:4", {f["where"] for f in self.rep["findings"]})

    def test_fixture_folder_skipped_and_template_apart(self):
        files = {f["where"].split(":")[0] for f in self.rep["findings"]}
        self.assertNotIn("fixtures/c.spec.ts", files)
        self.assertGreaterEqual(self.rep["fixtures_skipped"], 1)
        self.assertFalse(any(f["where"].startswith("templates/") for f in self.rep["findings"]))
        ta = self.rep["templates_apart"]
        self.assertEqual(ta["by_rule"].get("only"), 1)
        self.assertEqual(ta["by_rule"].get("fixed-sleep"), 1)
        self.assertIn("Template or example folders", self.out)

    def test_networkidle_only_as_argument(self):
        self.assertEqual(self.where("networkidle"), {"tests/a.spec.ts"})

    def test_scrub(self):
        t = "a('x'); // c\nb = \"s\"; /* d */ e = `t`; f = /re\\(/; g = h / 2;"
        out = ca.scrub(t, ".js")
        self.assertEqual(len(out), len(t))
        for w in ("'x'", "// c", '"s"', "`t`", "/re"):
            self.assertNotIn(w, out)
        self.assertIn("h / 2", out)
        self.assertEqual(ca.scrub("let a: &'a str = 'c'; // x", ".rs"), "let a: &'a str = ' ';     ")
        py = ca.scrub("x = 1  # c\ny = '''a\nb'''", ".py")
        self.assertEqual(py.split("\n")[0].strip(), "x = 1")
        self.assertNotIn("a", py.split("y =")[1])
        self.assertEqual(ca.scrub("f('networkidle', 'x')", ".js", keep=("networkidle",)), "f('networkidle', ' ')")


class Sleeps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.rep = run_main("--no-gh")
        cls.f = {x["where"].split(":")[0]: x for x in cls.rep["findings"] if x["rule"] == "fixed-sleep"}

    def test_summed_seconds_per_language(self):
        want = {"tests/sleep.spec.ts": 2.5, "tests/wait.rs": 3.5, "tests/waits.py": 0.5, "tests/wait_test.go": 1.2,
                "tests/WaitTests.cs": 1.0}
        self.assertEqual({k: v["declared_s"] for k, v in self.f.items()}, want)
        self.assertIn("+1 with a computed time", self.f["tests/sleep.spec.ts"]["text"])

    def test_total_reported(self):
        self.assertEqual(self.rep["fixed_sleeps"], {"files": 5, "declared_s": 8.7, "allowed": 2})


class Platform(unittest.TestCase):
    def audit(self, extra):
        import contextlib
        import io
        tmp = Path(tempfile.mkdtemp()) / "r"
        shutil.copytree(REPO, tmp)
        for name, body in extra.items():
            (tmp / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp / name).write_text(body)
        out = Path(tempfile.mkdtemp()) / "o.json"
        with contextlib.redirect_stdout(io.StringIO()):
            ca.main(["--root", str(tmp), "--no-gh", "--json", str(out)])
        return rules(json.loads(out.read_text()))

    def test_branch_in_tests_and_tooling_does_not_silence(self):
        # the fixture has process.platform in a test file and in scripts/
        self.assertIn("os-matrix-no-platform-code", self.audit({}))

    def test_branch_in_product_code_silences(self):
        self.assertNotIn("os-matrix-no-platform-code", self.audit({"src/os.rs": "#[cfg(windows)]\nfn p() {}\n"}))

    def test_branch_in_a_string_or_comment_does_not_silence(self):
        body = "// cfg(windows)\nconst S: &str = \"cfg(unix)\";\n"
        self.assertIn("os-matrix-no-platform-code", self.audit({"src/os.rs": body}))


class Reports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, cls.rep = run_main("--no-gh", "--reports", str(FIX / "reports"))
        cls.r = cls.rep["reports"]

    def test_slowest_first_with_seconds(self):
        self.assertEqual([x["s"] for x in self.r["slowest"][:3]], [10.0, 4.5, 1.5])
        self.assertEqual(self.r["slowest"][0]["test"], "opens")
        self.assertEqual(self.r["tests"], 5)
        self.assertEqual(self.r["files_read"], 3)

    def test_unreadable_reported(self):
        self.assertTrue(any("bad.xml" in x for x in self.r["files_skipped"]))
        self.assertTrue(any("other.json" in x for x in self.r["files_skipped"]))

    def test_vitest_null_duration_skipped(self):
        self.assertEqual(sum(1 for x in self.r["slowest"] if x["file"].endswith("x.test.ts")), 1)

    def test_in_markdown_and_optional(self):
        self.assertIn("## Test reports: 5 tests", self.out)
        _, rep = run_main("--no-gh")
        self.assertNotIn("reports", rep)

    def test_missing_folder(self):
        _, rep = run_main("--no-gh", "--reports", str(FIX / "nope"))
        self.assertEqual(rep["reports"]["tests"], 0)


class Output(unittest.TestCase):
    def test_default_json_path_has_repo_name(self):
        p = ca.default_json("luis-mc/dev-standards", REPO)
        self.assertTrue(p.endswith("ci-audit-luis-mc-dev-standards.json"))
        self.assertTrue(ca.default_json(None, Path("/x/my repo")).endswith("ci-audit-my-repo.json"))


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

    def test_severity_then_seconds(self):
        fs = self.rep["findings"]
        keys = [(f["severity"], -(f["seconds"] if f["seconds"] is not None else f["declared_s"] or 0)) for f in fs]
        self.assertEqual(keys, sorted(keys))
        by = {f["rule"]: f for f in fs}
        self.assertEqual(by["push-and-pr-unfiltered"]["severity"], "P0")   # unmeasured and serious: above measured minor items
        self.assertLess(by["push-and-pr-unfiltered"]["rank"], by["tool-compiled-in-ci"]["rank"])

    def test_double_compile_is_never_p1(self):
        for f in self.rep["findings"]:
            if f["rule"] in ("check-then-clippy", "test-after-build-no-no-build", "build-flags-differ", "rustflags-differ"):
                self.assertIn(f["severity"], ("P2", "P3"))

    def test_parallel_calls_keep_output_deterministic(self):
        import random
        import time as _t
        base = fake_gh()

        def slow(path):
            _t.sleep(random.random() * 0.02)
            return base(path)
        _, a = run_main("--repo", "o/r", gh=slow)
        _, b = run_main("--repo", "o/r", gh=slow)
        self.assertEqual(a, b)
        self.assertEqual(a, self.rep)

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
