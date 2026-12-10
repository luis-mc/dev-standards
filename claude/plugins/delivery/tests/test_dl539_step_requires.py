"""DL539: a gate step with `requires` runs its `fallback`, or skips with one line, when a tool is missing.

The TS template's lint and typecheck need turbo. Without it they run the repository's own
`pnpm run lint` / `pnpm run typecheck`, and without those scripts they skip (not fail).
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _helpers  # noqa: F401

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"
sys.path.insert(0, str(TEMPLATES / "shared" / "scripts" / "delivery"))
import delivery_common as dc  # noqa: E402

TS_GATE = TEMPLATES / "ts" / "scripts" / "delivery" / "gate.json"


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="dl539-"))
        self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "scripts" / "delivery").mkdir(parents=True)
        self.empty_path = self.root / "empty-bin"
        self.empty_path.mkdir()
        patcher = mock.patch.dict(os.environ, {"PATH": str(self.empty_path)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_gate(self, cfg):
        (self.root / "scripts" / "delivery" / "gate.json").write_text(json.dumps(cfg), encoding="utf-8")
        return dc.load_gate(self.root)

    def ts_gate(self):
        return self.write_gate(json.loads(TS_GATE.read_text(encoding="utf-8")))

    def ctx(self, cfg, changed=("packages/a",), widened=False):
        return dc.Context(root=self.root, cfg=cfg, base_ref="origin/main", base="b", head="h",
                          files=["packages/a/x.ts"], packages=["packages/a"], changed_dirs=list(changed),
                          affected_dirs=list(changed), widened=widened)

    def step(self, cfg, name):
        return next(s for s in cfg["steps"] if s["name"] == name)

    def scripts(self, **scripts):
        (self.root / "package.json").write_text(json.dumps({"name": "x", "scripts": scripts}), encoding="utf-8")

    def turbo(self):
        b = self.root / "node_modules" / ".bin"
        b.mkdir(parents=True, exist_ok=True)
        (b / "turbo").write_text("#!/bin/sh\n", encoding="utf-8")


class TsTemplate(Base):
    def test_lint_and_typecheck_declare_turbo_and_a_script_fallback(self):
        cfg = self.ts_gate()
        for name in ("lint", "typecheck"):
            st = self.step(cfg, name)
            self.assertEqual(st["requires"], ["turbo"])
            self.assertEqual(st["fallback"], {"run": "pnpm run %s" % name, "requires": ["script:%s" % name]})

    def test_turbo_present_runs_turbo(self):
        self.turbo()
        cfg = self.ts_gate()
        for name in ("lint", "typecheck"):
            go, cmd, why = dc.plan_step(self.step(cfg, name), self.ctx(cfg))
            self.assertTrue(go)
            self.assertEqual(cmd, 'pnpm turbo run %s --continue "--filter=...[b]"' % name)
            self.assertEqual(why, "package changed")

    def test_turbo_on_path_counts(self):
        (self.empty_path / "turbo").write_text("#!/bin/sh\n", encoding="utf-8")
        (self.empty_path / "turbo").chmod(0o755)
        cfg = self.ts_gate()
        go, cmd, _ = dc.plan_step(self.step(cfg, "lint"), self.ctx(cfg))
        self.assertTrue(go)
        self.assertTrue(cmd.startswith("pnpm turbo run lint"))

    def test_no_turbo_runs_the_repos_own_script(self):
        self.scripts(lint="eslint .", typecheck="tsc --noEmit")
        cfg = self.ts_gate()
        for widened in (False, True):
            for name in ("lint", "typecheck"):
                go, cmd, why = dc.plan_step(self.step(cfg, name), self.ctx(cfg, widened=widened))
                self.assertTrue(go)
                self.assertEqual(cmd, "pnpm run %s" % name)
                self.assertIn("no turbo, so the fallback runs", why)

    def test_no_turbo_and_no_script_skips_with_one_line(self):
        self.scripts(test="vitest")
        cfg = self.ts_gate()
        go, cmd, why = dc.plan_step(self.step(cfg, "lint"), self.ctx(cfg))
        self.assertFalse(go)
        self.assertIsNone(cmd)
        self.assertEqual(why, 'no turbo or package.json script "lint" in this repository (step skipped, not failed)')
        self.assertTrue(why.startswith("no "))  # gate_verify accepts it for a required step
        self.assertNotIn("\n", why)

    def test_no_package_json_skips(self):
        cfg = self.ts_gate()
        go, _, why = dc.plan_step(self.step(cfg, "typecheck"), self.ctx(cfg))
        self.assertFalse(go)
        self.assertIn('package.json script "typecheck"', why)

    def test_scope_decides_first(self):
        cfg = self.ts_gate()
        go, _, why = dc.plan_step(self.step(cfg, "lint"), self.ctx(cfg, changed=()))
        self.assertFalse(go)
        self.assertEqual(why, "no package changed")

    def test_steps_without_requires_are_unchanged(self):
        cfg = self.ts_gate()
        go, cmd, _ = dc.plan_step(self.step(cfg, "secret-scan"), self.ctx(cfg))
        self.assertTrue(go)
        self.assertTrue(cmd.startswith("gitleaks git"))


class Validation(Base):
    def gate(self, **step):
        st = {"name": "lint", "scope": "always", "run": "x"}
        st.update(step)
        return {"schema": 1, "default_branch": "main", "packages": {"kind": "pnpm-workspace"}, "steps": [st]}

    def test_requires_must_be_a_non_empty_list_of_strings(self):
        for bad in ([], "turbo", [""], [1]):
            with self.subTest(bad=bad), self.assertRaisesRegex(dc.DeliveryError, "'requires'"):
                self.write_gate(self.gate(requires=bad))

    def test_fallback_needs_run_and_step_requires(self):
        with self.assertRaisesRegex(dc.DeliveryError, "needs 'requires'"):
            self.write_gate(self.gate(fallback={"run": "y"}))
        with self.assertRaisesRegex(dc.DeliveryError, "'fallback' must be"):
            self.write_gate(self.gate(requires=["t"], fallback={"requires": ["t"]}))
        with self.assertRaisesRegex(dc.DeliveryError, "fallback.requires"):
            self.write_gate(self.gate(requires=["t"], fallback={"run": "y", "requires": []}))
        self.write_gate(self.gate(requires=["t"], fallback={"run": "y"}))

    def test_fallback_without_requires_always_runs(self):
        cfg = self.write_gate(self.gate(requires=["no-such-tool-dl539"], fallback={"run": "y"}))
        go, cmd, _ = dc.plan_step(cfg["steps"][0], self.ctx(cfg))
        self.assertTrue(go)
        self.assertEqual(cmd, "y")


if __name__ == "__main__":
    unittest.main()
