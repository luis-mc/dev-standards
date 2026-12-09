"""DL522: ci_output.py writes step outputs and summaries to the file the adapter's env names."""
import json
import shutil
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN = Path(__file__).resolve().parent.parent
SHARED = PLUGIN / "templates" / "shared" / "scripts" / "delivery"
RUST = PLUGIN / "templates" / "rust" / "scripts" / "delivery"
sys.path.insert(0, str(SHARED))
import ci_output as CO  # noqa: E402


def run(script, args, env):
    e = {k: v for k, v in os.environ.items() if k not in ("GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY")}
    e.update(env)
    return subprocess.run([sys.executable, str(script)] + args, env=e, capture_output=True, text=True)


class CiOutput(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_adapter_names_match_adapter_json(self):
        a = json.loads((PLUGIN / "adapters" / "github-actions" / "adapter.json").read_text(encoding="utf-8"))
        self.assertEqual(a["output_env"], CO.DEFAULT_OUTPUT_ENV)
        self.assertEqual(a["summary_env"], CO.DEFAULT_SUMMARY_ENV)

    def test_default_names_append(self):
        out, summ = self.d / "o", self.d / "s"
        with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": str(out), "GITHUB_STEP_SUMMARY": str(summ)}):
            self.assertTrue(CO.append_output("a=1\n"))
            self.assertTrue(CO.append_output("b=2\n"))
            self.assertTrue(CO.append_summary("| x |\n"))
        self.assertEqual(out.read_text(), "a=1\nb=2\n")
        self.assertEqual(summ.read_text(), "| x |\n")

    def test_other_adapter_env_names_honoured(self):
        out, summ = self.d / "o", self.d / "s"
        env = {"DELIVERY_OUTPUT_ENV": "OTHER_OUT", "DELIVERY_SUMMARY_ENV": "OTHER_SUM",
               "OTHER_OUT": str(out), "OTHER_SUM": str(summ)}
        with mock.patch.dict(os.environ, env):
            os.environ.pop("GITHUB_OUTPUT", None)
            self.assertTrue(CO.append_output("k=v\n"))
            self.assertTrue(CO.append_summary("hi\n"))
        self.assertEqual(out.read_text(), "k=v\n")
        self.assertEqual(summ.read_text(), "hi\n")

    def test_no_file_named(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GITHUB_OUTPUT", None)
            self.assertFalse(CO.append_output("a=1\n"))

    def test_script_writes_to_named_file(self):
        cmap = self.d / "map.json"
        cmap.write_text(json.dumps({"areas": {"code": ["src/**"]}, "docs": ["docs/**"], "all": [".github/**"]}))
        for env_name, extra in (("GITHUB_OUTPUT", {}), ("OTHER_OUT", {"DELIVERY_OUTPUT_ENV": "OTHER_OUT"})):
            out = self.d / ("out-" + env_name)
            env = dict(extra)
            env[env_name] = str(out)
            r = run(SHARED / "changed_areas.py", ["--map", str(cmap), "--github-output", "src/a.py"], env)
            self.assertEqual(r.returncode, 0, r.stderr)
            text = out.read_text(encoding="utf-8")
            self.assertIn("code=true", text)
            self.assertTrue(text.endswith("\n"))

    def test_rust_scope_missing_file_message_uses_env_name(self):
        for f in (RUST / "rust_scope.py", SHARED / "ci_output.py"):
            shutil.copy(f, self.d / f.name)
        r = run(self.d / "rust_scope.py", ["--event", "push", "--head-ref", "main", "--github-output"],
                {"DELIVERY_OUTPUT_ENV": "OTHER_OUT"})
        self.assertIn("OTHER_OUT is not set", r.stderr)


if __name__ == "__main__":
    unittest.main()
