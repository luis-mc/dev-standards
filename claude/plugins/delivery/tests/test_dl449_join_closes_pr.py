"""DL449: after the push, the join closes the open pull request of each joined branch."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

JOIN = (Path(__file__).resolve().parent.parent / "templates" / "shared" / "scripts" / "delivery" / "join.py")
EXIT_CONFLICT = 3

FAKE_GH = r'''#!%s
import json, os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_GH_LOG"], "a") as f:
    f.write(json.dumps(args) + "\n")
if os.environ.get("FAKE_GH_FAIL"):
    sys.stderr.write("HTTP 502: bad gateway\n")
    sys.exit(1)
if args[:2] == ["pr", "list"]:
    head = args[args.index("--head") + 1]
    prs = json.loads(os.environ.get("FAKE_GH_PRS", "{}"))
    print(json.dumps(prs.get(head, [])))
    sys.exit(0)
if args[:2] == ["pr", "close"]:
    sys.exit(0)
sys.exit(1)
''' % sys.executable


def git(cwd, *args):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com")
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout


def commit_file(work, name, text, msg):
    (work / name).write_text(text)
    git(work, "add", name)
    git(work, "commit", "-q", "-m", msg)


def make_repo(conflict=False):
    base = Path(tempfile.mkdtemp(prefix="dl449-")).resolve()
    git(base, "init", "-q", "--bare", "-b", "main", "origin.git")
    git(base, "clone", "-q", str(base / "origin.git"), "app1")
    work = base / "app1"
    commit_file(work, "shared.txt", "base\n", "first")
    git(work, "push", "-q", "origin", "HEAD:main")
    git(work, "branch", "-q", "--set-upstream-to=origin/main")
    git(work, "checkout", "-q", "-b", "integ-edit", "origin/main")
    commit_file(work, "shared.txt", "integ\n", "integ edit")
    git(work, "push", "-q", "origin", "integ-edit:integ")
    for name, fname in (("A", "a.txt"), ("B", "b.txt"), ("C", "shared.txt" if conflict else "c.txt")):
        git(work, "checkout", "-q", "-b", name, "origin/main")
        commit_file(work, fname, name + "\n", "work " + name)
        git(work, "push", "-q", "origin", name)
    git(work, "checkout", "-q", "main")
    git(work, "branch", "-q", "-D", "integ-edit", "A", "B", "C")
    bindir = base / "bin"
    bindir.mkdir()
    (bindir / "gh").write_text(FAKE_GH)
    (bindir / "gh").chmod(0o755)
    return work


def run_join(work, *args, prs=None, fail=False):
    base = Path(work).parent
    env = dict(os.environ, LUISMC_DOCS_WORK=str(base / "no-docs-plugin" / "docs_work.py"),
               PATH=str(base / "bin") + os.pathsep + os.environ.get("PATH", ""),
               FAKE_GH_LOG=str(base / "gh.log"), FAKE_GH_PRS=json.dumps(prs or {}))
    env.pop("DELIVERY_FORGE_BIN", None)
    env.pop("FAKE_GH_FAIL", None)
    if fail:
        env["FAKE_GH_FAIL"] = "1"
    return subprocess.run(["python3", str(JOIN), "--into", "integ", *args], cwd=work, env=env,
                          capture_output=True, text=True)


def gh_calls(work):
    log = Path(work).parent / "gh.log"
    if not log.is_file():
        return []
    return [json.loads(line) for line in log.read_text().splitlines() if line.strip()]


def result(work):
    return json.loads((Path(work) / ".delivery" / "join-result.json").read_text())


PRS = {"A": [{"number": 11, "baseRefName": "integ"}], "B": [{"number": 12, "baseRefName": "integ"}]}


class JoinClosesPrTests(unittest.TestCase):
    def test_push_closes_open_prs_without_comment(self):
        work = make_repo()
        p = run_join(work, "--push", "--no-gate", "A", "B", "C", prs=PRS)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        calls = gh_calls(work)
        closes = [c for c in calls if c[:2] == ["pr", "close"]]
        self.assertEqual(closes, [["pr", "close", "11"], ["pr", "close", "12"]])
        for c in calls:
            self.assertNotIn("--comment", c)
            self.assertNotIn("-c", c)
            self.assertNotIn("--delete-branch", c)
            self.assertNotIn("-d", c)
        self.assertEqual(result(work)["closed_prs"], [{"branch": "A", "pr": 11}, {"branch": "B", "pr": 12}])
        self.assertNotIn("could not close", p.stdout + p.stderr)
        # The push happened before the close: the remote holds the joined head.
        git(work, "fetch", "-q", "origin")
        self.assertEqual(git(work, "rev-parse", "origin/integ"), git(work, "rev-parse", "integ"))

    def test_no_push_closes_nothing(self):
        work = make_repo()
        p = run_join(work, "--no-gate", "A", "B", prs=PRS)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(gh_calls(work), [])
        self.assertNotIn("closed_prs", result(work))

    def test_pr_on_default_branch_is_never_closed(self):
        work = make_repo()
        prs = {"A": [{"number": 21, "baseRefName": "main"}], "B": [{"number": 22, "baseRefName": "integ"}]}
        p = run_join(work, "--push", "--no-gate", "A", "B", prs=prs)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        closes = [c for c in gh_calls(work) if c[:2] == ["pr", "close"]]
        self.assertEqual(closes, [["pr", "close", "22"]])
        self.assertEqual(result(work)["closed_prs"], [{"branch": "B", "pr": 22}])

    def test_branch_without_pr_is_skipped_silently(self):
        work = make_repo()
        p = run_join(work, "--push", "--no-gate", "C", prs=PRS)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual([c for c in gh_calls(work) if c[:2] == ["pr", "close"]], [])
        self.assertEqual(result(work)["closed_prs"], [])
        self.assertNotIn("could not close", p.stdout + p.stderr)

    def test_gh_failure_keeps_exit_code_and_push(self):
        work = make_repo()
        p = run_join(work, "--push", "--no-gate", "A", "B", prs=PRS, fail=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = p.stdout + p.stderr
        self.assertIn("join: could not close PR for A: ", out)
        self.assertIn("join: could not close PR for B: ", out)
        self.assertEqual(out.count("could not close PR for A"), 1)
        self.assertEqual(result(work)["closed_prs"], [])
        git(work, "fetch", "-q", "origin")
        self.assertEqual(git(work, "rev-parse", "origin/integ"), git(work, "rev-parse", "integ"))

    def test_missing_gh_keeps_exit_code(self):
        work = make_repo()
        (Path(work).parent / "bin" / "gh").unlink()
        base = Path(work).parent
        env = dict(os.environ, LUISMC_DOCS_WORK=str(base / "no-docs-plugin" / "docs_work.py"),
                   DELIVERY_FORGE_BIN="gh-missing-dl449")
        p = subprocess.run(["python3", str(JOIN), "--into", "integ", "--push", "--no-gate", "A"], cwd=work,
                           env=env, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("join: could not close PR for A: ", p.stdout + p.stderr)

    def test_partial_join_closes_only_the_joined_after_push(self):
        work = make_repo(conflict=True)
        prs = dict(PRS, C=[{"number": 13, "baseRefName": "integ"}])
        p = run_join(work, "--push", "--no-gate", "A", "B", "C", prs=prs)
        self.assertEqual(p.returncode, EXIT_CONFLICT, p.stdout + p.stderr)
        closes = [c for c in gh_calls(work) if c[:2] == ["pr", "close"]]
        self.assertEqual(closes, [["pr", "close", "11"], ["pr", "close", "12"]])
        res = result(work)
        self.assertTrue(res["pushed"])
        self.assertEqual(res["closed_prs"], [{"branch": "A", "pr": 11}, {"branch": "B", "pr": 12}])


if __name__ == "__main__":
    unittest.main()
