"""DL521: the docs post-tool hook matches host commands from commands.json (same cases as before)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import adapter_commands as AC  # noqa: E402
import hook_post_tool_use as POST  # noqa: E402


class Cases(unittest.TestCase):
    def setUp(self):
        POST.CMDS = AC.load()

    def tearDown(self):
        POST.CMDS = None

    def test_cases_from_the_json(self):
        table = [("gh pr create --draft", 0, [("Running", "gh pr create")]),
                 ("gh pr ready 3", 0, [("Waiting", "gh pr ready")]),
                 ("gh pr merge 3", 0, [(POST.MERGED, "gh pr merge")]),
                 ("gh pr merge 3 --auto", 0, []),
                 ("gh pr create", 1, []),
                 ("gh run watch 5", 0, [("Waiting", "gh run watch passed")]),
                 ("gh run watch 5", 1, [("Failed", "gh run watch failed")]),
                 ("gh pr view 3", 0, [])]
        for cmd, code, want in table:
            self.assertEqual(POST.classify(cmd, code), want, cmd)

    def test_watch_args(self):
        self.assertEqual(POST.watch_args("gh run watch 12345 --interval 60"), {"gh run watch": "12345"})

    def test_a_fake_adapter_is_matched_instead(self):
        fake = {"service": "forgejo", "programs": ["fj"], "pr_group": ["fj", "mr"], "pr_create": ["fj", "mr", "open"],
                "pr_ready": ["fj", "mr", "ready"], "pr_merge": ["fj", "mr", "land"],
                "run_watch": ["fj", "ci", "follow"]}
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "adapters", "forgejo"))
            os.makedirs(os.path.join(d, ".delivery"))
            Path(d, "adapters", "forgejo", "commands.json").write_text(json.dumps(fake), encoding="utf-8")
            Path(d, ".delivery", "config.json").write_text(json.dumps({"ci": {"service": "forgejo"}}), encoding="utf-8")
            old = os.environ.get("DELIVERY_ADAPTERS_DIR")
            os.environ["DELIVERY_ADAPTERS_DIR"] = os.path.join(d, "adapters")
            try:
                POST.load_cmds({"cwd": d})
                self.assertEqual(POST.classify("fj mr open", 0), [("Running", "gh pr create")])
                self.assertEqual(POST.classify("gh pr create", 0), [])
                self.assertEqual(POST.watch_args("fj ci follow 77"), {"gh run watch": "77"})
            finally:
                if old is None:
                    os.environ.pop("DELIVERY_ADAPTERS_DIR")
                else:
                    os.environ["DELIVERY_ADAPTERS_DIR"] = old
                AC._CACHE.clear()


if __name__ == "__main__":
    unittest.main()
