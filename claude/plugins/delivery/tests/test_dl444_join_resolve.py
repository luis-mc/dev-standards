"""DL444: join.py resolves generated-doc conflicts (ours) and additive docs (union), aborts on real conflicts,
and ends with docs/work strip, index build, gallery rebuild and a strict check on a detached HEAD."""
import json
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

# Each stand-in script appends "<name> <args> <HEAD state>" to steps.log next to it.
STAND_IN = """import subprocess, sys
from pathlib import Path
here = Path(__file__).resolve().parent
root = sys.argv[sys.argv.index('--root') + 1]
ref = subprocess.run(['git', 'symbolic-ref', '-q', 'HEAD'], cwd=root, capture_output=True, text=True)
state = 'detached' if ref.returncode else 'branch'
with open(here / 'steps.log', 'a') as f:
    f.write('%s %s %s\\n' % (Path(__file__).name, ' '.join(a for a in sys.argv[1:] if a != root and a != '--root'), state))
sys.exit(int((here / ('exit_' + Path(__file__).stem)).read_text()) if (here / ('exit_' + Path(__file__).stem)).exists() else 0)
"""


def make_env(tools):
    return dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.com",
                GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.com",
                LUISMC_DOCS_WORK=str(Path(tools) / "docs_work.py"))


def git(cwd, env, *a, check=True):
    return subprocess.run(["git", *a], cwd=cwd, env=env, check=check, capture_output=True, text=True).stdout


def write_commit(w, env, files, msg):
    for name, text in files.items():
        p = Path(w) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    git(w, env, "add", ".")
    git(w, env, "commit", "-q", "-m", msg)


def setup(base_files, main_files, branch_files, scripts=()):
    """origin with main; DL9-feat changes branch_files; main then changes main_files."""
    base = Path(tempfile.mkdtemp(prefix="dl444-")).resolve()
    tools = base / "tools"
    tools.mkdir()
    for name in scripts:
        (tools / name).write_text(STAND_IN)
    env = make_env(tools)
    git(base, env, "init", "-q", "--bare", "-b", "main", "origin.git")
    git(base, env, "clone", "-q", str(base / "origin.git"), "app1")
    w = base / "app1"
    write_commit(w, env, base_files, "first")
    git(w, env, "push", "-q", "origin", "HEAD:main")
    git(w, env, "checkout", "-q", "-b", "DL9-feat")
    write_commit(w, env, branch_files, "feat")
    git(w, env, "push", "-q", "origin", "DL9-feat")
    git(w, env, "checkout", "-q", "main")
    if main_files:
        write_commit(w, env, main_files, "main change")
        git(w, env, "push", "-q", "origin", "main")
    return w, env, tools


def run_join(w, env):
    return subprocess.run([sys.executable, str(JOIN), "--into", "integ", "--create", "DL9-feat", "--no-gate"],
                          cwd=w, env=env, capture_output=True, text=True)


class ConflictTests(unittest.TestCase):
    def test_generated_conflicts_take_ours_without_docs_plugin(self):
        files = {"docs/index.html": "base\n", "docs/design-system/review-visuals/index.html": "base\n"}
        w, env, _ = setup(files, {k: "main\n" for k in files}, {k: "branch\n" for k in files})
        p = run_join(w, env)
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn("conflicts only in generated docs", p.stdout)
        for k in files:
            self.assertEqual((w / k).read_text(), "main\n")
        self.assertIn("Join DL9-feat", git(w, env, "log", "--format=%s", "integ"))

    def test_changes_md_union_keeps_both_sides(self):
        files = {"docs/x/CHANGES.md": "# Changes\n", "docs/features/f/spec.md": "spec\n",
                 "docs/index.html": "base\n"}
        main = {"docs/x/CHANGES.md": "# Changes\n- main line\n", "docs/features/f/spec.md": "spec\nmain\n",
                "docs/index.html": "main\n"}
        branch = {"docs/x/CHANGES.md": "# Changes\n- branch line\n", "docs/features/f/spec.md": "spec\nbranch\n",
                  "docs/index.html": "branch\n"}
        w, env, _ = setup(files, main, branch)
        p = run_join(w, env)
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn("union merge", p.stdout)
        text = (w / "docs/x/CHANGES.md").read_text()
        self.assertIn("- main line", text)
        self.assertIn("- branch line", text)
        self.assertNotIn("<<<<<<<", text)
        spec = (w / "docs/features/f/spec.md").read_text()
        self.assertIn("main", spec)
        self.assertIn("branch", spec)
        self.assertEqual((w / "docs/index.html").read_text(), "main\n")

    def test_code_conflict_aborts_and_names_file(self):
        files = {"src/app.py": "x = 1\n", "docs/x/CHANGES.md": "c\n"}
        w, env, _ = setup(files, {"src/app.py": "x = 2\n", "docs/x/CHANGES.md": "c\nm\n"},
                          {"src/app.py": "x = 3\n", "docs/x/CHANGES.md": "c\nb\n"})
        p = run_join(w, env)
        self.assertEqual(p.returncode, 3, p.stderr + p.stdout)
        self.assertIn("real conflicts in: src/app.py", p.stderr)
        self.assertIn("src/app.py", p.stderr)
        self.assertEqual(git(w, env, "status", "--porcelain", "--untracked-files=no").strip(), "")
        self.assertNotIn("Join DL9-feat", git(w, env, "log", "--format=%s", "integ"))

    def test_helpers(self):
        import join
        self.assertTrue(join.is_generated_doc("docs/design-system/next-version/review-visuals/index.html"))
        self.assertTrue(join.is_generated_doc("docs/architecture/decisions.md"))
        self.assertTrue(join.is_union_doc("docs/CHANGES.md"))
        self.assertTrue(join.is_union_doc("docs/a/b/CHANGES.md"))
        self.assertTrue(join.is_union_doc("docs/features/f/spec.md"))
        self.assertTrue(join.is_union_doc("docs/design-system/next-version/tokens.md"))
        self.assertFalse(join.is_union_doc("docs/features/f/g/spec.md"))
        self.assertFalse(join.is_union_doc("src/CHANGES.md"))
        self.assertFalse(join.is_union_doc("docs/design-system/next-version/a/b.md"))


class FinalStepTests(unittest.TestCase):
    SCRIPTS = ("docs_work.py", "docs_index.py", "design_system.py", "docs_check.py")

    def run_final(self, strict_exit=0, scripts=SCRIPTS, next_version=True):
        base = {"a.txt": "a\n"}
        if next_version:
            base["docs/design-system/next-version/tokens.md"] = "t\n"
        w, env, tools = setup(base, None, {"docs/work/reports/DL9.md": "r\nREADY\n", "b.txt": "b\n"}, scripts)
        if strict_exit:
            (tools / "exit_docs_check").write_text(str(strict_exit))
        p = run_join(w, env)
        log = (tools / "steps.log").read_text().splitlines() if (tools / "steps.log").exists() else []
        return w, env, p, log

    def test_steps_run_in_order_with_strict_on_detached_head(self):
        w, env, p, log = self.run_final()
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        names = [l.split()[0] + " " + l.split()[1] for l in log]
        self.assertEqual(names, ["docs_work.py summaries", "docs_work.py strip", "docs_index.py build",
                                 "design_system.py visuals", "docs_check.py --strict"])
        self.assertIn("visuals next-version", log[3])
        self.assertTrue(log[4].endswith("detached"), log[4])
        self.assertTrue(log[2].endswith("branch"), log[2])
        self.assertEqual(git(w, env, "symbolic-ref", "--short", "HEAD").strip(), "integ")
        res = json.loads((w / ".delivery" / "join-result.json").read_text())
        self.assertEqual(res["pre_pr_docs"]["steps"]["docs check --strict (detached HEAD)"], "ok")

    def test_strict_failure_exits_nonzero_and_keeps_branch(self):
        w, env, p, log = self.run_final(strict_exit=1)
        self.assertEqual(p.returncode, 1, p.stderr + p.stdout)
        self.assertIn("docs_check.py --strict failed", p.stderr)
        self.assertEqual(git(w, env, "symbolic-ref", "--short", "HEAD").strip(), "integ")
        self.assertIn("Join DL9-feat", git(w, env, "log", "--format=%s", "integ"))

    def test_missing_scripts_are_skipped_with_reason(self):
        w, env, p, log = self.run_final(scripts=(), next_version=False)
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn("temporary agent docs not stripped", p.stdout)
        self.assertIn("docs_index.py not found", p.stdout)
        self.assertIn("next-version gallery rebuild not run", p.stdout)
        self.assertIn("docs_check.py not found", p.stdout)


if __name__ == "__main__":
    unittest.main()
