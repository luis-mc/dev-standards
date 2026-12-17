"""DL567 (D462): join.py skips a branch whose required e2e did not pass for its head."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "templates" / "shared" / "scripts" / "delivery"
sys.path.insert(0, str(SCRIPTS))
import delivery_common as dc  # noqa: E402
import gate_verify  # noqa: E402


def git(d, *a):
    return subprocess.run(["git", *a], cwd=d, check=True, capture_output=True, text=True,
                          env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                                "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin"}).stdout.strip()


class E2eGateCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.origin, self.work = root / "origin.git", root / "work"
        git(root, "init", "-q", "--bare", "-b", "main", str(self.origin))
        git(root, "clone", "-q", str(self.origin), str(self.work))
        (self.work / ".delivery").mkdir()
        (self.work / "scripts" / "delivery").mkdir(parents=True)
        gate = {"schema": 1, "packages": {"kind": "go-modules"}, "default_branch": "main", "ui_paths": ["apps/web/"], "steps": [
            {"name": "e2e", "scope": "ui-changed", "run": "e2e"}]}
        (self.work / dc.GATE_JSON_PATH).write_text(json.dumps(gate))
        (self.work / "README").write_text("x")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "base")
        git(self.work, "push", "-q", "origin", "main")
        git(self.work, "checkout", "-qb", "t1")

    def commit(self, rel):
        p = self.work / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("y")
        git(self.work, "add", rel)
        git(self.work, "commit", "-qm", "c")
        git(self.work, "push", "-q", "origin", "t1")
        return git(self.work, "rev-parse", "HEAD")

    def check(self):
        return gate_verify.e2e_gate_check("t1", "origin/main", "origin", root=self.work)

    def test_no_ui_change_is_never_refused(self):
        self.commit("docs/a.md")
        self.assertEqual(self.check(), [])

    def test_ui_change_without_a_record_is_refused_with_the_command(self):
        self.commit("apps/web/a.txt")
        out = self.check()
        self.assertTrue(out)
        self.assertIn(dc.E2E_COMMAND, out[0])

    def test_local_result_for_the_head_passes(self):
        head = self.commit("apps/web/a.txt")
        rec = {"required": True, "outcome": "pass", "selection": "full", "specs": [], "changed_specs": []}
        (self.work / dc.GATE_RESULT_PATH).write_text(json.dumps({"head": head, "e2e": rec}))
        self.assertEqual(self.check(), [])
        rec["outcome"] = "fail"
        (self.work / dc.GATE_RESULT_PATH).write_text(json.dumps({"head": head, "e2e": rec}))
        self.assertIn("failed", self.check()[0])


if __name__ == "__main__":
    unittest.main()
