"""DL495: test_budget.py (delta math, warn thresholds, PR line, strict cap, Playwright subset, missing file)."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
SCRIPT = REPO / "claude/plugins/delivery/templates/shared/scripts/delivery/test_budget.py"
SCHEMA = REPO / "claude/plugins/delivery/references/config-schema.json"

spec = importlib.util.spec_from_file_location("test_budget", SCRIPT)
TB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TB)


def rows(file, n, minutes_each):
    return [{"file": file, "title": "t%d" % i, "duration_ms": minutes_each * 60000} for i in range(n)]


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="tb-"))

    def write(self, name, data):
        p = self.d / name
        p.write_text(json.dumps(data), encoding="utf-8")
        return str(p)

    def run_cli(self, *args):
        r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)
        return r.returncode, r.stdout

    def cfg(self, **kw):
        return self.write("config.json", {"test_budget": kw})

    def test_delta_math_per_file(self):
        base = TB.sums(rows("a.spec.ts", 2, 1) + rows("b.spec.ts", 1, 2))
        head = TB.sums(rows("a.spec.ts", 5, 1) + rows("b.spec.ts", 1, 2))
        files, total, _ = TB.compare(base, head, dict(TB.DEFAULTS))
        a = [f for f in files if f["file"] == "a.spec.ts"][0]
        self.assertEqual((a["tests"], a["d_tests"]), (5, 3))
        self.assertAlmostEqual(a["d_min"], 3.0)
        self.assertEqual((total["tests"], total["d_tests"]), (6, 3))
        self.assertAlmostEqual(total["min"], 7.0)

    def test_warn_above_threshold(self):
        base = TB.sums(rows("a.spec.ts", 4, 1))
        head = TB.sums(rows("a.spec.ts", 8, 1))
        _, _, warns = TB.compare(base, head, dict(TB.DEFAULTS))
        self.assertEqual(len(warns), 1)
        self.assertIn("a.spec.ts", warns[0])

    def test_silent_below_threshold(self):
        # +10 percent, and +0.5 min: under both limits
        base = TB.sums(rows("a.spec.ts", 10, 1))
        head = TB.sums(rows("a.spec.ts", 11, 1))
        self.assertEqual(TB.compare(base, head, dict(TB.DEFAULTS))[2], [])
        # +50 percent but only +0.5 min: under the absolute minimum
        base = TB.sums(rows("b.spec.ts", 1, 1))
        head = TB.sums([{"file": "b.spec.ts", "title": "x", "duration_ms": 90000}])
        self.assertEqual(TB.compare(base, head, dict(TB.DEFAULTS))[2], [])

    def test_config_overrides_threshold(self):
        base = self.write("b.json", rows("a.spec.ts", 10, 1))
        head = self.write("h.json", rows("a.spec.ts", 12, 1))
        code, out = self.run_cli(base, head, "--config", self.cfg(warn_pct=10, min_delta_min=1))
        self.assertEqual(code, 0)
        self.assertIn("WARN", out)
        code, out = self.run_cli(base, head, "--config", self.cfg(warn_pct=50))
        self.assertNotIn("WARN", out)

    def test_pr_line_text(self):
        base = self.write("b.json", rows("a.spec.ts", 2, 1))
        head = self.write("h.json", rows("a.spec.ts", 3, 1))
        code, out = self.run_cli(base, head, "--pr-line", "--config", str(self.d / "none.json"))
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "tests: 3 (+1), test-min: 3.0 (+1.0) vs main")

    def test_strict_hard_cap(self):
        base = self.write("b.json", rows("a.spec.ts", 1, 1))
        head = self.write("h.json", rows("a.spec.ts", 12, 1))
        cfg = self.cfg(hard_cap_min=10)
        code, out = self.run_cli(base, head, "--config", cfg)
        self.assertEqual(code, 0)  # not strict
        code, out = self.run_cli(base, head, "--config", cfg, "--strict")
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out)
        code, _ = self.run_cli(base, head, "--config", cfg, "--strict", "--pr-body", "text\nTest-cost: new matrix, agreed")
        self.assertEqual(code, 0)
        code, _ = self.run_cli(base, head, "--config", cfg, "--strict", "--pr-body", "no such line")
        self.assertEqual(code, 1)

    def test_strict_without_cap_passes(self):
        base = self.write("b.json", rows("a.spec.ts", 1, 1))
        head = self.write("h.json", rows("a.spec.ts", 99, 1))
        code, _ = self.run_cli(base, head, "--config", str(self.d / "none.json"), "--strict")
        self.assertEqual(code, 0)

    def test_playwright_subset(self):
        report = {"suites": [{"file": "x.spec.ts", "suites": [{"specs": [
            {"title": "one", "file": "x.spec.ts", "tests": [{"results": [{"duration": 30000}, {"duration": 30000}]}]},
            {"title": "two", "file": "x.spec.ts", "tests": [{"results": [{"duration": 60000}]}]},
        ]}]}]}
        got = TB.sums(TB.parse(report))
        self.assertEqual(got["x.spec.ts"][0], 2)
        self.assertAlmostEqual(got["x.spec.ts"][1], 2.0)

    def test_missing_file_is_a_note(self):
        head = self.write("h.json", rows("a.spec.ts", 2, 1))
        code, out = self.run_cli(str(self.d / "missing.json"), head, "--config", str(self.d / "none.json"))
        self.assertEqual(code, 0)
        self.assertIn("note: cannot read", out)
        self.assertIn("tests: 2 (+2)", out)
        bad = self.d / "bad.json"
        bad.write_text("{not json")
        code, out = self.run_cli(str(bad), head)
        self.assertEqual(code, 0)

    def test_unmapped_guard(self):
        base = self.write("b.json", [])
        head = self.write("h.json", [])
        code, out = self.run_cli(base, head, "--unmapped-count", "5", "--unmapped-base", "3")
        self.assertEqual(code, 0)
        self.assertIn("unmapped", out)
        code, out = self.run_cli(base, head, "--unmapped-count", "3", "--unmapped-base", "3")
        self.assertNotIn("unmapped", out)

    def test_schema_declares_defaults(self):
        props = json.loads(SCHEMA.read_text(encoding="utf-8"))["properties"]["test_budget"]["properties"]
        for k, v in TB.DEFAULTS.items():
            self.assertEqual(props[k]["default"], v)


if __name__ == "__main__":
    unittest.main()
