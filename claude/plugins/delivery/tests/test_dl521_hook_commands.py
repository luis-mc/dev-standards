"""DL521: the hooks match host commands from adapters/<service>/commands.json, not from text in the code."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

PLUGINS = Path(__file__).resolve().parents[2]
SCRIPTS = PLUGINS / "delivery" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import adapter_commands as AC  # noqa: E402
import hook_post_tool as POST  # noqa: E402
import hook_pre_tool as PRE  # noqa: E402

JSON = PLUGINS / "delivery" / "adapters" / "github-actions" / "commands.json"
FAKE = {"service": "forgejo", "programs": ["fj"], "pr_group": ["fj", "mr"], "pr_create": ["fj", "mr", "open"],
        "pr_ready": ["fj", "mr", "ready"], "pr_merge": ["fj", "mr", "land"], "pr_edit": ["fj", "mr", "set"],
        "pr_checks": ["fj", "mr", "checks"], "run_watch": ["fj", "ci", "follow"], "run_cancel": ["fj", "ci", "stop"],
        "api": ["fj", "raw"], "cancel_api_re": "jobs/(\\d+)/stop\\b"}


def use(table):
    PRE.CMDS = table
    POST.CMDS = table


class Table(unittest.TestCase):
    def tearDown(self):
        use(None)

    def test_the_json_holds_every_command(self):
        data = json.loads(JSON.read_text(encoding="utf-8"))
        for key in AC.KEYS:
            self.assertIn(key, data)
        self.assertEqual(data["pr_merge"], ["gh", "pr", "merge"])
        self.assertEqual(data["run_watch"], ["gh", "run", "watch"])

    def test_pre_cases_come_from_the_json(self):
        use(AC.load())
        cases = [("gh pr merge 5", "pr_merge", True), ("GH PR MERGE 5", "pr_merge", True),
                 ("gh pr create --draft", "pr_create", True), ("gh pr edit 3", "pr_edit", True),
                 ("gh pr checks 3 --watch", "pr_checks", True), ("gh run watch 9", "run_watch", True),
                 ("gh run cancel 9", "run_cancel", True), ("gh api x", "api", True),
                 ("gh pr view 5", "pr_merge", False), ("git commit", "pr_create", False)]
        for cmd, key, want in cases:
            self.assertEqual(PRE.is_cmd(cmd.split(), key), want, cmd)

    def test_cancel_run_id(self):
        use(AC.load())
        self.assertEqual(PRE.cancel_run_id(["gh", "run", "cancel", "123"]), "123")
        self.assertIsNone(PRE.cancel_run_id(["gh", "run", "cancel"]))
        self.assertEqual(PRE.cancel_run_id(["gh", "api", "-X", "POST", "repos/o/r/actions/runs/77/cancel"]), "77")
        self.assertIsNone(PRE.cancel_run_id(["gh", "api", "repos/o/r/actions/runs/77"]))

    def test_post_cases(self):
        use(AC.load())
        self.assertTrue(POST._is_git_or_pr_write("gh", ["gh", "pr", "create"]))
        self.assertTrue(POST._is_git_or_pr_write("gh.exe", ["gh.exe", "pr", "merge", "3"]))
        self.assertFalse(POST._is_git_or_pr_write("gh", ["gh", "pr", "view"]))
        self.assertFalse(POST._is_git_or_pr_write("gh", ["gh", "run", "watch"]))

    def test_a_fake_adapter_with_other_words_is_matched_instead(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "forgejo"))
            Path(d, "forgejo", "commands.json").write_text(json.dumps(FAKE), encoding="utf-8")
            old = os.environ.get("DELIVERY_ADAPTERS_DIR")
            os.environ["DELIVERY_ADAPTERS_DIR"] = d
            try:
                table = AC.for_config({"ci": {"service": "forgejo"}})
                use(table)
                self.assertTrue(PRE.is_cmd(["fj", "mr", "land", "4"], "pr_merge"))
                self.assertFalse(PRE.is_cmd(["gh", "pr", "merge", "4"], "pr_merge"))
                self.assertTrue(PRE.is_cmd(["fj", "ci", "follow", "1"], "run_watch"))
                self.assertEqual(PRE.cancel_run_id(["fj", "ci", "stop", "8"]), "8")
                self.assertEqual(PRE.cancel_run_id(["fj", "raw", "x/jobs/5/stop"]), "5")
                self.assertTrue(POST._is_git_or_pr_write("fj", ["fj", "mr", "open"]))
                self.assertFalse(POST._is_git_or_pr_write("gh", ["gh", "pr", "create"]))
            finally:
                if old is None:
                    os.environ.pop("DELIVERY_ADAPTERS_DIR")
                else:
                    os.environ["DELIVERY_ADAPTERS_DIR"] = old
                AC._CACHE.clear()

    def test_unknown_service_falls_back_to_github_actions(self):
        self.assertEqual(AC.load("nope")["pr_merge"], ["gh", "pr", "merge"])
        self.assertEqual(AC.service_of({}), "github-actions")
        self.assertEqual(AC.service_of({"ci": {"service": "../x"}}), "github-actions")

    def test_config_names_the_service(self):
        self.assertEqual(AC.service_of({"ci": {"service": "forgejo"}}), "forgejo")


class Copies(unittest.TestCase):
    def test_the_docs_plugin_copies_are_equal(self):
        pairs = [("delivery/scripts/adapter_commands.py", "docs/scripts/adapter_commands.py"),
                 ("delivery/adapters/github-actions/commands.json", "docs/adapters/github-actions/commands.json")]
        for a, b in pairs:
            ta = (PLUGINS / a).read_bytes().replace(b"\r\n", b"\n")
            tb = (PLUGINS / b).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(ta, tb, "%s and %s differ; copy one over the other" % (a, b))


if __name__ == "__main__":
    unittest.main()
