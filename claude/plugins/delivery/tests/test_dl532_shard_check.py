"""DL532: shard check blind pass (sharded_jobs, unparsed warning), D450 default 1.35, skipped runs, doctor warnings."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
DELIVERY = PLUGIN / "templates/shared/scripts/delivery"
sys.path.insert(0, str(PLUGIN / "scripts"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


M = load("ci_run_times", DELIVERY / "ci_run_times.py")
D = load("delivery_doctor_dl532", PLUGIN / "scripts/delivery_doctor.py")
NOW = datetime(2026, 10, 30, 10, 20, 0, tzinfo=timezone.utc)


def job(name, secs, conclusion="success"):
    end = "10:%02d:%02d" % (secs // 60, secs % 60)
    return {"name": name, "conclusion": conclusion, "created_at": "2026-10-30T10:00:00Z",
            "started_at": "2026-10-30T10:00:00Z", "completed_at": "2026-10-30T" + end + "Z"}


RUN = {"event": "push", "head_sha": "abcdef12", "run_started_at": "2026-10-30T10:00:00Z"}
LOOSE = [job("e2e shard 1", 600), job("e2e shard 2", 300), job("lint", 60)]


class Blind(unittest.TestCase):
    def test_loose_names_give_no_shards_but_are_reported(self):
        t = M.summarize(RUN, LOOSE, NOW)
        self.assertEqual(t["shards"], {})
        self.assertEqual(t["shardUnparsed"], {"e2e shard": ["e2e shard 1", "e2e shard 2"]})
        self.assertIn("::warning::", M.to_markdown(t))

    def test_matrix_value_only_names(self):
        t = M.summarize(RUN, [job("Go tests (race) 1", 100), job("Go tests (race) 2", 100)], NOW)
        self.assertIn("Go tests (race)", t["shardUnparsed"])

    def test_sharded_jobs_pattern_groups_them(self):
        t = M.summarize(RUN, LOOSE, NOW, sharded_jobs=["e2e shard *"])
        self.assertEqual(t["shards"]["e2e shard *"]["ratio"], 1.33)
        self.assertEqual(t["shardUnparsed"], {})

    def test_configured_but_none_matched_warns(self):
        t = M.summarize(RUN, [job("lint", 60)], NOW, sharded_jobs=["e2e*"])
        self.assertIn("sharded_jobs", M.to_markdown(t))

    def test_k_of_n_still_works(self):
        t = M.summarize(RUN, [job("e2e (1/2)", 200), job("e2e (2/2)", 100)], NOW)
        self.assertEqual(t["shards"]["e2e"]["ratio"], 1.33)
        self.assertEqual(t["shardUnparsed"], {})


class Skipped(unittest.TestCase):
    def test_failed_or_cancelled_shard_skips(self):
        for c in ("failure", "cancelled"):
            t = M.summarize(RUN, [job("e2e (1/2)", 200, c), job("e2e (2/2)", 100)], NOW)
            self.assertIn("failed or cancelled", t["shardSkipped"])

    def test_rerun_and_narrowed_dispatch_skip(self):
        jobs = [job("e2e (1/2)", 200), job("e2e (2/2)", 100)]
        self.assertIn("rerun", M.summarize(dict(RUN, run_attempt=2), jobs, NOW)["shardSkipped"])
        self.assertIn("narrowed", M.summarize(RUN, jobs, NOW, narrowed=True)["shardSkipped"])
        self.assertIsNone(M.summarize(RUN, jobs, NOW)["shardSkipped"])

    def test_other_job_failing_does_not_skip(self):
        t = M.summarize(RUN, [job("e2e (1/2)", 200), job("e2e (2/2)", 100), job("lint", 5, "failure")], NOW)
        self.assertIsNone(t["shardSkipped"])


class Check(unittest.TestCase):
    def run_check(self, report, config=None, *args):
        with tempfile.TemporaryDirectory() as d:
            rep = Path(d, "r.json")
            rep.write_text(json.dumps(report), encoding="utf-8")
            cfg = Path(d, "c.json")
            if config is not None:
                cfg.write_text(json.dumps(config), encoding="utf-8")
            p = subprocess.run([sys.executable, "-I", str(DELIVERY / "shard_balance.py"), "check", "--report", str(rep),
                                "--config", str(cfg), *args], capture_output=True, text=True, timeout=60)
            return p.returncode, p.stdout

    def test_default_is_1_35(self):
        self.assertEqual(self.run_check({"shards": {"e": {"ratio": 1.3}}})[0], 0)
        self.assertEqual(self.run_check({"shards": {"e": {"ratio": 1.4}}})[0], 1)

    def test_skipped_prints_reason_and_passes(self):
        rc, out = self.run_check({"shards": {"e": {"ratio": 3.0}}, "shardSkipped": "shard failed or cancelled (e 1/2)"})
        self.assertEqual(rc, 0)
        self.assertIn("skipped: shard failed or cancelled", out)

    def test_unparsed_warns_not_silent(self):
        rc, out = self.run_check({"shards": {}, "shardUnparsed": {"e2e shard": ["e2e shard 1", "e2e shard 2"]}})
        self.assertEqual(rc, 0)
        self.assertIn("WARNING", out)
        self.assertIn("e2e shard", out)

    def test_configured_but_nothing_parsed_warns(self):
        rc, out = self.run_check({"shards": {}}, {"ci_report": {"sharded_jobs": ["e2e*"]}})
        self.assertEqual(rc, 0)
        self.assertIn("WARNING", out)

    def test_plain_empty_report_is_quiet(self):
        self.assertIn("no sharded job", self.run_check({"shards": {}})[1])

    def test_schema_has_sharded_jobs(self):
        schema = json.loads((PLUGIN / "references/config-schema.json").read_text(encoding="utf-8"))
        props = schema["properties"]["ci_report"]["properties"]
        self.assertEqual(props["sharded_jobs"]["type"], "array")
        self.assertEqual(props["shard_ratio_max"]["default"], 1.35)


WF = """name: ci
jobs:
  e2e:
    runs-on: x
    strategy:
      matrix:
        shard: [1, 2]
    steps: []
  unit:
    name: unit ${{ matrix.shard }}/${{ strategy.job-total }}
    strategy:
      matrix:
        shard: [1, 2]
  lint:
    runs-on: x
"""


class Doctor(unittest.TestCase):
    def test_shard_axis_without_kn_is_flagged(self):
        f = D.shard_name_findings(WF, "ci.yml", [])
        self.assertEqual(len(f), 1)
        self.assertIn("job e2e", f[0])

    def test_config_pattern_silences_it(self):
        self.assertEqual(D.shard_name_findings(WF, "ci.yml", ["e2e*"]), [])

    def test_check_warns_never_fails(self):
        with tempfile.TemporaryDirectory() as d:
            wf = Path(d, ".github/workflows")
            wf.mkdir(parents=True)
            (wf / "ci.yml").write_text(WF, encoding="utf-8")
            ok, detail, items = D.check_shard_names(d, {})
            self.assertTrue(ok)
            self.assertEqual(items[0]["status"], "warn")
            self.assertIsNone(D.check_shard_names(d, {"ci_report": {"sharded_jobs": ["e2e"]}}))

    def test_shape(self):
        good = {"wallSeconds": 1, "jobs": [], "shards": {"e": {"ratio": 1.1}}}
        self.assertIsNone(D.run_times_shape_problem(good))
        self.assertIn("missing", D.run_times_shape_problem({"jobs": []}))
        self.assertIn("ratio", D.run_times_shape_problem(dict(good, shards={"e": {}})))
        self.assertIn("object", D.run_times_shape_problem([1]))

    def test_shape_check_on_local_file(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "ci-run-times.json").write_text(json.dumps({"total": 5}), encoding="utf-8")
            ok, detail, items = D.check_run_times_shape(d, {})
            self.assertTrue(ok)
            self.assertEqual(items[0]["status"], "warn")
            Path(d, "ci-run-times.json").write_text(
                json.dumps({"wallSeconds": 1, "jobs": [], "shards": {}}), encoding="utf-8")
            self.assertIsNone(D.check_run_times_shape(d, {}))


if __name__ == "__main__":
    unittest.main()
