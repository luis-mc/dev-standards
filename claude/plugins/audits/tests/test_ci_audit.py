#!/usr/bin/env python3
"""Tests for scripts/ci_audit.py (DL588, DL589, DL595). Fixtures only: no network, no gh."""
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


class FileCap(unittest.TestCase):
    def test_cap_hit_is_loud_and_counted(self):
        out, rep = run_main("--no-gh", "--max-files", "5")
        self.assertGreater(rep["files_over_cap"], 0)
        self.assertEqual(rep["files_read"], 5)
        self.assertIn("FILE CAP HIT", out.splitlines()[1])
        self.assertIn("--max-files", out)

    def test_no_cap_no_banner(self):
        out, rep = run_main("--no-gh")
        self.assertEqual(rep["files_over_cap"], 0)
        self.assertNotIn("FILE CAP HIT", out)


class Severity(unittest.TestCase):
    class M:
        def __init__(self, ref):
            self.ref = ref

        def reference_s(self, path=None, own_only=False):
            return self.ref

    def f(self, rule, seconds=None, critical=None, declared=None):
        return {"rule": rule, "seconds": seconds, "critical": critical, "declared_s": declared, "_wf": None}

    def test_share_of_critical_path(self):
        m = self.M(2000.0)
        sev = lambda s, c=True: ca.severity(self.f("tool-compiled-in-ci", s, c), m)
        self.assertEqual([sev(600), sev(300), sev(100), sev(10)], ["P0", "P1", "P2", "P3"])
        self.assertEqual(sev(600, False), "P3")         # off the critical path: no wall-time gain

    def test_time_saved_caps_the_severity(self):
        """DL626: a fixed-severity rule on a 9-second workflow is not P1; a single re-run is not P0."""
        class M:
            def reference_s(self, path=None, own_only=False):
                return 9.0 if path == "short.yml" else None
        f = dict(self.f("no-concurrency"), _wf="short.yml")
        self.assertEqual(ca.severity(f, M()), "P3")
        f = dict(self.f("no-concurrency"), _wf="long.yml")
        self.assertEqual(ca.severity(f, M()), "P1")            # unknown length: the fixed value stays
        self.assertEqual(ca.severity(dict(self.f("reruns", 1000.0), _count=1), self.M(1500.0)), "P2")
        self.assertEqual(ca.severity(dict(self.f("reruns", 1000.0), _count=3), self.M(1500.0)), "P0")
        self.assertEqual(ca.time_cap(29), "P3")
        self.assertEqual(ca.time_cap(119), "P2")
        self.assertEqual(ca.time_cap(299), "P1")
        self.assertIsNone(ca.time_cap(300))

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


class JobBuilds(unittest.TestCase):
    """DL595: build steps per job, build caches per job, shared keys."""
    WF = ".github/workflows/builds.yml"

    @classmethod
    def setUpClass(cls):
        _, cls.rep = run_main("--no-gh")
        cls.by = {}
        for f in cls.rep["findings"]:
            if f["where"].startswith(cls.WF):
                cls.by.setdefault(f["rule"], []).append(f)

    def test_unused_build_flagged_per_job(self):
        got = {re.search(r"in job (\S+):", f["text"]).group(1): f for f in self.by["build-unused"]}
        self.assertEqual(set(got), {"lint", "typecheck", "web-types", "node-e2e", "go-check"})
        self.assertEqual(got["lint"]["where"], self.WF + ":9")
        self.assertEqual(got["lint"]["check"], 5)

    def test_unused_build_decided_by_rule_only_for_lint_jobs_without_cache(self):
        got = {re.search(r"in job (\S+):", f["text"]).group(1): f["decision"] for f in self.by["build-unused"]}
        self.assertEqual(got["lint"], "rule")
        self.assertEqual(got["web-types"], "rule")
        self.assertEqual(got["typecheck"], "judgment")     # has a cache: the build may warm it
        self.assertEqual(got["node-e2e"], "judgment")      # a build-only step in a test job: a person decides

    def test_used_build_not_flagged(self):
        names = {re.search(r"in job (\S+):", f["text"]).group(1) for f in self.by["build-unused"]}
        self.assertNotIn("unit", names)      # cargo test after cargo build uses it
        self.assertNotIn("release", names)   # uploaded as an artifact

    def test_workspace_build_in_test_job(self):
        f = self.by["workspace-build-in-test-job"]
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["where"], self.WF + ":29")
        self.assertEqual(f[0]["decision"], "judgment")
        self.assertIn("not decided by rule", f[0]["text"])

    def test_workspace_build_by_rule_when_setup_builds_itself(self):
        import contextlib
        import io
        tmp = Path(tempfile.mkdtemp()) / "r"
        shutil.copytree(REPO, tmp)
        (tmp / "tests" / "cli.rs").write_text('fn t() { let p = env!("CARGO_BIN_EXE_app"); }\n')
        out = Path(tempfile.mkdtemp()) / "o.json"
        with contextlib.redirect_stdout(io.StringIO()):
            ca.main(["--root", str(tmp), "--no-gh", "--json", str(out)])
        f = [x for x in json.loads(out.read_text())["findings"] if x["rule"] == "workspace-build-in-test-job"]
        self.assertEqual(f[0]["decision"], "rule")
        self.assertIn("tests/cli.rs", f[0]["text"])

    def test_compile_job_without_cache_is_per_job(self):
        got = {re.search(r"job (\S+) compiles", f["text"]).group(1) for f in self.by["compile-job-no-cache"]}
        self.assertEqual(got, {"lint", "node-e2e", "go-check"})   # typecheck, unit, release restore a cache
        e2e = next(f for f in self.by["compile-job-no-cache"] if "node-e2e" in f["text"])
        self.assertIn("shared-key", e2e["text"])
        self.assertIn("another language", e2e["text"])
        self.assertIn("first run stays cold", e2e["text"])
        self.assertEqual(e2e["decision"], "rule")

    def test_the_ci_fixture_jobs_are_checked_one_by_one(self):
        # ci.yml: lint restores a cache of target; test and e2e compile and restore none
        ci = {re.search(r"job (\S+) compiles", f["text"]).group(1) for f in self.rep["findings"]
              if f["rule"] == "compile-job-no-cache" and f["where"].startswith(".github/workflows/ci.yml")}
        self.assertEqual(ci, {"test", "e2e"})

    def test_shared_key_advice(self):
        f = self.by["cache-key-not-shared"]
        self.assertEqual(len(f), 1)
        self.assertEqual(f[0]["decision"], "judgment")
        for j in ("unit-two", "integration", "shared"):
            self.assertIn(":" + j, f[0]["text"])
        self.assertNotIn(":release", f[0]["text"])
        self.assertIn("10 GB", f[0]["text"])

    def test_no_saving_is_stated_without_a_measure(self):
        for rule in ("build-unused", "workspace-build-in-test-job", "compile-job-no-cache", "cache-key-not-shared"):
            for f in self.by[rule]:
                self.assertIsNone(f["seconds"])
                self.assertFalse(re.search(r"\d+\s*(s|sec|seconds|min)\b", f["text"]), f["text"])

    def test_reusable_workflow_job_is_said_not_read(self):
        import contextlib
        import io
        tmp = Path(tempfile.mkdtemp()) / "r"
        shutil.copytree(REPO, tmp)
        (tmp / ".github/workflows/call.yml").write_text("name: call\non: workflow_dispatch\njobs:\n  c:\n    uses: ./.github/workflows/builds.yml\n")
        out = Path(tempfile.mkdtemp()) / "o.json"
        with contextlib.redirect_stdout(io.StringIO()):
            ca.main(["--root", str(tmp), "--no-gh", "--json", str(out)])
        self.assertTrue(any("calls a reusable workflow" in x for x in json.loads(out.read_text())["not_collected"]))

    def test_markdown_tags_judgment(self):
        out, _ = run_main("--no-gh")
        self.assertIn("[judgment]", out)
        self.assertIn("[rule]", out)


class LongStepsAndSkipped(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, cls.rep = run_main(gh=fake_gh(), *["--repo", "o/r"])

    def test_steps_over_60_s_per_job(self):
        ls = self.rep["long_steps"]
        self.assertEqual(ls["over_s"], 60.0)
        self.assertEqual(len(ls["jobs"]), 1)
        j = ls["jobs"][0]
        self.assertEqual((j["job"], j["steps"][0]["step"], j["steps"][0]["s"]), ("test", "Run cargo test --release --workspace", 70.0))
        self.assertEqual([x["step"] for x in j["steps"]], ["Run cargo test --release --workspace"])   # the 45 s and 40 s steps are under 60
        self.assertEqual(j["steps"][0]["also_in"], [{"workflow": ".github/workflows/ci.yml", "job": "e2e", "s": 20.0}])

    def test_long_step_in_markdown(self):
        self.assertIn("## Steps over 60 s per job", self.out)
        self.assertIn("70s test / Run cargo test --release --workspace; same step also in 1 job(s): e2e 20s", self.out)
        self.assertIn("needed, cached, duplicated", self.out)

    def test_no_long_steps_without_gh(self):
        _, rep = run_main("--no-gh")
        self.assertNotIn("long_steps", rep)

    def test_repeated_step_marked_across_jobs(self):
        m = ca.Measure(None, "o/r", 1, 0)
        m.step_times[("a.yml", "build", "Install")] = [90.0, 100.0]
        m.step_times[("a.yml", "test (1)", "Install")] = [70.0]
        m.step_times[("a.yml", "test (2)", "Install")] = [80.0]   # matrix children merge into one job
        m.step_times[("a.yml", "test (1)", "Set up job")] = [99.0]
        rows = ca.long_steps(m)
        self.assertEqual([(r["job"], r["steps"][0]["s"]) for r in rows], [("build", 95.0), ("test", 80.0)])
        self.assertEqual([a["job"] for a in rows[0]["steps"][0]["also_in"]], ["test"])
        self.assertNotIn("Set up job", [s["step"] for r in rows for s in r["steps"]])

    def test_all_skipped_runs_are_not_duplicates(self):
        f = {x["rule"] + ":" + x["where"]: x for x in self.rep["findings"]}
        gate = f["all-jobs-skipped-runs:workflow gate, e.g. run 303"]
        self.assertIn("2 run(s) had every job skipped", gate["text"])
        self.assertIn("not duplicates", gate["text"])
        self.assertEqual(gate["severity"], "P3")
        self.assertEqual(gate["decision"], "rule")
        dups = [x["where"] for x in self.rep["findings"] if x["rule"] == "run-duplicated-per-sha"]
        self.assertEqual(len(dups), 1)
        self.assertIn("workflow ci", dups[0])                  # labeled, gate: not duplicates
        self.assertIn("all-jobs-skipped-runs:workflow labeled, e.g. run 301", f)

    def test_duplicate_kept_when_no_run_was_all_skipped(self):
        # 302 ran a job; 301 was all skipped: one real run is left, so no duplicate
        self.assertFalse(any("labeled" in x["where"] for x in self.rep["findings"] if x["rule"] == "run-duplicated-per-sha"))

    def test_skipped_check_is_capped(self):
        calls = []
        _, rep = run_main("--repo", "o/r", "--max-calls", "7", gh=fake_gh(calls))
        self.assertLessEqual(len(calls), 7)
        self.assertTrue(any("not checked" in x or "call cap" in x for x in rep["not_collected"]))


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
        # fixed P0, but its workflow's run is 180 s on the critical path: a fix saves under 5 minutes (DL626)
        self.assertEqual(by["push-and-pr-unfiltered"]["severity"], "P1")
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


class BrowserInUnitTest(unittest.TestCase):
    """DL598: a unit test must not need a browser. Unit or e2e comes from the runner configs."""

    @classmethod
    def setUpClass(cls):
        out = Path(tempfile.mkdtemp()) / "o.json"
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            ca.main(["--root", str(FIX / "repo_browser_unit"), "--no-gh", "--json", str(out)])
        cls.rep = json.loads(out.read_text())
        cls.hits = {f["where"].split(":")[0]: f for f in cls.rep["findings"] if f["rule"] == "browser-in-unit-test"}

    def test_unit_files_with_a_browser_are_reported(self):
        self.assertEqual(set(self.hits), {"src/render.test.ts", "src/launch.test.ts", "src/pup.test.js"})
        self.assertEqual(self.hits["src/render.test.ts"]["where"], "src/render.test.ts:1")
        self.assertTrue(all(f["severity"] == "P1" and f["decision"] == "rule" for f in self.hits.values()))

    def test_import_forms(self):
        # `from 'playwright'`, `require('playwright-core')` and `from 'puppeteer'`
        self.assertEqual(self.hits["src/launch.test.ts"]["where"], "src/launch.test.ts:1")
        self.assertIn("src/pup.test.js", self.hits)

    def test_test_directory_of_the_browser_runner_is_not_reported(self):
        self.assertNotIn("browser/home.spec.ts", self.hits)

    def test_comment_and_string_are_not_a_use(self):
        self.assertNotIn("src/pure.test.ts", self.hits)

    def test_fix_text_never_says_install_a_browser(self):
        t = self.hits["src/render.test.ts"]["text"]
        self.assertIn("without one", t)
        self.assertIn("move it to e2e", t)
        self.assertIn("Do not install a browser in the unit job", t)

    def test_both_runners_pick_the_file_is_judgment_not_a_guess(self):
        f = [x for x in self.rep["findings"] if x["rule"] == "browser-test-runner-unclear"]
        self.assertEqual([x["where"] for x in f], ["packages/web/tests/both.spec.ts:1"])
        self.assertEqual(f[0]["decision"], "judgment")
        self.assertNotIn("packages/web/tests/both.spec.ts", self.hits)

    def test_file_no_runner_covers_is_listed_not_classed(self):
        self.assertNotIn("misc/free.test.ts", self.hits)
        self.assertTrue(any("match no unit or e2e runner config" in x for x in self.rep["not_collected"]))

    def test_glob_and_config_reading(self):
        self.assertTrue(ca._glob_rx("src/**/*.test.{ts,js}").search("src/a/b.test.js"))
        self.assertTrue(ca._glob_rx("src/**/*.test.{ts,js}").search("src/b.test.ts"))
        self.assertFalse(ca._glob_rx("src/**/*.test.{ts,js}").search("lib/b.test.ts"))
        r = ca._Runner("pw", "web/playwright.config.ts", "testDir: './e2e'")
        self.assertTrue(r.covers("web/e2e/a.spec.ts"))
        self.assertFalse(r.covers("web/src/a.spec.ts"))

    def test_existing_fixture_repo_gets_no_false_unit_finding(self):
        _, rep = run_main("--no-gh")
        self.assertNotIn("browser-in-unit-test", rules(rep))


if __name__ == "__main__":
    unittest.main(verbosity=1)
