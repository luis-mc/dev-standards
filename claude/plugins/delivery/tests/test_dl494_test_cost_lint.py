"""DL494: test_cost_lint.py finds expensive test patterns (TC-1 cross product, TC-2 waits, TC-3 no time limit)."""
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

DELIVERY = Path(__file__).resolve().parent.parent / "templates" / "shared" / "scripts" / "delivery"
spec = importlib.util.spec_from_file_location("test_cost_lint", DELIVERY / "test_cost_lint.py")
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

NESTED = """for (const a of [1, 2]) {
  for (const b of ['x', 'y']) {
    test(`case ${a}${b}`, async () => {});
  }
}
"""
ONE = """for (const a of [1, 2]) {
  test(`case ${a}`, async () => {});
}
"""


class LintTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.root = Path(self.d.name)
        self.put(".delivery/config.json", json.dumps({"test_cost": {"lint": "warn"}}))  # DL498: the default is strict

    def tearDown(self):
        self.d.cleanup()

    def put(self, name, text):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def run_lint(self, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = L.main(["--root", str(self.root), *extra])
        return code, out.getvalue()

    def test_nested_loops_flagged(self):
        self.put("a.spec.ts", NESTED)
        code, out = self.run_lint()
        self.assertEqual(code, 0)
        self.assertIn("a.spec.ts:3: TC-1", out)

    def test_one_loop_not_flagged(self):
        self.put("a.spec.ts", ONE)
        self.assertEqual(self.run_lint(), (0, ""))

    def test_python_nested_loops_flagged(self):
        self.put("test_a.py", "for a in [1, 2]:\n    for b in range(3):\n        t.Run('x', f)\n")
        self.assertIn("TC-1", self.run_lint()[1])

    # test-cost: allow fixture text the TC-2 lint must flag, not run
    def test_sleep_and_networkidle_flagged(self):
        # test-cost: allow fixture text the TC-2 lint must flag, not run
        self.put("b.spec.ts", "await page.waitForTimeout(500);\nawait page.goto(u, {waitUntil: 'networkidle'});\n")
        # test-cost: allow fixture text the TC-2 lint must flag, not run
        self.put("c_test.go", "func TestX(t *testing.T) {\n\ttime.Sleep(time.Second)\n}\n")
        code, out = self.run_lint()
        self.assertEqual(code, 0)
        self.assertIn("b.spec.ts:1: TC-2", out)
        self.assertIn("b.spec.ts:2: TC-2", out)
        self.assertIn("c_test.go:2: TC-2", out)

    def test_clean_file_silent(self):
        self.put("ok.test.ts", "test('a', () => { expect(1).toBe(1); });\n")
        self.assertEqual(self.run_lint(), (0, ""))

    def test_strict_exit_code(self):
        self.put("a.spec.ts", NESTED)
        self.assertEqual(self.run_lint("--strict")[0], 1)
        self.put("a.spec.ts", ONE)
        self.assertEqual(self.run_lint("--strict")[0], 0)

    def test_config_strict_and_off(self):
        self.put("a.spec.ts", NESTED)
        cfg = self.put(".delivery/config.json", json.dumps({"test_cost": {"lint": "strict"}}))
        self.assertEqual(self.run_lint()[0], 1)
        cfg.write_text(json.dumps({"test_cost": {"lint": "off"}}), encoding="utf-8")
        self.assertEqual(self.run_lint(), (0, ""))

    def test_globs_from_config(self):
        self.put("e2e/x.cy.ts", NESTED)
        self.put(".delivery/config.json", json.dumps({"stack": {"e2e_spec_globs": ["e2e/**/*.cy.ts"]}}))
        self.assertIn("e2e/x.cy.ts:3: TC-1", self.run_lint()[1])

    def test_missing_limits_flagged(self):
        self.put(".github/workflows/ci.yml",
                 "jobs:\n  unit:\n    runs-on: x\n    steps:\n      - run: go test ./...\n"
                 "  lint:\n    runs-on: x\n    steps:\n      - run: echo hi\n")
        self.put("vitest.config.ts", "export default {};\n")
        code, out = self.run_lint()
        self.assertEqual(code, 0)
        self.assertIn("ci.yml:2: TC-3 job unit", out)
        self.assertIn("ci.yml:5: TC-3 go test without -timeout", out)
        self.assertIn("vitest.config.ts:1: TC-3", out)
        self.assertNotIn("job lint", out)

    def test_unreadable_file_skipped(self):
        p = self.root / "bad.spec.ts"
        p.write_bytes(b"\xff\xfe\x00bad")
        self.put("a.spec.ts", NESTED)
        code, out = self.run_lint()
        self.assertEqual(code, 0)
        self.assertIn("NOTE bad.spec.ts", out)
        self.assertIn("a.spec.ts:3: TC-1", out)


if __name__ == "__main__":
    unittest.main()
