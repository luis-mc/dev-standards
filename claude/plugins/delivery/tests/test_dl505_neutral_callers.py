"""DL505: hook_stop, hooklib and delivery_ledger call the neutral forge operations. A fake host that
answers the way gh does gives the same result the callers gave before."""
import json
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

from _helpers import L, make_root  # noqa: F401  (puts scripts/ on sys.path)
import forge
import hook_stop as S
import hooklib as H

MERGE = "m" * 40
HEAD = "h" * 40


class HookStop(unittest.TestCase):
    def test_same_verdict_through_neutral_operations(self):
        def gh(argv, root):
            if argv[:2] == ["pr", "view"]:
                return {"mergeCommit": {"oid": MERGE}, "baseRefName": "main", "headRefOid": HEAD}
            if argv[0] == "api":
                return {"tree": "t1"}
            if argv[:2] == ["run", "list"]:
                return [{"databaseId": 7, "workflowName": "main", "status": "completed"}]
            if argv[:2] == ["run", "view"]:
                return {"jobs": [{"name": "Windows tests", "conclusion": "success"}]}
        root = make_root()
        t = {"id": "T-1", "release_no": 41, "pr": 399, "merged_at": "2026-10-16T22:00:00Z", "state": "merged"}
        out = S.check_one_ci_per_release(root, {"trains": [t]}, {"pr_proven_jobs": ["Windows tests"]}, gh=gh)
        self.assertEqual(len(out), 1)
        self.assertIn("main / Windows tests", out[0][1])


class Hooklib(unittest.TestCase):
    def test_forge_call_honours_delivery_gh(self):
        with tempfile.TemporaryDirectory() as d:
            fake = os.path.join(d, "gh.py")
            with open(fake, "w") as f:
                f.write("import json\nprint(json.dumps({'number': 5, 'state': 'OPEN', 'headRefOid': 'abc',"
                        " 'headRefName': 'b', 'baseRefName': 'main', 'isDraft': False}))\n")
            with mock.patch.dict(os.environ, {"DELIVERY_GH": fake}):
                pr = H.forge_call(d, forge.pr_get, 5)
            self.assertEqual((pr["number"], pr["state"], pr["head_sha"], pr["draft"]), (5, "open", "abc", False))
            with mock.patch.dict(os.environ, {"DELIVERY_GH": os.path.join(d, "missing")}):
                self.assertIsNone(H.forge_call(d, forge.pr_get, 5))


class Ledger(unittest.TestCase):
    def test_smoke_and_pr_lookups_match_the_old_gh_answers(self):
        calls = []

        def run(argv, root, timeout=60):
            calls.append(argv)
            if argv[:3] == ["gh", "pr", "view"]:
                return 0, json.dumps({"mergeCommit": {"oid": MERGE}, "headRefName": "b", "headRefOid": HEAD,
                                      "state": "MERGED"})
            if argv[:3] == ["gh", "run", "list"]:
                return 0, json.dumps([{"databaseId": 2, "status": "completed", "conclusion": "success",
                                       "createdAt": "2026-10-20T02:00:00Z", "url": "https://x/runs/2"}])
            if argv[:3] == ["gh", "pr", "list"]:
                return 0, json.dumps([{"number": 3, "headRefOid": HEAD, "isDraft": True, "state": "OPEN"}])
            return 1, ""
        root = make_root()
        state, info = L.smoke_result(root, 42, {}, None, run)
        self.assertEqual((state, info["ref"]), ("pass", "https://x/runs/2"))
        self.assertEqual(L.open_prs_of(root, "b", run), [{"number": 3, "headRefOid": HEAD, "isDraft": True}])
        train = {"id": "T-1", "pr": 42, "branch": "b", "created_at": "2026-10-01T00:00:00Z"}
        self.assertEqual(L._stale_verdict(root, train, run, L.datetime.now(L.timezone.utc)), "merged-elsewhere")
        self.assertEqual(L._stale_verdict(root, dict(train, pr=None), run, L.datetime.now(L.timezone.utc)), "live")


if __name__ == "__main__":
    unittest.main()
