"""DL513, DL514, DL517: gate time, cache fallback count, shard ratio, `shard_balance.py check`, missing timing artifact."""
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
SCHEMA = json.loads((PLUGIN / "references/config-schema.json").read_text(encoding="utf-8"))

spec = importlib.util.spec_from_file_location("ci_run_times", DELIVERY / "ci_run_times.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)

WF = """name: ci
jobs:
  lint:
    runs-on: x
  build:
    name: build
    needs: lint
  e2e-shard:
    needs: [lint, build]
  last:
    needs:
      - e2e-shard
      - build
"""


def job(name, start, end):
    return {"name": name, "conclusion": "success", "created_at": "2026-10-30T10:00:00Z",
            "started_at": f"2026-10-30T10:{start}Z", "completed_at": f"2026-10-30T10:{end}Z"}


JOBS = [job("lint", "00:00", "01:00"), job("build", "01:00", "03:00"), job("e2e-shard (1/3)", "03:00", "05:00"),
        job("e2e-shard (2/3)", "03:00", "04:00"), job("e2e-shard (3/3)", "03:00", "04:00"), job("last", "05:00", "05:30")]
RUN = {"event": "push", "head_sha": "abcdef12", "run_started_at": "2026-10-30T10:00:00Z"}
NOW = datetime(2026, 10, 30, 10, 6, 0, tzinfo=timezone.utc)


class CiReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.needs = M.parse_needs(WF)
        cls.t = M.summarize(RUN, JOBS, NOW, "all", 900, cls.needs, 2, ["ci-run-times"])

    def test_needs_are_read(self):
        self.assertEqual(self.needs["last"], ["e2e-shard", "build"])
        self.assertEqual(self.needs["e2e-shard"], ["lint", "build"])

    def test_gate_time_is_latest_needs_end(self):
        gate = {g["name"]: g["gateSeconds"] for g in self.t["gate"]}
        self.assertEqual(gate["last"], 300)
        self.assertEqual(gate["e2e-shard (1/3)"], 180)
        self.assertEqual(gate["build"], 60)

    def test_cache_fallback_count_and_marker(self):
        self.assertEqual(self.t["cacheFallbackCount"], 2)
        self.assertEqual(M.FALLBACK_MARKER, "delivery-cache: fallback")
        self.assertIn("Cache fallbacks (`delivery-cache: fallback`): 2", M.to_markdown(self.t))

    def test_shard_ratio(self):
        s = self.t["shards"]["e2e-shard"]
        self.assertEqual((s["shards"], s["maxSeconds"], s["ratio"]), (3, 120, 1.5))
        self.assertIn("max/mean 1.50", M.to_markdown(self.t))

    def test_missing_timing_artifact_warns_and_present_does_not(self):
        self.assertTrue(self.t["timingArtifact"]["missing"])
        self.assertIn("::warning::no timing artifact", M.to_markdown(self.t))
        ok = M.summarize(RUN, JOBS, NOW, "", 900, self.needs, 0, ["ci-timings-e2e"])
        self.assertFalse(ok["timingArtifact"]["missing"])
        self.assertNotIn("::warning::", M.to_markdown(ok))
        plain = M.summarize(RUN, [JOBS[0]], NOW, "", 900, self.needs, 0, [])
        self.assertFalse(plain["timingArtifact"]["expected"] or plain["timingArtifact"]["missing"])
        unknown = M.summarize(RUN, JOBS, NOW, "", 900, self.needs, None, None)
        self.assertFalse(unknown["timingArtifact"]["missing"])  # artifacts unreadable: no false warning


class Check(unittest.TestCase):
    def check(self, shards, *args, config=None):
        with tempfile.TemporaryDirectory() as d:
            rep = Path(d, "r.json")
            rep.write_text(json.dumps({"shards": shards}), encoding="utf-8")
            cfg = Path(d, "c.json")
            if config is not None:
                cfg.write_text(json.dumps(config), encoding="utf-8")
            p = subprocess.run([sys.executable, "-I", str(DELIVERY / "shard_balance.py"), "check", "--report", str(rep),
                                "--config", str(cfg), *args], capture_output=True, text=True, timeout=60)
            return p.returncode, p.stdout

    def test_default_threshold_is_strict(self):
        self.assertEqual(self.check({"e2e": {"ratio": 1.35}})[0], 0)
        rc, out = self.check({"e2e": {"ratio": 1.36}})
        self.assertEqual(rc, 1)
        self.assertIn("FAIL", out)

    def test_threshold_from_config_and_flag_and_empty_report(self):
        self.assertEqual(self.check({"e2e": {"ratio": 1.4}}, config={"ci_report": {"shard_ratio_max": 1.5}})[0], 0)
        self.assertEqual(self.check({"e2e": {"ratio": 1.4}}, "--threshold", "1.3")[0], 1)
        self.assertEqual(self.check({"e2e": {"ratio": 1.3}})[0], 0)  # D450: 1.25 < 1.3 <= 1.35
        self.assertEqual(self.check({})[0], 0)

    def test_schema_declares_default(self):
        key = SCHEMA["properties"]["ci_report"]["properties"]["shard_ratio_max"]
        self.assertEqual(key["default"], 1.35)


if __name__ == "__main__":
    unittest.main()
