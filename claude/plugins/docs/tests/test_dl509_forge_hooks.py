"""DL509: the docs hooks ask the host through the neutral forge functions; a fake adapter with neutral
shapes gives what the gh output gave. pr_links.py runs no host command, so it has nothing to move."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import forge  # noqa: E402
import hook_post_tool_use as POST  # noqa: E402
import hook_session_start_artifacts as START  # noqa: E402


class Prs:
    def __init__(self, rows=None, error=None):
        self.rows, self.error, self.seen = rows, error, None

    def prs_all(self, limit, **options):
        self.seen = (limit, options)
        if self.error:
            raise self.error
        return self.rows


class SessionStart(unittest.TestCase):
    def test_neutral_rows_give_the_same_outcomes_as_gh_json(self):
        rows = [{"head_ref": "AB1-x", "state": "MERGED", "merged_at": "2026-12-01T00:00:00Z"},
                {"head_ref": "AB2-y", "state": "CLOSED", "merged_at": None},
                {"head_ref": "AB3-z", "state": "OPEN", "merged_at": None}]
        ad = Prs(rows)
        prs, why = START.list_pull_requests("/root", ad)
        self.assertIsNone(why)
        self.assertEqual(START.outcomes_by_task(prs), {"AB1": {"merged"}, "AB2": {"closed"}, "AB3": {"open"}})
        self.assertEqual(ad.seen[0], 200)
        self.assertEqual(ad.seen[1]["cwd"], "/root")
        self.assertEqual(ad.seen[1]["timeout"], START.GH_TIMEOUT)

    def test_reasons_for_a_skip_stay_the_same(self):
        cases = [(forge.ForgeError("x", 4), "gh is not signed in or failed (exit 4)"),
                 (forge.ForgeError("x", 0), "gh printed output that is not JSON"),
                 (OSError("none"), "gh is not installed or did not answer"),
                 (subprocess.TimeoutExpired("gh", 1), "gh is not installed or did not answer")]
        for err, why in cases:
            self.assertEqual(START.list_pull_requests("/r", Prs(error=err)), (None, why))


class Watched(unittest.TestCase):
    def test_run_head_of_a_fake_adapter_finds_the_task(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*a):
                return subprocess.run(["git", *a], cwd=d, capture_output=True, text=True, check=True).stdout.strip()
            git("init", "-q", "-b", "AB9-topic")
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x")
            sha = git("rev-parse", "HEAD")
            git("checkout", "-q", "-b", "other")
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "y")

            class Ad:
                def run_head(self, run_id, **options):
                    return {"head_branch": "AB9-topic", "head_sha": sha} if run_id == "77" else None
            self.assertEqual(POST.watched_task_id(d, "gh run watch", "77", Ad()), "AB9")
            self.assertIsNone(POST.watched_task_id(d, "gh run watch", "78", Ad()))


if __name__ == "__main__":
    unittest.main()
