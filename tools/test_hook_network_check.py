#!/usr/bin/env python3
"""Tests for tools/hook_network_check.py on a fake plugins tree. Run: python3 -I tools/test_hook_network_check.py"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hook_network_check as hn  # noqa: E402


def make(root: Path, hook_src: str, **modules: str) -> Path:
    p = root / "p"
    (p / "hooks").mkdir(parents=True)
    (p / "scripts").mkdir()
    cmd = 'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/hook.py"'
    (p / "hooks" / "hooks.json").write_text(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": cmd}]}]}}))
    (p / "scripts" / "hook.py").write_text(hook_src)
    for name, src in modules.items():
        (p / "scripts" / (name + ".py")).write_text(src)
    return p


def problems(hook_src, **modules):
    with tempfile.TemporaryDirectory() as d:
        return hn.scan_plugin(make(Path(d), hook_src, **modules))


class NetworkCheckTest(unittest.TestCase):
    def test_clean_hook(self):
        self.assertEqual(problems("import json, sys, subprocess\nsubprocess.run(['gh', 'pr', 'list'])\njson.load(sys.stdin)\n"), ([], []))

    def test_gh_is_allowed(self):
        self.assertEqual(problems("import subprocess\nsubprocess.run(['gh', 'api', 'repos/x/y'])\n")[0], [])

    def test_socket_import(self):
        bad, _ = problems("import socket\n")
        self.assertEqual(bad, ["p/scripts/hook.py:1: imports network module socket"])

    def test_urllib_request_import_forms(self):
        self.assertTrue(problems("import urllib.request\n")[0])
        self.assertTrue(problems("from urllib import request\n")[0])
        self.assertTrue(problems("from urllib.request import urlopen\n")[0])

    def test_urllib_parse_is_fine(self):
        self.assertEqual(problems("import urllib.parse\nfrom urllib.parse import quote\n")[0], [])

    def test_requests_import(self):
        self.assertTrue(problems("import requests\n")[0])

    def test_curl_in_argv(self):
        bad, _ = problems("import subprocess\nsubprocess.run(['curl', '-s', 'https://x'])\n")
        self.assertIn("runs network program curl", bad[0])

    def test_curl_in_shell_string(self):
        self.assertTrue(problems("import os\nos.system('curl https://x')\n")[0])

    def test_exe_suffix_and_path(self):
        self.assertTrue(problems("import subprocess\nsubprocess.run([r'C:\\\\tools\\\\wget.exe', 'x'])\n")[0])

    def test_git_remote_commands(self):
        for sub in ("fetch", "pull", "push", "clone", "ls-remote"):
            self.assertTrue(problems("import subprocess\nsubprocess.run(['git', '%s', 'origin'])\n" % sub)[0], sub)
        self.assertTrue(problems("import subprocess\nsubprocess.run(['git', '-C', '.', 'fetch'])\n")[0])

    def test_local_git_is_fine(self):
        self.assertEqual(problems("import subprocess\nsubprocess.run(['git', 'status', '--short'])\nsubprocess.run(['git', 'log', '-1'])\n")[0], [])

    def test_git_argv_passed_to_a_helper(self):
        self.assertTrue(problems("def go(x): pass\ngo(['git', 'fetch', 'origin'])\n")[0])

    def test_urlopen_call(self):
        self.assertTrue(problems("def f(u):\n    import urllib.request as r\n    return r.urlopen(u)\n")[0])

    def test_imported_sibling_module_is_scanned(self):
        bad, _ = problems("import helper\n", helper="import socket\n")
        self.assertEqual(bad, ["p/scripts/helper.py:1: imports network module socket"])

    def test_module_not_imported_is_not_scanned(self):
        self.assertEqual(problems("import json\n", helper="import socket\n")[0], [])

    def test_network_ok_mark(self):
        bad, allowed = problems("import socket  # network-ok: local socket only\n")
        self.assertEqual(bad, [])
        self.assertEqual(len(allowed), 1)

    def test_network_ok_needs_a_reason(self):
        self.assertTrue(problems("import socket  # network-ok:\n")[0])

    def test_missing_hook_script(self):
        with tempfile.TemporaryDirectory() as d:
            p = make(Path(d), "pass\n")
            (p / "scripts" / "hook.py").unlink()
            self.assertIn("hook script is missing", hn.scan_plugin(p)[0][0])

    def test_baseline_lets_a_known_finding_pass_and_flags_a_new_one(self):
        known = ["p/scripts/hook.py:1: imports network module socket"]
        base = [{"file": "p/scripts/hook.py", "what": "imports network module socket"}]
        self.assertEqual(hn.apply_baseline(known, base), ([], []))
        new, stale = hn.apply_baseline(known + ["p/scripts/hook.py:9: calls urlopen"], base)
        self.assertEqual(new, ["p/scripts/hook.py:9: calls urlopen"])
        self.assertEqual(stale, [])

    def test_baseline_entry_that_no_longer_occurs_is_stale(self):
        base = [{"file": "p/scripts/hook.py", "what": "calls urlopen"}]
        self.assertEqual(hn.apply_baseline([], base), ([], ["p/scripts/hook.py: calls urlopen"]))

    def test_baseline_ignores_line_numbers(self):
        base = [{"file": "p/scripts/hook.py", "what": "calls urlopen"}]
        self.assertEqual(hn.apply_baseline(["p/scripts/hook.py:400: calls urlopen"], base), ([], []))

    def test_main_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "plugins"
            root.mkdir()
            make(root.parent, "import socket\n")
            (root.parent / "p").rename(root / "p")
            self.assertEqual(hn.main([str(root), "--baseline", str(Path(d) / "none.json")]), 1)
            base = Path(d) / "b.json"
            base.write_text(json.dumps({"allow": [{"file": "p/scripts/hook.py", "what": "imports network module socket"}]}))
            self.assertEqual(hn.main([str(root), "--baseline", str(base)]), 0)

    def test_shipped_plugins_pass_with_the_baseline(self):
        root = Path(__file__).resolve().parent.parent / "claude" / "plugins"
        self.assertEqual(hn.main([str(root)]), 0)


if __name__ == "__main__":
    unittest.main()
