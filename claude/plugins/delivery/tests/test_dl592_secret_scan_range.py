"""DL592: the per-push and per-pull-request secret scan reads only the added commits and fails closed.

secret_scan_range.py runs on real git repositories. The workflow templates are checked as text."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import _helpers  # noqa: F401

PLUGIN = Path(__file__).resolve().parent.parent
REPO = PLUGIN.parent.parent.parent
SHARED = PLUGIN / "templates" / "shared" / "scripts" / "delivery"
ADAPTERS = PLUGIN / "adapters" / "github-actions"
SCRIPT = SHARED / "secret_scan_range.py"
sys.path.insert(0, str(SHARED))
import secret_scan_range as R  # noqa: E402

ZERO = "0" * 40


def git(cwd, *args):
    r = subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@example.test",
                        "-c", "commit.gpgsign=false", *args], capture_output=True, text=True)
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout.strip()


def commit(cwd, name, text="x\n"):
    (Path(cwd) / name).write_text(text)
    git(cwd, "add", name)
    git(cwd, "commit", "-q", "-m", name)
    return git(cwd, "rev-parse", "HEAD")


class Range(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name) / "r"
        self.d.mkdir()
        git(self.d, "init", "-q", "-b", "main")
        self.a = commit(self.d, "a")
        self.b = commit(self.d, "b")
        self.c = commit(self.d, "c")

    def tearDown(self):
        self.tmp.cleanup()

    def plan(self, event="push", before="", base="", head=None, repo=None):
        return R.plan(event, before, base, head or "HEAD", ".gitleaks.toml", str(repo or self.d))

    def test_push_reads_the_added_commits(self):
        opts, why = self.plan(before=self.a)
        self.assertEqual(opts, "%s..HEAD" % self.a)
        self.assertIn("2 commit(s)", why)

    def test_pull_request_reads_from_its_base(self):
        self.assertEqual(self.plan("pull_request", base=self.b)[0], "%s..HEAD" % self.b)
        self.assertEqual(self.plan("pull_request_target", base=self.b)[0], "%s..HEAD" % self.b)

    def test_pull_request_ignores_the_before_value(self):
        self.assertEqual(self.plan("pull_request", before=self.a, base=self.b)[0], "%s..HEAD" % self.b)

    def test_missing_or_zero_base_reads_full_history(self):
        for before in ("", "   ", ZERO, "0"):
            self.assertEqual(self.plan(before=before)[0], "HEAD", repr(before))
        self.assertEqual(self.plan("pull_request", base="")[0], "HEAD")

    def test_events_without_a_base_read_full_history(self):
        for ev in ("schedule", "workflow_dispatch", "merge_group", ""):
            self.assertEqual(self.plan(ev, before=self.a, base=self.a)[0], "HEAD", ev)

    def test_unknown_base_reads_full_history(self):
        self.assertEqual(self.plan(before="f" * 40)[0], "HEAD")
        self.assertEqual(self.plan(before="not-a-sha")[0], "HEAD")

    def test_force_push_reads_full_history(self):
        git(self.d, "checkout", "-q", "-b", "other", self.a)
        other = commit(self.d, "o")
        # the old tip `self.c` is not an ancestor of the rewritten branch
        self.assertEqual(self.plan(before=self.c, head=other)[0], other)

    def test_empty_range_reads_full_history(self):
        self.assertEqual(self.plan(before=self.c)[0], "HEAD")

    def test_config_change_in_the_range_reads_full_history(self):
        commit(self.d, ".gitleaks.toml", "title = 'x'\n")
        opts, why = self.plan(before=self.c)
        self.assertEqual(opts, "HEAD")
        self.assertIn(".gitleaks.toml", why)

    def test_config_change_before_the_range_does_not(self):
        cfg = commit(self.d, ".gitleaks.toml", "title = 'x'\n")
        commit(self.d, "d")
        self.assertEqual(self.plan(before=cfg)[0], "%s..HEAD" % cfg)

    def test_shallow_clone_reads_full_history(self):
        shallow = Path(self.tmp.name) / "s"
        subprocess.run(["git", "clone", "-q", "--depth", "1", "file://%s" % self.d, str(shallow)], check=True,
                       capture_output=True)
        opts, why = self.plan(before=self.a, repo=shallow)
        self.assertEqual(opts, "HEAD")
        self.assertIn("shallow", why)

    def test_not_a_repository_reads_full_history(self):
        empty = Path(self.tmp.name) / "none"
        empty.mkdir()
        self.assertEqual(self.plan(before=self.a, repo=empty)[0], "HEAD")

    def test_cli_prints_only_the_value_and_exits_zero(self):
        def cli(*args):
            return subprocess.run([sys.executable, str(SCRIPT), "--repo", str(self.d), *args], capture_output=True, text=True)
        r = cli("--event", "push", "--before", self.a)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "%s..HEAD" % self.a))
        self.assertIn("range", r.stderr)
        r = cli("--event", "push", "--before", ZERO)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "HEAD"))
        self.assertIn("full history", r.stderr)
        r = cli("--bogus")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "HEAD"))

    def test_unexpected_error_reads_full_history(self):
        real = R.plan
        R.plan = lambda *a, **k: 1 / 0
        try:
            import io
            from contextlib import redirect_stdout, redirect_stderr
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(io.StringIO()):
                self.assertEqual(R.main(["--event", "push", "--before", self.a]), 0)
            self.assertEqual(out.getvalue().strip(), "HEAD")
        finally:
            R.plan = real


class Templates(unittest.TestCase):
    def ci(self, track):
        return (ADAPTERS / track / "workflows" / "ci.yml").read_text(encoding="utf-8")

    def test_every_track_scans_the_range_from_the_script(self):
        for track in ("ts", "go", "rust", "dotnet"):
            text = self.ci(track)
            step = text.split("- name: Secret scan (gitleaks, new commits)", 1)[1].split("\n      - ", 1)[0]
            self.assertIn("python3 scripts/delivery/secret_scan_range.py", step, track)
            self.assertIn('--log-opts="$log_opts"', step, track)
            self.assertIn("github.event.before", step, track)
            self.assertIn("github.event.pull_request.base.sha", step, track)
            self.assertIn("ci_tool.py gitleaks --platform linux_x64", step, track)
            self.assertNotIn('--log-opts="HEAD"', step, track)
            self.assertNotIn("continue-on-error", step, track)
            self.assertNotIn("Secret scan (gitleaks, full history)", text, track)
            self.assertRegex(text, r"(?m)^          fetch-depth: 0\s*$")

    def test_nightly_full_scan_is_shipped_to_every_track(self):
        wf = ADAPTERS / "shared" / "workflows" / "secret-scan-full.yml"
        text = "\n".join(l for l in wf.read_text(encoding="utf-8").splitlines() if not l.lstrip().startswith("#"))
        on = text.split("\non:", 1)[1].split("\n\n", 1)[0]
        self.assertIn("schedule:", on)
        self.assertIn("workflow_dispatch:", on)
        self.assertNotIn("push:", on, "a push trigger would need the same-tree gate, which must not skip a full scan")
        self.assertIn('--log-opts="HEAD"', text)
        self.assertIn("fetch-depth: 0", text)
        self.assertIn("ci_tool.py gitleaks --platform linux_x64", text)
        self.assertIn("is-shallow-repository", text)
        self.assertNotIn("continue-on-error", text)
        self.assertNotIn("secret_scan_range", text, "the full scan never narrows itself")
        self.assertRegex(text, r"timeout-minutes: (\d+)")
        self.assertLessEqual(int(re.search(r"timeout-minutes: (\d+)", text).group(1)), 30)

    def test_gitleaks_stays_pinned(self):
        import json
        tools = json.loads((SHARED / "tools.json").read_text(encoding="utf-8"))["gitleaks"]
        self.assertTrue(tools["sha256"]["linux_x64"])
        self.assertTrue(tools.get("version"))

    def test_repository_workflow_falls_back_to_full_history(self):
        text = (REPO / ".github" / "workflows" / "secret-scan.yml").read_text(encoding="utf-8")
        on = text.split("\non:", 1)[1].split("\npermissions:", 1)[0]
        self.assertIn("schedule:", on)
        self.assertIn("secret_scan_range.py", text)
        self.assertIn("LOG_OPTS:-HEAD", text)
        self.assertNotIn('--log-opts="HEAD"', text)
        # the same-tree shortcut is for a range scan only
        self.assertRegex(text, r"id: same\n\s+if: contains\(steps\.range\.outputs\.opts, '\.\.'\)")


if __name__ == "__main__":
    unittest.main()
