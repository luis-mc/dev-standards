#!/usr/bin/env python3
"""DL627: the shipped status line and pre-commit hook are fast, and the shipped CI and test files pass the CI audit."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent
SKILLS = PLUGIN / "skills"
STATUSLINE = SKILLS / "claude-setup/assets/.claude/statusline.sh"
PRE_COMMIT = SKILLS / "tech-stack-setup/assets/tooling/shared/.githooks/pre-commit"
CI_YML = SKILLS / "claude-setup/assets/ci/github-actions/dev-standards.yml"
TS = SKILLS / "tech-stack-setup/assets/tooling/ts"
CI_AUDIT = PLUGIN.parent / "audits/scripts/ci_audit.py"

INPUT = json.dumps({
    "model": {"display_name": "Opus 5.6"},
    "context_window": {"context_window_size": 200000, "used_percentage": 63.4,
                       "current_usage": {"input_tokens": 10, "cache_creation_input_tokens": 5000,
                                         "cache_read_input_tokens": 120000}},
    "rate_limits": {"five_hour": {"used_percentage": 82.2}, "seven_day": {"used_percentage": 12}},
    "output_style": {"name": "caveman"},
})


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


class StatusLine(unittest.TestCase):
    def test_render_is_under_300_ms(self):
        best = 9.0
        for _ in range(5):
            t = time.perf_counter()
            p = run(["bash", str(STATUSLINE)], input=INPUT)
            best = min(best, time.perf_counter() - t)
            self.assertEqual(p.returncode, 0)
        self.assertLess(best, 0.3)

    def test_render_starts_no_process(self):
        """With an empty PATH no external command can run, so a full render proves there is none."""
        with tempfile.TemporaryDirectory() as t:
            bash = shutil.which("bash")
            p = run([bash, str(STATUSLINE)], input=INPUT,
                    env={"PATH": t, "CLAUDE_PROJECT_DIR": t, "HOME": t})
        self.assertEqual(p.returncode, 0)
        self.assertEqual(p.stderr, "")
        out = p.stdout
        for want in ("Opus 5.6", "Ctx 63% (125k/200k)", "5h 82%", "7d 12%", "caveman"):
            self.assertIn(want, out)

    def test_watcher_segment(self):
        with tempfile.TemporaryDirectory() as t:
            st = Path(t, ".delivery/state")
            st.mkdir(parents=True)
            (st / "wake-status.txt").write_text("watch ok, 2 news\nsecond line\n")
            p = run(["bash", str(STATUSLINE)], input=INPUT, env=dict(os.environ, CLAUDE_PROJECT_DIR=t))
            self.assertIn("watch ok, 2 news", p.stdout)
            self.assertNotIn("second line", p.stdout)
            old = time.time() - 3600
            os.utime(st / "wake-status.txt", (old, old))
            p = run(["bash", str(STATUSLINE)], input=INPUT, env=dict(os.environ, CLAUDE_PROJECT_DIR=t))
            self.assertIn("watcher stopped 60m ago", p.stdout)

    def test_sparse_input(self):
        p = run(["bash", str(STATUSLINE)], input='{"context_window":{"used_percentage":42,"total_input_tokens":1500000,"context_window_size":200000}}')
        self.assertIn("Ctx 42% (84k/200k)", p.stdout)
        self.assertEqual(run(["bash", str(STATUSLINE)], input="{}").stdout, "")


def repo(n):
    d = Path(tempfile.mkdtemp())
    run("git init -q . && git config user.email a@example.com && git config user.name t", cwd=d, shell=True)
    for i in range(n):
        (d / f"f{i}.ts").write_text(f"export const a{i} = 1;\n// API_TOKEN=example\nconst x = 2;\n")
    run(["git", "add", "-A"], cwd=d)
    return d


class PreCommit(unittest.TestCase):
    def hook(self, d, **env):
        return run(["bash", str(PRE_COMMIT)], cwd=d, env=dict(os.environ, **env))

    def test_git_and_grep_runs_do_not_grow_with_the_file_count(self):
        """A shim in front of git and grep counts the runs: 100 staged files cost the same as 5."""
        counts = {}
        for n in (5, 100):
            d = repo(n)
            shim = Path(tempfile.mkdtemp())
            log = shim / "log"
            for tool in ("git", "grep"):
                real = shutil.which(tool)
                (shim / tool).write_text(f'#!/bin/sh\necho {tool} >> "{log}"\nexec "{real}" "$@"\n')
                (shim / tool).chmod(0o755)
            p = self.hook(d, PATH=f"{shim}{os.pathsep}{os.environ['PATH']}")
            self.assertEqual(p.returncode, 0, p.stderr)
            counts[n] = len(log.read_text().split())
        self.assertEqual(counts[5], counts[100])
        self.assertLessEqual(counts[100], 16)

    def test_100_staged_files_take_seconds_not_half_a_minute(self):
        d = repo(100)
        t = time.perf_counter()
        p = self.hook(d)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertLess(time.perf_counter() - t, 5)

    def test_still_blocks_conflict_marker_and_secret(self):
        d = repo(3)
        (d / "a b.txt").write_text("<<<<<<< HEAD\nx\n>>>>>>> other\n")
        (d / "s.ts").write_text("API_TOKEN=sk_live_realvalue123\n")  # secret-scan:ignore gitleaks:allow (fake fixture)
        run(["git", "add", "-A"], cwd=d)
        p = self.hook(d)
        self.assertEqual(p.returncode, 1)
        self.assertIn("a b.txt:1:<<<<<<< HEAD", p.stderr)
        self.assertIn("s.ts:1:API_TOKEN=", p.stderr)
        self.assertNotIn("f0.ts", p.stderr)  # a comment line is not a secret

    def test_skips_docs_and_marker_lines(self):
        d = repo(1)
        (d / "n.md").write_text("API_TOKEN=abc\n")
        (d / "k.ts").write_text("const CACHE_KEY = 'x'; // secret-scan:ignore storage key\n")
        run(["git", "add", "-A"], cwd=d)
        self.assertEqual(self.hook(d).returncode, 0)


class ShippedFilesPassCiAudit(unittest.TestCase):
    def test_no_finding_on_shipped_ci_and_test_files(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            run(["git", "init", "-q", "."], cwd=root)
            (root / ".github/workflows").mkdir(parents=True)
            shutil.copy(CI_YML, root / ".github/workflows/dev-standards.yml")
            for name in ("vitest.config.ts", "playwright.config.ts"):
                shutil.copy(TS / name, root / name)
            p = run([sys.executable, "-I", str(CI_AUDIT), "--root", str(root), "--no-gh", "--json", "-"])
            self.assertEqual(p.returncode, 0, p.stderr)
            rules = [f["rule"] for f in json.loads(p.stdout)["findings"]]
            self.assertEqual(rules, [])

    def test_test_configs_write_a_junit_report_in_ci(self):
        self.assertIn("junit", (TS / "vitest.config.ts").read_text())
        self.assertIn("junit", (TS / "playwright.config.ts").read_text())


if __name__ == "__main__":
    unittest.main()
