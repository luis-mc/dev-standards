"""DL247: ci_watch gives up with its own exit code (5) on every give-up path, resolves the repository once at
start and passes --repo to every later gh call. Stubbed gh and clock."""
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / "templates" / "shared" / "scripts" / "delivery"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(SHARED))

import ci_watch as cw  # noqa: E402

SHA = "a" * 40
REPO = "owner/name"


def run_obj(conclusion="success"):
    return {"id": 7, "workflow": "ci", "status": "completed", "conclusion": conclusion,
            "event": "push", "head_sha": SHA}


def watch(argv, handler):
    """handler(name, args, kw) -> a neutral value or raises GhError; `name` is the forge function the
    script calls. Returns (code, stderr, calls), calls = [(name, args, kw)]."""
    calls = []

    def forge_call(fn, *a, **k):
        calls.append((fn.__name__, a, k))
        return handler(fn.__name__, a, k)

    err = io.StringIO()
    with mock.patch.object(cw.shutil, "which", return_value="gh"), \
            mock.patch.object(cw, "forge_call", side_effect=forge_call), \
            mock.patch.object(cw, "failed_log", return_value=""), \
            mock.patch.object(cw, "warn_queued_jobs"), \
            mock.patch.object(cw.fallback_launch, "check_and_launch"), \
            mock.patch.object(cw, "waiting_for_held_jobs", return_value=False), \
            mock.patch.object(cw, "print_slowest_job_summary"), \
            mock.patch.object(cw, "ledger_ci"), \
            mock.patch.object(cw, "finish", side_effect=lambda code, *a, **k: code), \
            mock.patch.object(cw.time, "sleep"), \
            contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
        code = cw.main(argv)
    return code, err.getvalue(), calls


def fail(*_):
    raise cw.GhError("not a git repository")


def repo_ok(name, a, k):
    return REPO if name == "repo_name" else None


class GiveUp(unittest.TestCase):
    base = [SHA, "--interval", "0", "--timeout", "100"]

    def test_code_is_new(self):
        self.assertNotIn(cw.GIVE_UP_EXIT, (0, 1, 2, 4))

    def test_run_list_fails_five_times(self):
        def h(name, a, k):
            return repo_ok(name, a, k) if name == "repo_name" else fail()
        code, err, calls = watch(self.base, h)
        self.assertEqual(code, cw.GIVE_UP_EXIT)
        self.assertIn("giving up, gh failed 5 times", err)
        self.assertEqual(sum(c[0] == "runs_list" for c in calls), 5)

    def test_status_watch_fails_five_times(self):
        def h(name, a, k):
            return repo_ok(name, a, k) if name == "repo_name" else fail()
        code, err, _ = watch(self.base + ["--context", "shard"], h)
        self.assertEqual(code, cw.GIVE_UP_EXIT)
        self.assertIn("giving up, gh failed 5 times", err)

    def test_open_pr_lookup_fails_five_times(self):
        def h(name, a, k):
            if name == "repo_name":
                return REPO
            if name == "runs_list":
                return [run_obj()]
            return fail()  # the jobs of the run fail
        code, err, _ = watch(self.base, h)
        self.assertEqual(code, cw.GIVE_UP_EXIT)
        self.assertIn("giving up, gh failed 5 times", err)


def repo_of(call):
    """The repository a forge call names: its `repo` option, or its first argument for the REST reads."""
    name, a, k = call
    return k.get("repo") or (a[0] if name in ("commit_pr_states", "commit_statuses", "commit_full_sha",
                                               "run_jobs_page") else None)


class Repo(unittest.TestCase):
    def test_every_call_after_start_carries_repo(self):
        def h(name, a, k):
            if name == "repo_name":
                return REPO
            if name == "runs_list":
                return [run_obj()]
            if name == "run_jobs_timed":
                return [{"conclusion": "success", "steps": []}]
            return []
        code, _, calls = watch([SHA, "--interval", "0"], h)
        self.assertEqual(code, 0)
        self.assertEqual(calls[0][0], "repo_name")
        later = calls[1:]
        self.assertTrue(later)
        for c in later:
            self.assertEqual(repo_of(c), REPO, c)

    def test_repo_option_skips_lookup(self):
        def h(name, a, k):
            if name == "runs_list":
                return [run_obj()]
            return [{"conclusion": "success", "steps": []}] if name == "run_jobs_timed" else []
        code, _, calls = watch([SHA, "--interval", "0", "--repo", "x/y"], h)
        self.assertEqual(code, 0)
        self.assertNotIn("repo_name", [c[0] for c in calls])
        self.assertTrue(all(repo_of(c) == "x/y" for c in calls))

    def test_no_repo_exits_at_once(self):
        code, err, calls = watch([SHA, "--interval", "0"], fail)
        self.assertEqual(code, 2)
        self.assertIn("could not resolve the repository", err)
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
