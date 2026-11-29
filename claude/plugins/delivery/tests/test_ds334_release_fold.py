"""DL-133 (D362): the watcher runs the release fold on the default branch after it merges.

Run:  python3 -I claude/plugins/delivery/tests/test_ds334_release_fold.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import delivery_watch as W  # noqa: E402
import delivery_config as C  # noqa: E402

TRAIN = {"id": "T1", "pr": 42, "release_no": 7}


class Sh:
    """A fake shell. `push` is the list of exit codes for each push; `status` the porcelain output of each status."""

    def __init__(self, push=(0,), status=(" M docs/a.md",), fail=()):
        self.push, self.status, self.fail, self.calls = list(push), list(status), fail, []

    def run(self, argv, cwd=None, timeout=120):
        self.calls.append(argv)
        line = " ".join(argv)
        if any(f in line for f in self.fail):
            return 1, "", "boom"
        if argv[:2] == ["git", "remote"] and "get-url" in argv:
            return 0, "https://example.invalid/repo.git\n", ""
        if argv[:2] == ["git", "symbolic-ref"]:
            return 0, "origin/main\n", ""
        if argv[:2] == ["git", "config"]:
            return 1, "", ""
        if argv[:3] == ["gh", "pr", "view"]:
            return 0, json.dumps({"mergeCommit": {"oid": "abc123"}}), ""
        if argv[:2] == ["git", "status"]:
            return 0, (self.status.pop(0) if self.status else ""), ""
        if argv[:2] == ["git", "push"]:
            return (self.push.pop(0) if self.push else 0), "", "rejected"
        return 0, "", ""

    def pushes(self):
        return [c for c in self.calls if c[:2] == ["git", "push"]]

    def commits(self):
        return [c for c in self.calls if "commit" in c and c[0] == "git"]

    def folds(self):
        return [c for c in self.calls if "fold.py" in " ".join(c)]


def watcher(cfg, sh):
    d = tempfile.mkdtemp(prefix="dl133-")
    (Path(d) / ".delivery").mkdir()
    w = W.Watcher(d, sh=sh)
    w.cfg = cfg
    led = {"events": [], "trains": [dict(TRAIN)]}
    w.led = led
    w.mut = lambda fn: fn(led)
    return w


ON = {"watcher": {"release_fold": True, "release_fold_commands": ["python3 fold.py --release {release}"]}}


def kinds(w):
    return [e.get("kind") for e in w.led["events"]]


class ReleaseFoldTests(unittest.TestCase):
    def test_fold_changes_are_committed_and_pushed(self):
        w = watcher(ON, Sh())
        self.assertEqual(w.release_fold(dict(TRAIN)), "pushed")
        self.assertEqual(w.sh.folds(), [["python3", "fold.py", "--release", "RELEASE-7"]])
        self.assertEqual(w.sh.pushes(), [["git", "push", "--quiet", "origin", "HEAD:refs/heads/main"]])
        self.assertIn("Release RELEASE-7: fold change notes", w.sh.commits()[0])
        self.assertTrue(all("--force" not in c and "-f" not in c for c in w.sh.pushes()))
        self.assertIn(["git", "checkout", "--quiet", "--force", "-B", "main", "abc123"], w.sh.calls)
        self.assertEqual(w.led["trains"][0]["fold"]["state"], "pushed")
        self.assertIn("fold.pushed", kinds(w))

    def test_nothing_to_fold_makes_no_commit(self):
        w = watcher(ON, Sh(status=("",)))
        self.assertEqual(w.release_fold(dict(TRAIN)), "none")
        self.assertEqual((w.sh.commits(), w.sh.pushes()), ([], []))

    def test_failing_fold_command_pushes_nothing(self):
        w = watcher(ON, Sh(fail=("fold.py",)))
        self.assertEqual(w.release_fold(dict(TRAIN)), "pending")
        self.assertEqual((w.sh.commits(), w.sh.pushes()), ([], []))
        self.assertEqual(w.led["trains"][0]["fold"]["state"], "pending")
        self.assertIn("fold.pending", kinds(w))

    def test_refused_push_is_retried_once_on_the_new_head(self):
        w = watcher(ON, Sh(push=(1, 0), status=("M a", "M a")))
        self.assertEqual(w.release_fold(dict(TRAIN)), "pushed")
        self.assertEqual(len(w.sh.pushes()), 2)
        self.assertEqual(len(w.sh.folds()), 2)
        self.assertIn(["git", "checkout", "--quiet", "--force", "-B", "main", "FETCH_HEAD"], w.sh.calls)
        self.assertIn("fold.retry", kinds(w))

    def test_second_refusal_stops_and_records(self):
        w = watcher(ON, Sh(push=(1, 1), status=("M a", "M a")))
        self.assertEqual(w.release_fold(dict(TRAIN)), "pending")
        self.assertEqual(len(w.sh.pushes()), 2)
        self.assertIn("push refused twice", w.led["trains"][0]["fold"]["detail"])

    def test_key_off_means_no_fold(self):
        for cfg in ({}, {"watcher": {"release_fold": False, "release_fold_commands": ["python3 fold.py"]}},
                    {"watcher": {"release_fold": "yes"}}):
            w = watcher(cfg, Sh())
            self.assertIsNone(w.release_fold(dict(TRAIN)))
            self.assertEqual(w.sh.calls, [])

    def test_default_command_needs_the_script(self):
        self.assertEqual(C.release_fold({}), {"on": False, "commands": None, "config": None})
        w = watcher({"watcher": {"release_fold": True}}, Sh())
        self.assertEqual(w.release_fold(dict(TRAIN)), "none")
        self.assertEqual(w.sh.pushes(), [])

    def test_merge_runs_fold_and_a_failure_does_not_block(self):
        w = watcher(dict(ON, cleanup_command="python cleanup.py"), Sh(fail=("fold.py",)))
        w._set_train = lambda t, s, ci=None: None
        w.current_head = lambda t: ("h1", None)
        w.merge_result_ok = lambda t, h: True
        pushed = []
        w.push_next = lambda exclude=None: pushed.append(exclude)
        self.assertTrue(w.maybe_merge(dict(TRAIN), "h1"))
        self.assertEqual(pushed, ["T1"])
        self.assertTrue(any("cleanup.py" in " ".join(c) for c in w.sh.calls))


class StopHookSaysPendingOnce(unittest.TestCase):
    def test_pending_fold_is_said_once_and_never_blocks(self):
        import delivery_ledger as L
        d = Path(tempfile.mkdtemp(prefix="dl133-stop-"))
        self.addCleanup(shutil.rmtree, d, True)
        (d / ".delivery").mkdir()
        (d / ".delivery" / "config.json").write_text("{}")
        L.update(d, lambda led: led["trains"].append(
            {"id": "T-1", "branch": "release/7", "release_no": 7, "pr": 41, "state": "cleaned",
             "merged_at": "2026-11-27T11:00:00+00:00", "cleaned_at": "2026-11-27T11:05:00+00:00",
             "smoke": {"state": "pass"}, "fold": {"state": "pending", "detail": "push refused twice"}}))

        def stop():
            env = dict(os.environ, DELIVERY_LOAD="10,10", DELIVERY_GH="false")
            p = subprocess.run([sys.executable, "-I", str(SCRIPTS / "hook_stop.py")], capture_output=True, env=env,
                               input=json.dumps({"cwd": str(d), "session_id": "s1"}).encode(), timeout=60)
            out = p.stdout.decode().strip()
            return json.loads(out) if out else {}

        first = stop()
        self.assertNotIn("decision", first)
        self.assertIn("DL-133 the release fold of RELEASE-7 is pending", first.get("systemMessage", ""))
        self.assertNotIn("DL-133", json.dumps(stop()))


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


@unittest.skipUnless(shutil.which("git"), "needs git")
class RealGitTests(unittest.TestCase):
    """A real clone and push: the fold commit lands on the origin's default branch, made on a branch of that name."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dl133-git-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.origin = self.tmp / "origin.git"
        git(self.tmp, "init", "--quiet", "--bare", "-b", "main", str(self.origin))
        self.repo = self.tmp / "repo"
        git(self.tmp, "clone", "--quiet", str(self.origin), str(self.repo))
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("commit.gpgsign", "false")):
            git(self.repo, "config", k, v)
        (self.repo / "note.md").write_text("a note\n", encoding="utf-8")
        (self.repo / ".delivery").mkdir()
        with open(self.repo / ".git" / "info" / "exclude", "a", encoding="utf-8") as fh:
            fh.write(".delivery/\n")
        (self.repo / "fold.py").write_text(
            "import os, subprocess\n"
            "b = subprocess.run(['git', 'branch', '--show-current'], capture_output=True, text=True).stdout\n"
            "open('branch.txt', 'w').write(b)\n"
            "os.path.exists('note.md') and os.remove('note.md')\n", encoding="utf-8")
        git(self.repo, "add", "note.md", "fold.py")
        git(self.repo, "commit", "--quiet", "-m", "merge")
        git(self.repo, "push", "--quiet", "origin", "main")
        git(self.repo, "remote", "set-head", "origin", "main")

    def test_fold_commit_is_pushed_to_main(self):
        w = W.Watcher(self.repo)
        w.cfg = {"watcher": {"release_fold": True, "release_fold_commands": ["%s fold.py" % sys.executable]}}
        w.gh_json = lambda args: None
        self.assertEqual(w.release_fold(dict(TRAIN)), "pushed")
        log = git(self.origin, "log", "--format=%s", "main")
        self.assertEqual(log.splitlines()[0], "Release RELEASE-7: fold change notes")
        self.assertEqual(git(self.origin, "show", "main:branch.txt").strip(), "main")
        self.assertEqual(git(self.repo, "status", "--porcelain"), "")     # the session's tree is untouched
        self.assertTrue((self.repo / "note.md").exists())
        w2 = W.Watcher(self.repo)
        w2.cfg, w2.gh_json = w.cfg, w.gh_json
        git(self.repo, "pull", "--quiet", "origin", "main")
        self.assertEqual(w2.release_fold(dict(TRAIN)), "none")


if __name__ == "__main__":
    unittest.main()
