"""DL507: join.py, cleanup.py, delivery_log.py and ci_skip_check.py reach the pull request host only
through neutral forge functions. A fake adapter that returns neutral shapes gives the result the
host's own JSON gave before, and the new forge functions read the host's JSON into those shapes."""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _helpers  # noqa: F401

TEMPLATES = Path(__file__).resolve().parents[1] / "templates" / "shared" / "scripts" / "delivery"
sys.path.insert(0, str(TEMPLATES))
import forge  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name + "_dl507", TEMPLATES / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def done(out="", code=0, err=""):
    return subprocess.CompletedProcess([], code, out, err)


class Join(unittest.TestCase):
    def test_closes_the_task_pr_not_the_default_branch_one(self):
        join = load("join")
        prs = [{"number": 11, "base_ref": "integ"}, {"number": 21, "base_ref": "main"}]
        with mock.patch.object(forge, "pr_find", return_value=prs) as find, \
                mock.patch.object(forge, "pr_close_in") as close:
            out = join.close_task_prs(Path("."), ["A"], "main")
        self.assertEqual(out, [{"branch": "A", "pr": 11}])
        close.assert_called_once_with(11, cwd=Path("."), timeout=60)
        self.assertEqual(find.call_args.kwargs["head"], "A")

    def test_the_fetch_ref_comes_from_the_forge(self):
        self.assertEqual(forge.pr_head_ref("7"), "refs/pull/7/head")


class Cleanup(unittest.TestCase):
    def test_open_prs_and_close_through_neutral_shapes(self):
        cleanup = load("cleanup")
        listed = [{"number": 4, "state": "open", "head_ref": "t", "head_sha": "a", "base_ref": "integ"},
                  {"number": 5, "state": "merged", "head_ref": "t", "head_sha": "b", "base_ref": "integ"}]
        with mock.patch.object(forge, "available", return_value=True), \
                mock.patch.object(forge, "pr_find", return_value=listed) as find:
            self.assertEqual([p["number"] for p in cleanup.open_prs("o/r", base="integ")], [4])
            self.assertEqual(find.call_args.args, ("o/r", "open"))
            self.assertEqual(len(cleanup.pr_list("o/r", head="t")), 2)
        with mock.patch.object(forge, "available", return_value=True), \
                mock.patch.object(forge, "pr_close_in") as close:
            self.assertIsNone(cleanup.gh_close(4, True, "o/r"))
            self.assertEqual(close.call_args.kwargs["delete_branch"], True)
            close.side_effect = forge.ForgeError("gh pr failed (1): HTTP 403")
            self.assertIn("HTTP 403", cleanup.gh_close(4, False, None))

    def test_a_failed_read_is_a_gh_error(self):
        cleanup = load("cleanup")
        with mock.patch.object(forge, "available", return_value=True), \
                mock.patch.object(forge, "pr_find", side_effect=forge.ForgeError("boom")):
            with self.assertRaises(cleanup.GhError):
                cleanup.pr_list(None, head="t")
        with mock.patch.object(forge, "available", return_value=False):
            with self.assertRaises(cleanup.GhError):
                cleanup.pr_list(None, head="t")


class DeliveryLog(unittest.TestCase):
    def test_ci_times_from_neutral_runs(self):
        log = load("delivery_log")
        runs = [{"status": "completed", "updated_at": "2026-01-01T10:10:00Z",
                 "created_at": "2026-01-01T10:00:00Z", "started_at": "2026-01-01T10:02:00Z"}]
        with mock.patch.object(forge, "available", return_value=True), \
                mock.patch.object(forge, "runs_timed", return_value=runs):
            out = log.ci_of("o/r", "abc")
        self.assertEqual(out["ci_end"], "2026-01-01T10:10:00Z")
        self.assertEqual(out["ci_start"], "2026-01-01T10:02:00Z")
        self.assertEqual(out["queued_s"], 120)

    def test_existing_rows_from_the_neutral_train(self):
        log = load("delivery_log")
        train = {"merged_at": "t", "head_ref": "b", "merge_commit": "m"}
        with mock.patch.object(forge, "available", return_value=True), \
                mock.patch.object(forge, "pr_train", return_value=train):
            info, rows = log.existing_rows(Path("."), None, 3)
        self.assertEqual((info["merged_at"], info["head_branch"], info["merge_commit"], rows), ("t", "b", "m", []))

    def test_a_missing_program_warns_and_does_not_raise(self):
        log = load("delivery_log")
        with mock.patch.object(forge, "available", return_value=False):
            with self.assertRaises(log.GhFailure):
                log.forge_call(forge.pr_train, 3)


class CiSkipCheck(unittest.TestCase):
    def test_run_really_passed_from_neutral_conclusions(self):
        skip = load("ci_skip_check")
        with mock.patch.object(forge, "run_conclusions", return_value=["skipped", "success"]):
            self.assertTrue(skip.run_really_passed("o/r", 9))
        with mock.patch.object(forge, "run_conclusions", return_value=["success", "failure"]):
            self.assertFalse(skip.run_really_passed("o/r", 9))
        with mock.patch.object(forge, "run_conclusions", return_value=["skipped"]):
            self.assertFalse(skip.run_really_passed("o/r", 9))

    def test_a_host_failure_is_undecided(self):
        skip = load("ci_skip_check")
        with mock.patch.object(forge, "commit_pulls", side_effect=forge.ForgeError("x")):
            with self.assertRaises(skip.Undecided):
                skip.forge_call(forge.commit_pulls, "o/r", "a" * 40)


class ForgeReads(unittest.TestCase):
    """The new forge functions turn the host's JSON into neutral shapes with the arguments gh had."""

    def test_pr_find_shape_and_args(self):
        raw = [{"number": 3, "state": "OPEN", "headRefName": "h", "headRefOid": "s", "baseRefName": "b"}]
        with mock.patch.object(forge, "run", return_value=done(json.dumps(raw))) as run:
            out = forge.pr_find("o/r", "all", head="h")
        self.assertEqual((out[0]["state"], out[0]["head_ref"], out[0]["head_sha"], out[0]["base_ref"]),
                         ("open", "h", "s", "b"))
        args = run.call_args[0][0]
        self.assertEqual(args[:5], ["pr", "list", "--state", "all", "--limit"])
        self.assertEqual(args[-4:], ["--head", "h", "--repo", "o/r"])

    def test_pr_close_in_args(self):
        with mock.patch.object(forge, "run", return_value=done()) as run:
            forge.pr_close_in(8, "o/r", delete_branch=True)
        self.assertEqual(run.call_args[0][0], ["pr", "close", "8", "--delete-branch", "--repo", "o/r"])

    def test_pr_train_and_runs_timed(self):
        raw = {"number": 1, "headRefName": "h", "headRefOid": "s", "mergedAt": "m", "createdAt": "c",
               "mergeCommit": {"oid": "mc"}}
        with mock.patch.object(forge, "run", return_value=done(json.dumps(raw))):
            self.assertEqual(forge.pr_train(1)["merge_commit"], "mc")
        runs = [{"databaseId": 2, "workflowName": "ci", "status": "completed", "conclusion": "success",
                 "createdAt": "c", "startedAt": "s", "updatedAt": "u"}]
        with mock.patch.object(forge, "run", return_value=done(json.dumps(runs))) as run:
            out = forge.runs_timed(branch="b", limit=200)
        self.assertEqual((out[0]["id"], out[0]["started_at"], out[0]["updated_at"]), (2, "s", "u"))
        self.assertEqual(run.call_args[0][0][:4], ["run", "list", "--branch", "b"])

    def test_release_functions_and_rest_reads(self):
        with mock.patch.object(forge, "run", return_value=done(json.dumps({"tagName": "t", "body": None}))):
            self.assertEqual(forge.release_body("t"), {"tag": "t", "body": ""})
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(forge, "run", return_value=done()) as run:
            forge.release_write("t", Path(d) / "n.md", "o/r", create=True, title="Train #1", target="abc")
        args = run.call_args[0][0]
        self.assertEqual(args[:4], ["release", "create", "t", "--title"])
        self.assertEqual(args[-4:], ["--target", "abc", "--repo", "o/r"])
        jobs = {"jobs": [{"conclusion": "success"}, "x"]}
        with mock.patch.object(forge, "run", return_value=done(json.dumps(jobs))):
            self.assertEqual(forge.run_conclusions("o/r", 5), ["success"])
        runs = {"workflow_runs": [{"id": 1}, 7]}
        with mock.patch.object(forge, "run", return_value=done(json.dumps(runs))):
            self.assertEqual(forge.runs_of_head("o/r", "h"), [{"id": 1}])


if __name__ == "__main__":
    unittest.main()
