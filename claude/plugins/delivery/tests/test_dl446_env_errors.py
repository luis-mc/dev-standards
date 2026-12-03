"""DL446: fast_guards names a missing or old tool as ENVIRONMENT; the doctor compares agent_setup.sh pins with CI."""
import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "templates" / "shared" / "scripts" / "delivery"))
import delivery_common as dc  # noqa: E402
import fast_guards as F  # noqa: E402

from _helpers import make_root  # noqa: E402
import delivery_doctor as D  # noqa: E402

PY = '"%s" -c ' % sys.executable.replace("\\", "/")


class Detect(unittest.TestCase):
    def test_exit_127(self):
        self.assertEqual(F.environment_problem(127, "", "pnpm lint"), "pnpm")
        self.assertEqual(F.environment_problem(127, "sh: 1: pnpm: not found", "x"), "pnpm")

    def test_command_not_found_text(self):
        self.assertEqual(F.environment_problem(1, "bash: gitleaks: command not found", "gitleaks detect"), "gitleaks")

    def test_windows_text(self):
        out = "'golangci-lint' is not recognized as an internal or external command,"
        self.assertEqual(F.environment_problem(1, out, "golangci-lint run"), "golangci-lint")

    def test_old_go(self):
        self.assertEqual(F.environment_problem(3, "golangci-lint was built with go1.22", "golangci-lint run"),
                         "golangci-lint")
        self.assertEqual(F.environment_problem(1, "go: go.mod requires go >= 1.23 (running go 1.22)", "go vet ./..."),
                         "go")

    def test_code_failure_is_not_environment(self):
        self.assertIsNone(F.environment_problem(1, "Error: module not found\n2 tests failed", "pnpm test"))


class Report(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)

    def entry(self, name, code, text, command):
        (self.root / (name + ".log")).write_text(text)
        return {"name": name, "outcome": "fail", "seconds": 0.1, "command": command, "reason": "command failed",
                "exit_code": code, "log": name + ".log"}

    def steps(self, entries):
        ctx = SimpleNamespace(head="a" * 40, base="b" * 40, cfg={}, root=self.root)
        buf = io.StringIO()
        with mock.patch.object(dc, "execute_steps", return_value=(entries, False)), \
                mock.patch.object(F, "run_test_guardrails", return_value=True), contextlib.redirect_stdout(buf):
            code = F._run_steps(self.root, [], ctx, argparse.Namespace(timeout_minutes=1))
        return code, buf.getvalue()

    def test_exit_127_is_environment_and_fails(self):
        code, out = self.steps([self.entry("lint", 127, "", "golangci-lint run ./...")])
        self.assertNotEqual(code, 0)
        self.assertIn("ENVIRONMENT: golangci-lint is missing or too old", out)
        self.assertIn("FAIL lint", out)

    def test_old_go_is_environment_and_fails(self):
        code, out = self.steps([self.entry("lint", 3, "can't load config: built with go1.22", "golangci-lint run")])
        self.assertNotEqual(code, 0)
        self.assertIn("ENVIRONMENT: golangci-lint is missing or too old", out)

    def test_missing_secret_scanner_stays_an_error(self):
        code, out = self.steps([self.entry("secret-scan", 127, "bash: gitleaks: command not found", "gitleaks git .")])
        self.assertEqual(code, dc.EXIT_FAIL)
        self.assertIn("ENVIRONMENT: gitleaks is missing or too old", out)
        self.assertIn("agent_setup.sh", out)
        self.assertIn("cannot be skipped", out)

    def test_ordinary_failure_has_no_environment_line(self):
        code, out = self.steps([self.entry("test", 1, "1 failed", "pnpm test")])
        self.assertNotEqual(code, 0)
        self.assertNotIn("ENVIRONMENT", out)

    def test_always_on_guard_exit_127(self):
        g = {"name": "g", "command": PY + '"import sys; print(\'bash: buf: command not found\'); sys.exit(127)"',
             "inputs": ["**"]}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = F.run_always_on_guards(self.root, [g], SimpleNamespace(root=self.root, files=["a"]),
                                        argparse.Namespace(timeout_minutes=1))
        self.assertFalse(ok)
        self.assertIn("ENVIRONMENT: buf is missing or too old", buf.getvalue())


WF = """jobs:
  build:
    steps:
      - uses: actions/setup-node@v4
        with:
          node-version: '%s'
      - uses: pnpm/action-setup@v4
        with:
          version: 9
      - uses: actions/setup-go@v5
        with:
          go-version: ${{ env.GO }}
"""


class Pins(unittest.TestCase):
    def project(self, script=None, workflow=None, tools=None):
        root = make_root({})
        if script is not None:
            d = Path(root, "scripts", "delivery")
            d.mkdir(parents=True, exist_ok=True)
            (d / "agent_setup.sh").write_text(script)
            if tools is not None:
                (d / "tools.json").write_text(json.dumps(tools))
        if workflow is not None:
            w = Path(root, ".github", "workflows")
            w.mkdir(parents=True, exist_ok=True)
            (w / "ci.yml").write_text(workflow)
        return root

    def run_check(self, root):
        return D.check_agent_setup_pins(root, {})

    def test_matching_pins_pass(self):
        root = self.project("NODE_VERSION=22.11.0\nPNPM_VERSION=9.12.0\n", WF % "22")
        ok, detail, items = self.run_check(root)
        self.assertTrue(ok, detail)
        self.assertNotIn("WARN", detail)
        self.assertEqual([i["status"] for i in items], ["ok", "ok"])

    def test_mismatch_fails_with_both_sides(self):
        root = self.project('export NODE_VERSION="20"\nPNPM_VERSION=9\n', WF % "22")
        ok, detail, _ = self.run_check(root)
        self.assertFalse(ok)
        for part in ("node", "20", "22", "scripts/delivery/agent_setup.sh", ".github/workflows/ci.yml"):
            self.assertIn(part, detail)

    def test_one_side_only_warns(self):
        root = self.project("NODE_VERSION=22\nPNPM_VERSION=9\nGOLANGCI_LINT_VERSION=v1.61.0\n", WF % "22")
        ok, detail, items = self.run_check(root)
        self.assertTrue(ok)
        self.assertIn("WARN", detail)
        self.assertIn("golangci-lint", detail)
        self.assertIn("warn", [i["status"] for i in items])

    def test_gitleaks_from_tools_json(self):
        wf = "jobs:\n  s:\n    env:\n      GITLEAKS_VERSION: 8.18.0\n"
        root = self.project('v=$(read tools.json)\n', wf, tools={"gitleaks": {"version": "8.30.1"}})
        ok, detail, _ = self.run_check(root)
        self.assertFalse(ok)
        self.assertIn("8.30.1", detail)
        self.assertIn("scripts/delivery/tools.json", detail)

    def test_no_script_skips(self):
        self.assertIsNone(self.run_check(self.project(None, WF % "22")))
        rows = D.run_checks(self.project(None, WF % "22"))
        self.assertNotIn("agent-setup-pins", [r["check"] for r in rows])

    def test_no_workflow_skips(self):
        ok, detail, _ = self.run_check(self.project("NODE_VERSION=22\n", None))
        self.assertTrue(ok)
        self.assertIn("skipped", detail)

    def test_registered(self):
        self.assertIn("agent-setup-pins", dict(D.CHECKS))


if __name__ == "__main__":
    unittest.main()
