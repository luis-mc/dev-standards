"""DL525: the shell-runner adapter, a host with no vendor (D391 stage 3 piece I).

Contract checks (every operation, neutral shapes, descriptor keys) and an end-to-end run of the
watcher's merge-on-green path on a temporary git repository, with DELIVERY_FORGE_BIN naming the
adapter program. Local files only: no network, no `gh`.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _helpers  # noqa: F401
import delivery_ledger as L
import delivery_watch as W
import forge
import forge_contract

PLUGIN = Path(__file__).resolve().parents[1]
ADAPTER = PLUGIN / "adapters" / "shell-runner"
sys.path.insert(0, str(ADAPTER))
import shell_runner as SR  # noqa: E402

PY = "python" if shutil.which("python") else "python3"


def git(cwd, *args):
    p = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0, "git %s: %s" % (" ".join(args), p.stderr)
    return p.stdout.strip()


def commit(cwd, name, text, message):
    Path(cwd, name).write_text(text, encoding="utf-8")
    git(cwd, "add", "--all")
    git(cwd, "commit", "-q", "-m", message)
    return git(cwd, "rev-parse", "HEAD")


class World:
    """A bare `origin`, a working clone of it, and an adapter store inside the clone."""

    def __init__(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dl525-"))
        self.origin = self.tmp / "origin.git"
        self.work = self.tmp / "work"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(self.origin))
        git(self.tmp, "clone", "-q", str(self.origin), str(self.work))
        git(self.work, "config", "user.name", "T")
        git(self.work, "config", "user.email", "t@example.invalid")
        git(self.work, "checkout", "-q", "-B", "main")
        commit(self.work, "README.md", "base\n", "base")
        git(self.work, "push", "-q", "origin", "main")
        self.store = self.work / ".delivery" / "shell-runner"
        self.bin = SR.make_launcher(self.tmp / "bin")

    def branch(self, name, filename="feature.txt"):
        git(self.work, "checkout", "-q", "-B", name, "main")
        sha = commit(self.work, filename, name + "\n", "work on " + name)
        git(self.work, "push", "-q", "origin", name)
        git(self.work, "checkout", "-q", "main")
        return sha

    def runner(self):
        return SR.ShellRunner(store=self.store, git_dir=self.origin, cwd=self.work)

    def env(self):
        return mock.patch.dict(os.environ, {"DELIVERY_FORGE_BIN": str(self.bin)})

    def close(self):
        shutil.rmtree(self.tmp, ignore_errors=True)


def put(path, data):
    SR._write(path, data)


class ContractChecks(unittest.TestCase):
    def setUp(self):
        self.w = World()
        self.addCleanup(self.w.close)
        self.sr = self.w.runner()

    def test_covers_every_operation(self):
        self.assertEqual(forge_contract.missing(self.sr), [])
        self.assertEqual(set(SR.OPERATIONS), set(forge_contract.CONTRACT))

    def test_an_adapter_missing_one_is_reported(self):
        class Partial:
            signed_in = staticmethod(lambda: True)
        self.assertIn("pr_get", forge_contract.missing(Partial()))

    def test_descriptor_has_the_same_keys_as_the_github_one(self):
        mine = json.loads((ADAPTER / "adapter.json").read_text(encoding="utf-8"))
        gh = json.loads((PLUGIN / "adapters" / "github-actions" / "adapter.json").read_text(encoding="utf-8"))
        self.assertEqual(set(mine), set(gh))
        self.assertEqual(mine["service"], "shell-runner")
        self.assertIn("{number}", mine["pr_ref"])

    def test_pull_request_shapes_and_lifecycle(self):
        sha = self.w.branch("feat-a")
        opened = self.sr.pr_open("feat-a", "main", "Title", "Body", True)
        self.assertEqual(opened["number"], 1)
        pr = self.sr.pr_get(1)
        self.assertEqual(set(pr), set(forge_contract.PR_FIELDS))
        self.assertEqual((pr["state"], pr["draft"], pr["head_sha"], pr["head_ref"], pr["base_ref"]),
                         ("open", True, sha, "feat-a", "main"))
        self.assertIsNone(pr["merge_state"])
        self.sr.pr_update(1, title="New", ready=True)
        self.assertFalse(self.sr.pr_get(1)["draft"])
        self.assertEqual([p["number"] for p in self.sr.pr_list("open", head="feat-a")], [1])
        self.assertEqual(self.sr.pr_list("open", head="other"), [])
        self.assertEqual(self.sr.pr_head_ref(1), "refs/shell-runner/pull/1/head")
        self.assertEqual(git(self.w.origin, "rev-parse", self.sr.pr_head_ref(1)), sha)
        self.assertEqual(self.sr.pr_behind(1), 0)
        self.sr.pr_close(1)
        self.assertEqual(self.sr.pr_get(1)["state"], "closed")

    def test_merge_checks_the_head_and_makes_a_merge_commit(self):
        sha = self.w.branch("feat-b")
        n = self.sr.pr_open("feat-b", "main", "T")["number"]
        self.assertEqual(self.sr.pr_merge(n, "0" * 40), "head_moved")
        self.assertEqual(self.sr.pr_get(n)["state"], "open")
        self.assertEqual(self.sr.pr_merge(n, sha), "merged")
        self.assertEqual(self.sr.pr_get(n)["state"], "merged")
        parents = git(self.w.origin, "log", "-1", "--format=%P", "main").split()
        self.assertEqual(len(parents), 2)
        self.assertIn(sha, parents)
        with self.assertRaises(SR.ForgeError):
            self.sr.pr_merge(n, sha)

    def test_a_conflicting_merge_is_an_error(self):
        self.w.branch("feat-c", "same.txt")
        git(self.w.work, "checkout", "-q", "main")
        commit(self.w.work, "same.txt", "other\n", "main side")
        git(self.w.work, "push", "-q", "origin", "main")
        n = self.sr.pr_open("feat-c", "main", "T")["number"]
        head = self.sr.pr_get(n)["head_sha"]
        self.assertEqual(self.sr.pr_behind(n), 1)
        with self.assertRaises(SR.ForgeError):
            self.sr.pr_merge(n, head)

    def test_update_branch_brings_in_the_base(self):
        self.w.branch("feat-d", "d.txt")
        commit(self.w.work, "later.txt", "x\n", "main moves")
        git(self.w.work, "push", "-q", "origin", "main")
        n = self.sr.pr_open("feat-d", "main", "T")["number"]
        head = self.sr.pr_get(n)["head_sha"]
        self.assertFalse(self.sr.pr_update_branch(n, "1" * 40))
        self.assertTrue(self.sr.pr_update_branch(n, head))
        self.assertEqual(self.sr.pr_behind(n), 0)

    def test_run_shapes_and_actions(self):
        put(self.w.store / "runs" / "5.json", {
            "id": 5, "name": "CI", "workflow": "CI", "event": "pull_request", "status": "completed",
            "conclusion": "failure", "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:05:00Z",
            "head_sha": "a" * 40, "jobs": [{"name": "build", "status": "completed", "conclusion": "failure",
                                            "started_at": "2026-01-01T00:00:01Z", "completed_at": "",
                                            "steps": [{"name": "Run", "status": "completed", "conclusion": "failure"}]}]})
        rows = self.sr.checks_for("a" * 40)
        self.assertEqual(set(rows[0]), set(forge_contract.CHECK_FIELDS))
        self.assertEqual(self.sr.checks_for("b" * 40), [])
        got = self.sr.run_get(5)
        self.assertEqual(set(got), set(forge_contract.CONTRACT["run_get"]))
        self.assertIsNone(got["jobs"][0]["completed_at"])
        self.sr.run_rerun(5, failed_only=True)
        self.assertEqual((self.sr.run_get(5)["status"], self.sr.run_get(5)["conclusion"]), ("queued", None))
        self.sr.run_cancel(5)
        self.assertEqual(self.sr.run_get(5)["conclusion"], "cancelled")
        new = self.sr.run_start("ci.json", "main")
        self.assertEqual(self.sr.run_get(new)["status"], "queued")
        with self.assertRaises(SR.ForgeError):
            self.sr.run_get(99)

    def test_artifacts_variables_quota_rules_releases(self):
        put(self.w.store / "artifacts" / "5.json", [{"id": 1, "name": "a", "size": 3, "expired": False,
                                                      "created_at": "2026-01-01T00:00:00Z"}])
        self.assertEqual(set(self.sr.artifacts_list(5)[0]), set(forge_contract.CONTRACT["artifacts_list"]))
        self.sr.artifacts_delete(1)
        self.assertEqual(self.sr.artifacts_list(5), [])
        self.assertIsNone(self.sr.variables_get("X"))
        self.sr.variables_set("X", 3)
        self.assertEqual(self.sr.variables_get("X"), "3")
        self.assertIsNone(self.sr.quota())
        put(self.w.store / "quota.json", {"remaining": 9, "limit": 10, "reset": 1})
        self.assertEqual(set(self.sr.quota()), set(forge_contract.CONTRACT["quota"]))
        self.assertIsNone(self.sr.rules_get("main"))
        put(self.w.store / "rules.json", {"main": ["CI"]})
        self.assertEqual(self.sr.rules_get("main"), {"required_checks": ["CI"]})
        self.assertIsNone(self.sr.release_view("v1"))
        self.sr.release_create("v1", "One", "notes", True)
        self.sr.release_edit("v1", title="Uno")
        view = self.sr.release_view("v1")
        self.assertEqual(set(view), set(forge_contract.CONTRACT["release_view"]))
        self.assertEqual((view["title"], view["draft"]), ("Uno", True))
        self.assertTrue(self.sr.signed_in())


class ThroughTheProgram(unittest.TestCase):
    """The delivery scripts start the forge program with gh-style arguments: forge.GitHubForge over
    the launcher gives the same neutral answers as the adapter object."""

    def setUp(self):
        self.w = World()
        self.addCleanup(self.w.close)
        self.sr = self.w.runner()
        patch = self.w.env()
        patch.start()
        self.addCleanup(patch.stop)
        os.environ["SHELL_RUNNER_DIR"] = str(self.w.store)
        self.addCleanup(os.environ.pop, "SHELL_RUNNER_DIR", None)
        self.cwd = mock.patch("os.getcwd", return_value=str(self.w.work))
        self.fg = forge.GitHubForge()

    def in_work(self, fn, *a, **kw):
        # the program starts in the clone, as the watcher does (cwd=root)
        old = os.getcwd()
        os.chdir(self.w.work)
        try:
            return fn(*a, **kw)
        finally:
            os.chdir(old)

    def test_forge_class_matches_the_adapter_object(self):
        sha = self.w.branch("feat-e")
        number = self.in_work(self.fg.pr_open, "feat-e", "main", "Title", "Body", True)["number"]
        mine = self.sr.pr_get(number)
        self.assertEqual(self.in_work(self.fg.pr_get, number), mine)
        self.assertEqual(self.in_work(self.fg.pr_list, "open", "feat-e"), [mine])
        self.assertEqual(mine["head_sha"], sha)
        self.in_work(self.fg.pr_update, number, None, None, True)
        self.assertFalse(self.sr.pr_get(number)["draft"])
        self.assertEqual(self.in_work(self.fg.pr_behind, number), 0)
        put(self.w.store / "runs" / "7.json", {"id": 7, "name": "CI", "workflow": "CI", "event": "pull_request",
                                               "status": "completed", "conclusion": "success",
                                               "created_at": "2026-01-01T00:00:00Z", "head_sha": sha, "jobs": []})
        self.assertEqual(self.in_work(self.fg.checks_for, sha), self.sr.checks_for(sha))
        # the host's `run view` fields give no title, as on GitHub: the name is the one difference
        self.assertEqual(self.in_work(self.fg.run_get, 7), dict(self.sr.run_get(7), name=None))
        self.in_work(self.fg.variables_set, "K", "v")
        self.assertEqual(self.in_work(self.fg.variables_get, "K"), "v")
        self.assertIsNone(self.in_work(self.fg.variables_get, "none"))
        self.assertEqual(self.in_work(self.fg.pr_merge, number, "0" * 40), "head_moved")
        self.assertEqual(self.in_work(self.fg.pr_merge, number, sha), "merged")
        self.assertEqual(self.sr.pr_get(number)["state"], "merged")
        self.assertEqual(self.in_work(self.fg.release_create, "v2", "Two", "n", False),
                         self.sr.release_view("v2")["url"])
        self.assertEqual(self.in_work(self.fg.release_view, "v2"), self.sr.release_view("v2"))

    def test_unserved_command_fails_with_a_message(self):
        p = subprocess.run([str(self.w.bin), "gist", "list"], cwd=str(self.w.work), capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn("not served", p.stderr)


FOLD = "import pathlib, sys\npathlib.Path('FOLDED.txt').write_text('folded ' + sys.argv[1] + '\\n')\n"


class WatcherMergeOnGreen(unittest.TestCase):
    """A PR file, a green run file; the watcher merges the pull request and folds on main."""

    def setUp(self):
        self.w = World()
        self.addCleanup(self.w.close)
        cfg = {"base": "main", "watcher": {"ci_workflows": ["ci.yml"], "release_fold": True,
                                           "release_fold_commands": ["%s fold.py {release}" % PY]}}
        (self.w.work / ".delivery").mkdir(exist_ok=True)
        (self.w.work / ".delivery" / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
        (self.w.work / ".gitignore").write_text(".delivery/\n", encoding="utf-8")
        commit(self.w.work, "fold.py", FOLD, "fold script")
        git(self.w.work, "push", "-q", "origin", "main")
        self.head = self.w.branch("T-int")
        patch = self.w.env()
        patch.start()
        self.addCleanup(patch.stop)
        sr = self.w.runner()
        self.pr = sr.pr_open("T-int", "main", "Release", "Train", False)["number"]

        def plant(led):
            t = L.new_train(led, "T-int", release_no=1)
            t["pr"], t["state"] = self.pr, "pushed"
        L.update(self.w.work, plant)

    def run_watcher(self):
        watcher = W.Watcher(self.w.work, out=lambda *a: None)
        watcher.pass_trains()
        return watcher

    def train(self):
        return L.load(self.w.work)["trains"][0]

    def test_green_run_merges_and_folds(self):
        put(self.w.store / "runs" / "1.json", {
            "id": 1, "name": "CI", "workflow": "CI", "workflow_file": "ci.yml", "event": "pull_request",
            "status": "completed", "conclusion": "success", "created_at": "2099-01-01T00:00:00Z",
            "updated_at": "2099-01-01T00:03:00Z", "head_sha": self.head, "head_branch": "T-int", "jobs": []})
        self.run_watcher()
        train = self.train()
        self.assertEqual(train["state"], "merged", L.load(self.w.work)["events"][-5:])
        self.assertEqual(SR.ShellRunner(store=self.w.store, git_dir=self.w.origin).pr_get(self.pr)["state"], "merged")
        log = git(self.w.origin, "log", "--format=%s", "main").splitlines()
        self.assertEqual(log[0], "Release RELEASE-1: fold change notes")
        self.assertIn("Merge pull request #%d from T-int" % self.pr, log[1])
        self.assertEqual(git(self.w.origin, "show", "main:FOLDED.txt"), "folded RELEASE-1")
        self.assertEqual(train["fold"]["state"], "pushed")

    def test_a_running_run_does_not_merge(self):
        put(self.w.store / "runs" / "1.json", {
            "id": 1, "name": "CI", "workflow": "CI", "workflow_file": "ci.yml", "event": "pull_request",
            "status": "in_progress", "conclusion": None, "created_at": "2099-01-01T00:00:00Z",
            "head_sha": self.head, "head_branch": "T-int", "jobs": []})
        before = git(self.w.origin, "rev-parse", "main")
        self.run_watcher()
        self.assertEqual(git(self.w.origin, "rev-parse", "main"), before)
        self.assertNotEqual(self.train()["state"], "merged")

    def test_a_red_run_goes_red_and_does_not_merge(self):
        put(self.w.store / "runs" / "1.json", {
            "id": 1, "name": "CI", "workflow": "CI", "workflow_file": "ci.yml", "event": "pull_request",
            "status": "completed", "conclusion": "failure", "created_at": "2099-01-01T00:00:00Z",
            "head_sha": self.head, "head_branch": "T-int", "jobs": []})
        before = git(self.w.origin, "rev-parse", "main")
        self.run_watcher()
        self.assertEqual(git(self.w.origin, "rev-parse", "main"), before)
        self.assertEqual(self.train()["state"], "red")

    def test_a_head_that_moved_after_green_is_not_merged(self):
        put(self.w.store / "runs" / "1.json", {
            "id": 1, "name": "CI", "workflow": "CI", "workflow_file": "ci.yml", "event": "pull_request",
            "status": "completed", "conclusion": "success", "created_at": "2099-01-01T00:00:00Z",
            "head_sha": "f" * 40, "head_branch": "T-int", "jobs": []})
        before = git(self.w.origin, "rev-parse", "main")
        self.run_watcher()                      # the only green run is for another commit
        self.assertEqual(git(self.w.origin, "rev-parse", "main"), before)
        self.assertNotEqual(self.train()["state"], "merged")


if __name__ == "__main__":
    unittest.main()
