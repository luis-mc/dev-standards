"""DL515, DL516, DL520: silent fallback and orphan upload lint, default budget line, removed-test WARN."""
import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

DELIVERY = Path(__file__).resolve().parent.parent / "templates" / "shared" / "scripts" / "delivery"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


L = load("dl515_lint", DELIVERY / "test_cost_lint.py")
B = load("dl515_budget", DELIVERY / "test_budget.py")

SILENT = """jobs:
  a:
    steps:
      - name: Restore
        run: |
          tar -xf cache.tgz || true
      - name: Marked
        run: |
          tar -xf cache.tgz || echo "::warning::delivery-cache: fallback"
      - name: Strict
        run: tar -xf cache.tgz || exit 1
      - name: Expr
        run: echo ${{ x && 'a' || 'b' }}
"""
UP = """jobs:
  a:
    steps:
      - uses: actions/upload-artifact@v4
        with:
          name: used
          path: x
      - uses: actions/upload-artifact@v4
        with:
          name: orphan
          path: y
  b:
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: used
"""
DIFF = """--- a/tests/test_a.py
+++ b/tests/test_a.py
@@ -1,6 +0,0 @@
-    def test_gone(self):
-        pass
-    def test_moved(self):
-        pass
-    def test_twinned(self):
-        pass
--- a/src/app.py
+++ b/src/app.py
@@ -1 +0,0 @@
-def test_not_a_test_file():
+++ b/tests/test_b.py
+    def test_moved(self):
"""


class Lint(unittest.TestCase):
    def test_fallback_and_orphan_in_one_load(self):
        f = L.check_fallbacks("w.yml", SILENT.splitlines())
        self.assertEqual(len(f), 1, f)
        self.assertIn("w.yml:6: TC-4", f[0])
        self.assertIn("delivery-cache: fallback", f[0])
        o = L.check_orphan_uploads({"w.yml": UP.splitlines()})
        self.assertEqual(len(o), 1, o)
        self.assertIn("orphan", o[0])
        self.assertIn("TC-5", o[0])

    def test_download_all_clears_orphans(self):
        txt = UP + "      - uses: actions/download-artifact@v4\n"
        self.assertEqual(L.check_orphan_uploads({"w.yml": txt.splitlines()}), [])

    def test_main_reports_and_allow_exempts(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / ".github" / "workflows").mkdir(parents=True)
            wf = root / ".github" / "workflows" / "w.yml"
            wf.write_text(SILENT + UP.replace("jobs:\n", ""), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = L.main(["--root", d])
            self.assertEqual(code, 1)
            self.assertIn("TC-4", out.getvalue())
            self.assertIn("TC-5", out.getvalue())
            wf.write_text(SILENT.replace("          tar -xf cache.tgz || true",
                                         "          # test-cost: allow the cache is optional\n          tar -xf cache.tgz || true"),
                          encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = L.main(["--root", d])
            self.assertEqual((code, out.getvalue()), (0, ""))


class Budget(unittest.TestCase):
    def test_removed_tests_and_warnings(self):
        rem = B.removed_tests(DIFF)
        self.assertEqual(rem, [("test_gone", "tests/test_a.py"), ("test_twinned", "tests/test_a.py")])
        w = B.dup_warnings(rem, "Dup-test: test_twinned = test_other")
        self.assertEqual(len(w), 1)
        self.assertIn("test_gone", w[0])
        self.assertTrue(w[0].startswith("WARN"))
        self.assertEqual(B.dup_warnings(rem, "Dup-test: test_gone = a\nDup-test: test_twinned = b"), [])

    def test_dup_check_exits_zero(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = B.main(["--dup-check", "HEAD"])
        self.assertEqual(code, 0)


class GateDefault(unittest.TestCase):
    def test_budget_line_without_config_keys_and_keys_override(self):
        sys.path.insert(0, str(DELIVERY))
        try:
            gate = load("dl515_gate", DELIVERY / "branch_gate.py")
        finally:
            sys.path.remove(str(DELIVERY))
        row = [{"file": "a.spec.ts", "title": "t", "duration_ms": 60000}]
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "test-results").mkdir()
            (root / ".delivery").mkdir()
            (root / ".delivery" / "config.json").write_text(json.dumps({"test_cost": {"lint": "warn"}}), encoding="utf-8")
            (root / "test-results" / "timings-main.json").write_text(json.dumps(row), encoding="utf-8")
            (root / "test-results" / "timings-head.json").write_text(json.dumps(row * 2), encoding="utf-8")
            self.assertIn("tests: 2 (+1)", gate.test_cost_checks(root)[2])
            (root / "b.json").write_text(json.dumps(row), encoding="utf-8")
            (root / ".delivery" / "config.json").write_text(json.dumps(
                {"test_cost": {"lint": "warn"}, "test_budget": {"base_file": "b.json", "head_file": "b.json"}}), encoding="utf-8")
            self.assertIn("tests: 1 (+0)", gate.test_cost_checks(root)[2])

    def test_schema_defaults(self):
        schema = json.loads((DELIVERY.parents[3] / "references" / "config-schema.json").read_text(encoding="utf-8"))
        tb = schema["properties"]["test_budget"]["properties"]
        self.assertEqual(tb["base_file"]["default"], "test-results/timings-main.json")
        self.assertEqual(tb["head_file"]["default"], "test-results/timings-head.json")


if __name__ == "__main__":
    unittest.main()
