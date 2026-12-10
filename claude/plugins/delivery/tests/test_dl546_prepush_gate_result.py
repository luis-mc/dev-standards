"""DL546: the pre-push hook refuses a push after a failed or stale gate result (R5.361)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[1]
SHARED = PLUGIN / "templates" / "shared"
HOOK = SHARED / ".githooks" / "pre-push"
ZERO = "0" * 40


def git(cwd, *a):
    return subprocess.run(["git", "-c", "user.email=a@example.com", "-c", "user.name=t", *a],
                          cwd=str(cwd), capture_output=True, text=True, check=True).stdout.strip()


class GateResultPush(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d, True)
        git(self.d, "init", "-q", "-b", "main")
        sd = self.d / "scripts" / "delivery"
        sd.mkdir(parents=True)
        for name in ("gate_push_check.py", "delivery_common.py"):
            shutil.copy(SHARED / "scripts" / "delivery" / name, sd / name)
        (sd / "fast_guards.py").write_text("import sys\nsys.exit(0)\n")
        self.gate({})
        (self.d / ".gitignore").write_text(".delivery/\n")
        (self.d / "src").mkdir()
        (self.d / "src" / "app.py").write_text("x = 1\n")
        git(self.d, "add", ".")
        git(self.d, "commit", "-qm", "base")
        git(self.d, "checkout", "-q", "-b", "T1-task")

    def gate(self, extra):
        cfg = {"schema": 1, "packages": {"kind": "go-modules"}, "steps": [{"name": "guards", "scope": "always", "run": "true", "pre_push": True}]}
        cfg.update(extra)
        (self.d / "scripts" / "delivery" / "gate.json").write_text(json.dumps(cfg) + "\n")

    def commit(self, path, text="y\n"):
        f = self.d / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
        git(self.d, "add", ".")
        git(self.d, "commit", "-qm", "change " + path)
        return git(self.d, "rev-parse", "HEAD")

    def result(self, head, ok=True, branch="T1-task"):
        p = self.d / ".delivery" / "gate-result.json"
        p.parent.mkdir(exist_ok=True)
        p.write_text(json.dumps({"schema": 1, "kind": "branch-gate", "branch": branch, "head": head, "pass": ok}))

    def push(self, local_ref="refs/heads/T1-task", remote_ref="refs/heads/T1-task"):
        head = git(self.d, "rev-parse", "HEAD")
        line = "%s %s %s %s\n" % (local_ref, head, remote_ref, ZERO)
        env = dict(os.environ, PRE_PUSH_REEXEC="1")
        return subprocess.run(["sh", str(HOOK), "origin", "url"], cwd=str(self.d), input=line,
                              capture_output=True, text=True, env=env)

    def blocked(self, r, why):
        self.assertEqual(r.returncode, 1, r.stderr)
        lines = [l for l in r.stderr.splitlines() if l.startswith("pre-push: blocked: ")]
        self.assertEqual(len(lines), 1, r.stderr)
        self.assertIn(why, lines[0])
        self.assertIn("scripts/delivery/branch_gate.py", lines[0])

    def test_fail_result_for_the_pushed_head_is_refused(self):
        head = self.commit("src/app.py")
        self.result(head, ok=False)
        self.blocked(self.push(), "the last gate result is FAIL")

    def test_fail_result_on_an_older_head_is_refused_even_after_a_docs_commit(self):
        old = self.commit("src/app.py")
        self.result(old, ok=False)
        self.commit("docs/notes.md")
        self.blocked(self.push(), "the last gate result is FAIL")

    def test_stale_head_with_a_relevant_change_is_refused(self):
        old = self.commit("src/app.py")
        self.result(old)
        self.commit("src/app.py", "x = 2  # formatted\n")  # the one-file prettier commit of the defect
        self.blocked(self.push(), "src/app.py")

    def test_stale_head_with_an_inert_only_change_is_allowed(self):
        old = self.commit("src/app.py")
        self.result(old)
        self.commit("docs/guide.md")
        r = self.push()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_inert_paths_come_from_gate_json(self):
        self.gate({"inert_paths": ["notes/**"]})
        old = self.commit("scripts/delivery/gate.json", (self.d / "scripts/delivery/gate.json").read_text())
        self.result(old)
        self.commit("docs/guide.md")
        self.blocked(self.push(), "docs/guide.md")

    def test_matching_pass_is_allowed(self):
        head = self.commit("src/app.py")
        self.result(head)
        r = self.push()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_head_source_uses_the_checked_out_branch(self):
        head = self.commit("src/app.py")
        self.result(head)
        self.assertEqual(self.push(local_ref="HEAD").returncode, 0)

    def test_no_result_is_refused(self):
        self.commit("src/app.py")
        self.blocked(self.push(), "no gate result for this branch")

    def test_result_of_another_branch_counts_as_none(self):
        head = self.commit("src/app.py")
        self.result(head, branch="T2-other")
        self.blocked(self.push(), "no gate result for this branch")

    def test_unknown_result_head_is_refused(self):
        self.commit("src/app.py")
        self.result("f" * 40)
        self.blocked(self.push(), "not in this repository")

    def test_ci_gate_allows_a_missing_result_but_not_a_failed_one(self):
        self.gate({"ci_gate": True})
        head = self.commit("scripts/delivery/gate.json", (self.d / "scripts/delivery/gate.json").read_text())
        self.assertEqual(self.push().returncode, 0)
        self.result(head, ok=False)
        self.blocked(self.push(), "FAIL")

    def test_no_gate_json_is_not_checked(self):
        (self.d / "scripts" / "delivery" / "gate.json").unlink()
        self.commit("src/app.py")
        r = self.push()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_default_release_and_bare_commit_pushes_are_not_checked(self):
        self.commit("src/app.py")
        self.assertEqual(self.push(remote_ref="refs/heads/main").returncode, 0)
        self.assertEqual(self.push(remote_ref="refs/heads/RELEASE-1-integration").returncode, 0)
        head = git(self.d, "rev-parse", "HEAD")
        self.assertEqual(self.push(local_ref=head, remote_ref="refs/heads/agent-ci/x").returncode, 0)

    def test_hook_without_the_script_is_unchanged(self):
        (self.d / "scripts" / "delivery" / "gate_push_check.py").unlink()
        self.commit("src/app.py")
        self.assertEqual(self.push().returncode, 0)


if __name__ == "__main__":
    unittest.main()
