"""DL480: join.py carries only a branch's own commits when it is built on a squash-merged PR head, and says that
a fresh pnpm worktree needs an install (or runs it when join_pnpm_install is true)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIR = HERE.parent / "templates" / "shared" / "scripts" / "delivery"
JOIN = DIR / "join.py"
sys.path.insert(0, str(DIR))
sys.dont_write_bytecode = True

ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
           GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout


def commit(w, files, msg):
    for name, text in files.items():
        (Path(w) / name).write_text(text)
    git(w, "add", ".")
    git(w, "commit", "-q", "-m", msg)


def setup(fetch_pr_head=True):
    """main; PR #7 head X changes app.py; main gets the squash of X; DL9-feat is built on X."""
    base = Path(tempfile.mkdtemp(prefix="dl480-")).resolve()
    git(base, "init", "-q", "--bare", "-b", "main", "origin.git")
    git(base, "clone", "-q", str(base / "origin.git"), "app1")
    w = base / "app1"
    commit(w, {"app.py": "x = 1\n"}, "first")
    git(w, "push", "-q", "origin", "HEAD:main")
    git(w, "checkout", "-q", "-b", "old-integration")
    commit(w, {"app.py": "x = 2\n"}, "old work")
    pr_head = git(w, "rev-parse", "HEAD").strip()
    git(w, "checkout", "-q", "-b", "DL9-feat")
    commit(w, {"app.py": "x = 4\n"}, "own work")
    git(w, "push", "-q", "origin", "DL9-feat")
    git(w, "checkout", "-q", "main")
    commit(w, {"app.py": "x = 2\n"}, "Release: squash of old work (#7)")
    git(w, "push", "-q", "origin", "main")
    if fetch_pr_head:
        git(base / "origin.git", "update-ref", "refs/pull/7/head", pr_head)
    return w, pr_head


def run_join(w, *extra):
    return subprocess.run([sys.executable, str(JOIN), "--into", "integ", "--create", "DL9-feat", "--no-gate", *extra],
                          cwd=w, env=ENV, capture_output=True, text=True)


class CarryTests(unittest.TestCase):
    def test_branch_on_merged_pr_head_carries_own_commits(self):
        w, _ = setup()
        p = run_join(w)  # exit 1 is the docs check of a bare test repo; the join itself is what counts
        self.assertIn(p.returncode, (0, 1), p.stderr + p.stdout)
        self.assertIn("built on the merged head of PR #7; carried its 1 own commit(s)", p.stdout)
        log = git(w, "log", "--format=%s", "integ")
        self.assertIn("own work", log)
        self.assertNotIn("old work", log.replace("squash of old work", ""))
        self.assertEqual((w / "app.py").read_text(), "x = 4\n")

    def test_branch_not_on_a_pr_head_merges_as_before(self):
        w, _ = setup(fetch_pr_head=False)
        p = run_join(w)
        self.assertEqual(p.returncode, 3, p.stderr + p.stdout)  # the old behaviour: a real conflict
        self.assertNotIn("merged head of PR", p.stdout)

    def test_helper_returns_none_when_no_pr_matches(self):
        import join
        w, _ = setup(fetch_pr_head=False)
        git(w, "fetch", "-q", "origin")
        self.assertIsNone(join.merged_pr_head(w, "origin", "origin/DL9-feat", "origin/main"))


class InstallNoteTests(unittest.TestCase):
    def make(self, lock=True, modules=False, allow=None):
        import json
        d = Path(tempfile.mkdtemp(prefix="dl480n-")).resolve()
        if lock:
            (d / "pnpm-lock.yaml").write_text("lockfileVersion: 9\n")
        if modules:
            (d / "node_modules").mkdir()
        if allow is not None:
            (d / ".delivery").mkdir()
            (d / ".delivery" / "config.json").write_text(json.dumps({"join_pnpm_install": allow}))
        return d

    def test_prints_need_by_default(self):
        import join
        line = join.install_note(self.make())
        self.assertIn("pnpm install --frozen-lockfile", line)
        self.assertIn("join_pnpm_install", line)

    def test_silent_without_lockfile_or_with_modules(self):
        import join
        self.assertIsNone(join.install_note(self.make(lock=False)))
        self.assertIsNone(join.install_note(self.make(modules=True)))

    def test_runs_install_only_when_key_true(self):
        import join
        from unittest import mock
        with mock.patch.object(join.shutil, "which", return_value="pnpm"), \
                mock.patch.object(join.subprocess, "run") as run:
            run.return_value.returncode = 0
            line = join.install_note(self.make(allow=True))
            self.assertEqual(run.call_args[0][0], ["pnpm", "install", "--frozen-lockfile"])
            self.assertIn("done", line)
            run.reset_mock()
            join.install_note(self.make(allow=False))
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
