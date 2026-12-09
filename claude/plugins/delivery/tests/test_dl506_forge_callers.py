"""DL506: session_guard.py and agent_ci.py reach the pull request host only through forge.py functions.
A fake adapter that answers in the neutral shapes gives the same result as gh's output did."""
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

TPL = Path(__file__).resolve().parent.parent / "templates" / "shared" / "scripts" / "delivery"
sys.path.insert(0, str(TPL))
import agent_ci as A  # noqa: E402
import forge  # noqa: E402
import session_guard as sg  # noqa: E402


def done(out="", code=0, err=""):
    return subprocess.CompletedProcess([], code, out, err)


class Forge(unittest.TestCase):
    def test_pr_head_name_scopes_the_repository(self):
        with mock.patch.object(forge, "run", return_value=done("DS9-integration\n")) as r:
            self.assertEqual(forge.pr_head_name(83, "acme/tools", cwd="x", timeout=15), "DS9-integration")
        self.assertEqual(r.call_args.args[0][:5], ["pr", "view", "83", "-R", "acme/tools"])
        with mock.patch.object(forge, "run", return_value=done("", 1, "no")):
            self.assertIsNone(forge.pr_head_name(83))

    def test_runs_on_branch(self):
        with mock.patch.object(forge, "run", return_value=done('[{"headSha": "a1"}]')) as r:
            self.assertEqual(forge.runs_on_branch("ci.yml", "ci/x", event="workflow_dispatch"),
                             [{"head_sha": "a1"}])
        self.assertIn("workflow_dispatch", r.call_args.args[0])
        with mock.patch.object(forge, "run", return_value=done("")):
            self.assertEqual(forge.runs_on_branch("ci.yml", "ci/x"), [])
        with mock.patch.object(forge, "run", return_value=done("not json")):
            self.assertIsNone(forge.runs_on_branch("ci.yml", "ci/x"))


class Callers(unittest.TestCase):
    def test_session_guard_judges_the_head_the_adapter_names(self):
        root = Path(sg.__file__).resolve().parent
        with mock.patch.object(forge, "pr_head_name", return_value="feature-x") as p, \
                mock.patch.object(sg, "release_branches", return_value=["*-integration"]), \
                mock.patch.object(sg, "targets_this_repo", return_value=True):
            self.assertTrue(sg.check_pr(root, ["gh", "pr", "ready", "83", "-R", "acme/tools"]))
        self.assertEqual(p.call_args.args[:2], ("83", "acme/tools"))
        with mock.patch.object(forge, "pr_head_name", return_value="DS9-integration"), \
                mock.patch.object(sg, "release_branches", return_value=["*-integration"]), \
                mock.patch.object(sg, "targets_this_repo", return_value=True):
            self.assertIsNone(sg.check_pr(root, ["gh", "pr", "ready", "83"]))

    def test_agent_ci_started_for_ci_uses_neutral_runs(self):
        cfg = dict(A.DEFAULTS)
        with mock.patch.object(forge, "runs_on_branch", return_value=[{"head_sha": "h1"}]), \
                mock.patch.object(A, "git", return_value="abc\n"):
            self.assertTrue(A.started_for_ci("b", "abc", cfg))
            self.assertFalse(A.started_for_ci("b", "zzz", cfg))
        with mock.patch.object(forge, "runs_on_branch", return_value=None):
            self.assertTrue(A.started_for_ci("b", "abc", cfg))
        with mock.patch.object(forge, "runs_on_branch", return_value=[]):
            self.assertFalse(A.started_for_ci("b", "abc", cfg))


if __name__ == "__main__":
    unittest.main()
