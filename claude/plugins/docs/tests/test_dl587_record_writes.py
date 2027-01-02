"""DL587 (R4.41 to R4.43, R9.15): a linked worktree writes the main record, a lock failure is loud, the batch status
write is idempotent and forward only, and the old Full Progress page gets one pointer page."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "project_artifacts.py"
GIT = ["git", "-c", "user.email=a@b", "-c", "user.name=n"]


def run(cwd, *args, stdin=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(cwd), capture_output=True, text=True, input=stdin)


class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name).resolve() / "main"
        cls.root.mkdir()
        subprocess.run([*GIT, "init", "-q", "-b", "main"], cwd=cls.root, check=True)
        subprocess.run([*GIT, "commit", "-q", "--allow-empty", "-m", "i"], cwd=cls.root, check=True)
        (cls.root / ".gitignore").write_text(".claude/\n")
        cmds = (["init", "--project", "Demo", "--project-prefix", "DM", "--progress-branch", "no"],
                ["task-add", "--owner", "project", "--item", "Rel", "--detail", "d", "--release", "--status", "Running",
                 "--phase", "agents=09:00-10:00", "--phase", "join=10:00-10:10", "--phase", "ci=10:10-10:20",
                 "--phase", "merge=10:20-10:30"],
                ["task-add", "--owner", "project", "--item", "Work", "--detail", "d", "--expected", "05 Jan ~10:00",
                 "--status", "Running", "--rides", "RELEASE-1"])
        for c in cmds:
            assert run(cls.root, *c).returncode == 0, c
        subprocess.run([*GIT, "add", "-A"], cwd=cls.root, check=True)
        subprocess.run([*GIT, "commit", "-q", "-m", "record"], cwd=cls.root, check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def registry(self):
        return json.loads((self.root / "docs" / "project" / "registry.json").read_text())["tasks"]

    def test_linked_worktree_uses_the_main_record(self):
        wt = self.root.parent / "wt"
        subprocess.run([*GIT, "worktree", "add", "-q", str(wt), "-b", "side"], cwd=self.root, check=True)
        try:
            r = run(wt, "task-add", "--owner", "project", "--item", "Side", "--detail", "d", "--expected", "05 Jan ~10:00",
                    "--status", "To do")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("linked git worktree", r.stderr)
            self.assertIn("DM3", [t["id"] for t in self.registry()])                 # written to the main checkout
            self.assertEqual(run(wt, "next-id", "--prefix", "DM").stdout.strip(), "DM4")     # no reused ID
        finally:
            subprocess.run([*GIT, "worktree", "remove", "--force", str(wt)], cwd=self.root)

    def test_lock_failure_is_loud_and_a_dead_holder_does_not_block(self):
        lock = self.root / ".claude" / "artifacts-record.lock"
        lock.parent.mkdir(exist_ok=True)
        gone = subprocess.Popen([sys.executable, "-c", "pass"])
        gone.wait()
        lock.write_text(str(gone.pid))                       # a holder that no longer exists
        r = run(self.root, "next-id", "--prefix", "DM")
        self.assertEqual(r.returncode, 0)
        r = run(self.root, "set-task-statuses", "--file", "-", stdin='[{"id": "DM2", "status": "Built"}]')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(lock.exists())
        import importlib.util
        spec = importlib.util.spec_from_file_location("pa587", SCRIPT)
        pa = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(SCRIPT.parent))
        spec.loader.exec_module(pa)
        pa.LOCK_WAIT_S = 0
        lock.write_text(str(os.getpid()))                    # a live holder
        ctx = pa.Ctx(self.root, "main")
        try:
            with self.assertRaises(pa.Fail) as cm:
                with pa.locked(ctx):
                    pass
        finally:
            lock.unlink()
        self.assertIn("nothing was written", cm.exception.msg)
        marker = json.loads((self.root / ".claude" / "artifacts-record.lock-failed").read_text())
        self.assertIn("locked by another invocation", marker["message"])
        self.assertEqual(run(self.root, "next-id", "--prefix", "DM").returncode, 0)
        with pa.locked(ctx):                                  # a write that gets the lock clears the marker
            pass
        self.assertFalse((self.root / ".claude" / "artifacts-record.lock-failed").exists())

    def test_batch_is_one_write_forward_only_and_reports_failures(self):
        items = json.dumps([{"id": "DM2", "status": "Live"}, {"id": "DM1", "status": "Built"}, {"id": "NOPE", "status": "Live"}])
        r = run(self.root, "set-task-statuses", "--json", "--file", "-", stdin=items)
        self.assertEqual(r.returncode, 1)
        self.assertIn("NOPE", r.stderr)
        res = {x["id"]: x["result"] for x in json.loads(r.stdout)["tasks"]}
        self.assertEqual(res, {"DM2": "set", "DM1": "set", "NOPE": "unknown"})
        status = {t["id"]: t["status"] for t in self.registry()}
        self.assertEqual((status["DM1"], status["DM2"]), ("Built", "Live"))
        before = (self.root / "docs" / "project" / "registry.json").read_bytes()
        back = json.dumps([{"id": "DM2", "status": "Built"}, {"id": "DM1", "status": "Built"}])
        r = run(self.root, "set-task-statuses", "--json", "--file", "-", stdin=back)
        self.assertEqual(r.returncode, 0)
        self.assertEqual({x["result"] for x in json.loads(r.stdout)["tasks"]}, {"skipped"})
        self.assertEqual((self.root / "docs" / "project" / "registry.json").read_bytes(), before)

    def test_pointer_page_once_and_only_where_a_page_was_published(self):
        mp = self.root / "docs" / "project" / "manifest.json"
        manifest = json.loads(mp.read_text())
        manifest["progress_branch"] = {"enabled": True}
        mp.write_text(json.dumps(manifest, indent=2))
        out = json.loads(run(self.root, "pending", "--json").stdout)
        self.assertEqual(out["artifacts"], [])                                # no published page: nothing
        manifest["full_progress_artifact"]["url"] = "https://claude.ai/artifact/old"
        manifest["full_progress_artifact"]["published_sha256"] = "a" * 64
        mp.write_text(json.dumps(manifest, indent=2))
        out = json.loads(run(self.root, "pending", "--json").stdout)
        self.assertEqual(len(out["artifacts"]), 1)
        item = out["artifacts"][0]
        self.assertTrue(item["pointer"])
        self.assertIn("progress", Path(item["path"]).read_text())
        r = run(self.root, "mark-published", "full-progress", "--url", "https://claude.ai/artifact/old")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(run(self.root, "pending", "--json").stdout)["artifacts"], [])


if __name__ == "__main__":
    unittest.main()
