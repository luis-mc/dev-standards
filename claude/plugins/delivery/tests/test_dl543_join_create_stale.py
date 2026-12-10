"""DL543: join --into X --create starts a stale X (one that lacks the current default branch) from the default branch."""
import unittest

from test_dl225_join_peer_fixes import commit, git, join, repo


def stale_release(extra_commit=False):
    w = repo()
    git(w, "push", "-q", "origin", "main:refs/heads/RELEASE-9")   # X from the old main
    if extra_commit:
        git(w, "checkout", "-q", "-b", "RELEASE-9", "origin/RELEASE-9")
        commit(w, "old.txt", "old\n", "old release work")
        git(w, "push", "-q", "origin", "RELEASE-9")
        git(w, "checkout", "-q", "main")
        git(w, "branch", "-q", "-D", "RELEASE-9")
    commit(w, "m.txt", "m\n", "another release merged")
    git(w, "push", "-q", "origin", "HEAD:main")
    return w


class JoinCreateStale(unittest.TestCase):
    def test_create_starts_stale_branch_from_default(self):
        w = stale_release()
        p = join(w, "--into", "RELEASE-9", "DL9-feat", "--create", "--push")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn("starting it from origin/main", p.stdout)
        files = git(w, "ls-tree", "-r", "--name-only", "origin/RELEASE-9")
        self.assertIn("m.txt", files)
        self.assertIn("f.txt", files)

    def test_create_refuses_stale_branch_with_own_commits(self):
        w = stale_release(extra_commit=True)
        p = join(w, "--into", "RELEASE-9", "DL9-feat", "--create")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("built on an older main", p.stderr + p.stdout)
        self.assertIn("--force-with-lease=RELEASE-9", p.stderr + p.stdout)

    def test_without_create_builds_on_the_branch(self):
        w = stale_release()
        p = join(w, "--into", "RELEASE-9", "DL9-feat")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertNotIn("m.txt", git(w, "ls-tree", "-r", "--name-only", "RELEASE-9"))


if __name__ == "__main__":
    unittest.main()
