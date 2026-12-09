"""DL510: the rest of the raw host calls of the watcher and the CI scripts are neutral forge functions.
Each function sends the arguments the raw call sent and returns neutral names."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import _helpers  # noqa: F401

TEMPLATES = Path(__file__).resolve().parents[1] / "templates" / "shared" / "scripts" / "delivery"
sys.path.insert(0, str(TEMPLATES))
import forge  # noqa: E402


def answer(out="", code=0, err=""):
    return subprocess.CompletedProcess([], code, out, err)


def seen(*answers):
    """Patch forge.run: records the arguments, answers in order (the last one repeats)."""
    calls, queue = [], list(answers)

    def fake(args, **options):
        calls.append((list(args), options))
        return queue.pop(0) if len(queue) > 1 else queue[0]
    return calls, mock.patch.object(forge, "run", side_effect=fake)


class Runs(unittest.TestCase):
    def test_runs_list_renames_and_keeps_host_values(self):
        raw = [{"databaseId": 5, "status": "completed", "conclusion": "", "headSha": "s", "headBranch": "b",
                "event": "push", "workflowName": "ci", "startedAt": "1", "updatedAt": "2", "createdAt": "0",
                "workflowDatabaseId": 9}, {"databaseId": 6}, 7]
        calls, patch = seen(answer(json.dumps(raw)))
        with patch:
            rows = forge.runs_list(commit="s", workflow="ci.yml", limit=50, workflow_ids=True, repo="o/r")
        args = calls[0][0]
        self.assertEqual(args[:7], ["run", "list", "--commit", "s", "--workflow", "ci.yml", "--limit"])
        self.assertEqual(args[-2:], ["--repo", "o/r"])
        self.assertIn("workflowDatabaseId", args[args.index("--json") + 1])
        self.assertEqual(rows[0], {"id": 5, "status": "completed", "conclusion": "", "head_sha": "s",
                                   "head_branch": "b", "event": "push", "workflow": "ci", "started_at": "1",
                                   "updated_at": "2", "created_at": "0", "workflow_id": 9})
        self.assertEqual(rows[1], {"id": 6})    # a key the host did not give stays absent

    def test_runs_list_filters_and_a_non_list_is_an_error(self):
        calls, patch = seen(answer("[]"))
        with patch:
            forge.runs_list(status="queued", limit=50)
            forge.runs_list(branch="b", workflow="w")
        self.assertNotIn("--commit", calls[0][0])
        self.assertEqual(calls[0][0][2:4], ["--status", "queued"])
        self.assertEqual(calls[1][0][2:6], ["--branch", "b", "--workflow", "w"])
        _, patch = seen(answer("{}"))
        with patch, self.assertRaises(forge.ForgeError):
            forge.runs_list(commit="s")

    def test_run_jobs_timed_head_and_log(self):
        jobs = {"jobs": [{"name": "j", "status": "completed", "conclusion": "failure", "startedAt": "1",
                          "completedAt": "2", "steps": [{"name": "s", "conclusion": "failure", "startedAt": "1",
                                                         "completedAt": "2"}]}, {"name": "k"}]}
        calls, patch = seen(answer(json.dumps(jobs)), answer(json.dumps({"headSha": "x", "headBranch": "b"})),
                            answer("log text"))
        with patch:
            got = forge.run_jobs_timed(7, repo="o/r")
            head = forge.run_head_of(7)
            text = forge.run_log_failed(7)
        self.assertEqual(calls[0][0], ["run", "view", "7", "--json", "jobs", "--repo", "o/r"])
        self.assertEqual(got[0]["started_at"], "1")
        self.assertEqual(got[0]["steps"][0], {"name": "s", "conclusion": "failure", "started_at": "1",
                                              "completed_at": "2"})
        self.assertEqual(got[1], {"name": "k"})
        self.assertEqual(head, {"head_sha": "x", "head_branch": "b"})
        self.assertEqual((calls[2][0], text), (["run", "view", "7", "--log-failed"], "log text"))

    def test_cancel_dispatch_and_workflows(self):
        calls, patch = seen(answer(""), answer(""), answer(json.dumps([{"name": "n", "path": "p", "id": 1}])))
        with patch:
            forge.run_cancel_in(7, "o/r", prog="x")
            forge.workflow_dispatch("w.yml", "main", {"sha": "s", "os": "linux"}, "o/r")
            rows = forge.workflows_list()
        self.assertEqual(calls[0][0], ["run", "cancel", "7", "--repo", "o/r"])
        self.assertEqual(calls[0][1]["prog"], "x")
        self.assertEqual(calls[1][0], ["workflow", "run", "w.yml", "--ref", "main", "-f", "sha=s", "-f", "os=linux",
                                       "--repo", "o/r"])
        self.assertEqual(rows, [{"name": "n", "path": "p"}])
        _, patch = seen(answer("", 1, "boom"))
        with patch, self.assertRaises(forge.ForgeError):
            forge.run_cancel_in(7)


class Pulls(unittest.TestCase):
    def test_merge_and_sync_report_the_host_text(self):
        calls, patch = seen(answer(""), answer("", 1, "head moved"), answer("", 1, "no"))
        with patch:
            self.assertEqual(forge.pr_merge_try(4, "h"), {"merged": True, "text": ""})
            self.assertEqual(forge.pr_merge_try(4, "h", "o/r"), {"merged": False, "text": "head moved"})
            self.assertEqual(forge.pr_sync_branch(4, "h"), {"ok": False, "text": "no"})
        self.assertEqual(calls[0][0], ["pr", "merge", "4", "--merge", "--match-head-commit", "h"])
        self.assertEqual(calls[1][0][-2:], ["--repo", "o/r"])
        self.assertEqual(calls[2][0], ["pr", "update-branch", "4", "--expected-head-sha", "h"])

    def test_create_facts_and_cloud(self):
        raw = [{"number": 3, "headRefName": "b", "headRefOid": "s", "isDraft": True, "state": "OPEN",
                "updatedAt": "u", "commits": [{"committedDate": "d"}]}]
        calls, patch = seen(answer("https://h/o/r/pull/12\n"), answer(json.dumps({"createdAt": "c", "isDraft": False})),
                            answer(json.dumps(raw)), answer("[]"))
        with patch:
            made = forge.pr_create_in("b", "main", "t", "body")
            facts = forge.pr_facts(12)
            cloud = forge.prs_cloud(head="b")
            forge.prs_cloud(search="head:claude/T-")
        self.assertEqual(made, {"number": 12, "url": "https://h/o/r/pull/12"})
        self.assertEqual(calls[0][0][:6], ["pr", "create", "--base", "main", "--head", "b"])
        self.assertEqual(facts, {"created_at": "c", "draft": False})
        self.assertEqual(cloud, [{"number": 3, "head_ref": "b", "head_sha": "s", "draft": True, "state": "open",
                                  "updated_at": "u", "commit_dates": ["d"]}])
        self.assertEqual(calls[2][0][:5], ["pr", "list", "--head", "b", "--state"])
        self.assertEqual(calls[3][0][:6], ["pr", "list", "--state", "all", "--search", "head:claude/T-"])


class Reads(unittest.TestCase):
    def test_commit_reads(self):
        calls, patch = seen(
            answer(json.dumps({"statuses": [{"id": 1, "context": "c", "state": "success", "x": 1}, 5]})),
            answer(json.dumps({"author": {"login": "A[bot]"}, "committer": {}})),
            answer(json.dumps({"sha": "ABC"})),
            answer(json.dumps([{"state": "open", "draft": False, "head": {"sha": "h"}}])),
            answer(json.dumps({"behind_by": 3})), answer("", 1), answer(json.dumps({"behind_by": True})))
        with patch:
            self.assertEqual(forge.commit_statuses("o/r", "s"), [{"id": 1, "context": "c", "state": "success"}])
            self.assertEqual(forge.commit_logins("o/r", "s"), ["a[bot]"])
            self.assertEqual(forge.commit_full_sha("o/r", "ab"), "abc")
            self.assertEqual(forge.commit_pr_states("o/r", "s"), [{"state": "open", "draft": False, "head_sha": "h"}])
            self.assertEqual(forge.compare_behind("o/r", "main", "h"), 3)
            self.assertIsNone(forge.compare_behind("o/r", "main", "h"))
            self.assertIsNone(forge.compare_behind("o/r", "main", "h"))
        self.assertEqual(calls[0][0], ["api", "repos/o/r/commits/s/status"])
        self.assertEqual(calls[4][0], ["api", "repos/o/r/compare/main...h"])

    def test_timeline_jobs_page_and_quota(self):
        calls, patch = seen(answer('"2026-01-01T00:00:00Z"\n"2026-01-02T00:00:00Z"\n'),
                            answer(json.dumps({"jobs": [{"id": 1, "labels": ["x"]}, 3]})),
                            answer(json.dumps({"resources": {"core": {"remaining": 9, "reset": 12}}})),
                            answer(json.dumps({"resources": {}})))
        with patch:
            self.assertEqual(forge.pr_ready_stamps("o/r", 4), ["2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z"])
            self.assertEqual(forge.run_jobs_page("o/r", 8), [{"id": 1, "labels": ["x"]}])
            self.assertEqual(forge.quota_core(), {"remaining": 9, "reset": 12.0})
            with self.assertRaises(forge.ForgeError):
                forge.quota_core()
        self.assertEqual(calls[0][0][:2], ["api", "repos/o/r/issues/4/timeline"])
        self.assertEqual(calls[1][0], ["api", "repos/o/r/actions/runs/8/jobs?per_page=100"])


if __name__ == "__main__":
    unittest.main()
