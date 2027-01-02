"""DL498: allow comment, hint text, write-time hook, gate wiring and the strict default of the test cost lint."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
DELIVERY = PLUGIN / "templates" / "shared" / "scripts" / "delivery"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


L = load("dl498_lint", DELIVERY / "test_cost_lint.py")
H = load("dl498_hook", PLUGIN / "scripts" / "hook_test_cost.py")

WAIT = "await page.waitForTimeout(500);\n"  # test-cost: allow fixture text for the lint, never run


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.root = Path(self.d.name).resolve()
        (self.root / ".delivery").mkdir()

    def tearDown(self):
        self.d.cleanup()

    def put(self, name, text):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def mode(self, lint):
        self.put(".delivery/config.json", json.dumps({"test_cost": {"lint": lint}}))

    def lint(self, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = L.main(["--root", str(self.root), *extra])
        return code, out.getvalue()


class AllowComment(Base):
    def test_allow_with_reason_same_line(self):
        self.put("a.spec.ts", "await page.waitForTimeout(500); // test-cost: allow animation has no signal\n")
        self.assertEqual(self.lint(), (0, ""))

    def test_allow_with_reason_line_above_hash_and_block(self):
        self.put("test_a.py", "# test-cost: allow clock drift test\ntime.sleep(1)\n")
        self.put("b.spec.ts", "/* test-cost: allow third party */\n" + WAIT)
        self.assertEqual(self.lint(), (0, ""))

    def test_allow_without_reason_is_tc0_and_not_exempt(self):
        self.put("a.spec.ts", "// test-cost: allow\n" + WAIT)
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("a.spec.ts:1: TC-0", out)
        self.assertIn("a.spec.ts:2: TC-2", out)

    def test_allow_block_comment_empty_reason_is_tc0(self):
        self.put("a.spec.ts", "/* test-cost: allow */\n" + WAIT)
        self.assertIn("TC-0", self.lint()[1])


class HintText(Base):
    def test_tc2_hint_names_the_replacement(self):
        self.put("a.spec.ts", WAIT)
        self.assertIn("wait on the page's ready signal or a condition, never on time or networkidle", self.lint()[1])  # test-cost: allow the test asserts the hint text, it does not wait

    def test_tc3_hints_name_the_key(self):
        self.put("vitest.config.ts", "export default {};\n")
        self.put(".github/workflows/ci.yml", "jobs:\n  unit:\n    runs-on: x\n    steps:\n      - run: go test ./...\n")
        out = self.lint()[1]
        self.assertIn("testTimeout", out)
        self.assertIn("-timeout 10m", out)
        self.assertIn("timeout-minutes: 15", out)


class Hook(Base):
    def run_hook(self, rel, tool="Write"):
        return H.respond({"tool_name": tool, "tool_input": {"file_path": str(self.root / rel)}})

    def test_hook_silent_when_clean(self):
        self.put("a.spec.ts", "test('a', () => {});\n")
        self.assertIsNone(self.run_hook("a.spec.ts"))

    def test_hook_silent_for_non_test_file(self):
        self.put("app.ts", WAIT)
        self.assertIsNone(self.run_hook("app.ts"))

    def test_hook_silent_when_off_or_other_tool(self):
        self.put("a.spec.ts", WAIT)
        self.mode("off")
        self.assertIsNone(self.run_hook("a.spec.ts"))
        self.mode("strict")
        self.assertIsNone(self.run_hook("a.spec.ts", tool="Read"))

    def test_hook_silent_on_error(self):
        self.assertIsNone(self.run_hook("missing.spec.ts"))

    def test_hook_returns_findings_as_context(self):
        self.put("a.spec.ts", WAIT)
        self.put("other.spec.ts", WAIT)
        out = self.run_hook("a.spec.ts")
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "PostToolUse")
        self.assertIn("a.spec.ts:1: TC-2", ctx)
        self.assertNotIn("other.spec.ts", ctx)

    def test_hook_warn_mode_also_reports(self):
        self.mode("warn")
        self.put("a.spec.ts", WAIT)
        self.assertIsNotNone(self.run_hook("a.spec.ts"))

    def test_hook_registered(self):
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PostToolUse"]
        self.assertTrue(any("hook_dispatch.py post_tool" in h["command"] for e in hooks for h in e["hooks"]))   # DL-145
        src = (PLUGIN / "scripts" / "hook_dispatch.py").read_text(encoding="utf-8")
        self.assertIn("('hook_test_cost', EDIT_TOOLS)", src)
        self.assertTrue(any("Write" in e["matcher"] and "Edit" in e["matcher"] for e in hooks))


class GateWiring(Base):
    @classmethod
    def gate(cls):
        import sys
        sys.path.insert(0, str(DELIVERY))
        try:
            return load("dl498_branch_gate", DELIVERY / "branch_gate.py")
        finally:
            sys.path.remove(str(DELIVERY))

    def test_gate_strict_fails(self):
        self.mode("strict")
        self.put("a.spec.ts", WAIT)
        lines, failed, budget = self.gate().test_cost_checks(self.root)
        self.assertTrue(failed)
        self.assertTrue(any("TC-2" in l for l in lines))

    def test_gate_warn_passes_but_prints(self):
        self.mode("warn")
        self.put("a.spec.ts", WAIT)
        lines, failed, budget = self.gate().test_cost_checks(self.root)
        self.assertFalse(failed)
        self.assertTrue(any("TC-2" in l for l in lines))

    def test_gate_default_is_strict(self):
        self.put("a.spec.ts", WAIT)
        self.assertTrue(self.gate().test_cost_checks(self.root)[1])

    def test_gate_budget_line_when_both_files(self):
        self.mode("warn")
        row = [{"file": "a.spec.ts", "title": "t", "duration_ms": 60000}]
        self.put("base.json", json.dumps(row))
        self.put("head.json", json.dumps(row + [{"file": "a.spec.ts", "title": "u", "duration_ms": 60000}]))
        self.put(".delivery/config.json", json.dumps({"test_cost": {"lint": "warn"},
                                                       "test_budget": {"base_file": "base.json", "head_file": "head.json"}}))
        _lines, _failed, budget = self.gate().test_cost_checks(self.root)
        self.assertIn("tests: 2 (+1)", budget)

    def test_gate_no_budget_without_files(self):
        self.mode("warn")
        self.assertEqual(self.gate().test_cost_checks(self.root)[2], "")


class Schema(unittest.TestCase):
    def test_lint_default_strict_and_budget_keys(self):
        schema = json.loads((PLUGIN / "references" / "config-schema.json").read_text(encoding="utf-8"))
        props = schema["properties"]
        self.assertEqual(props["test_cost"]["properties"]["lint"]["default"], "strict")
        self.assertEqual(props["test_cost"]["properties"]["lint"]["enum"], ["off", "warn", "strict"])
        for k in ("base_file", "head_file"):
            self.assertTrue(props["test_budget"]["properties"][k]["default"].startswith("test-results/"))  # DL516


if __name__ == "__main__":
    unittest.main()
