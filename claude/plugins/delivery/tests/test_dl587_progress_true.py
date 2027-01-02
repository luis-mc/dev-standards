"""DL587 (DL-136, DL-138): task statuses from the ledger and git, and the drift check."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from _helpers import L, make_root
import delivery_progress as P
import test_watch as T
import delivery_watch as W

TASKS = [
    {"id": "R1", "release": 1, "status": "Running"},
    {"id": "A", "status": "Running", "rides": "R1"},
    {"id": "B", "status": "Needs you", "rides": "R1"},
    {"id": "C", "status": "Live", "rides": "R1"},
    {"id": "D", "status": "Dropped", "rides": "R1"},
    {"id": "X", "status": "To do"},
]
NO_GIT = ({}, set())


def train(**kw):
    t = {"id": "T1", "release_no": 1, "state": "merged", "merged_at": "2026-10-14T10:00:00Z",
         "cargo": [{"task": "A"}, {"task": "X"}], "smoke": {"state": None}}
    t.update(kw)
    return t


def wants(trains, cfg=None, manifest=None, installs=(), tasks=TASKS, git=NO_GIT):
    led = {"trains": trains, "installs": list(installs), "agents": []}
    return {r["task"]: r["want"] for r in P.wants("/nonexistent", led=led, tasks=[dict(t) for t in tasks],
                                                   manifest=manifest or {}, cfg=cfg or {}, git=git)}


class FactsTests(unittest.TestCase):
    def test_merge_with_smoke_pending_is_built_for_release_cargo_and_riders(self):
        got = wants([train()])
        self.assertEqual(got, {"R1": "Built", "A": "Built", "B": "Built", "X": "Built"})   # C is Live, D Dropped

    def test_smoke_pass_or_no_deploy_is_live(self):
        self.assertEqual(set(wants([train(smoke={"state": "pass"})]).values()), {"Live"})
        no_deploy = {"smoke": {"required": False, "reason": "ships a library"}}
        self.assertEqual(wants([train()], cfg=no_deploy)["R1"], "Live")

    def test_manifest_merged_status_built_holds_until_a_fact_says_out(self):
        no_deploy = {"smoke": {"required": False, "reason": "ships a library"}}
        self.assertEqual(wants([train()], cfg=no_deploy, manifest={"merged_status": "Built"})["R1"], "Built")
        self.assertEqual(wants([train(live_at="2026-10-14T11:00:00Z")], cfg=no_deploy,
                               manifest={"merged_status": "Built"})["R1"], "Live")

    def test_install_reaches_the_release(self):
        cfg = {"smoke": {"required": False, "reason": "installed package"}, "install_state_files": [{"product": "p", "path": "x"}]}
        old = {"product": "p", "version": "1.0.0", "state": "done", "ended": "2026-10-14T09:00:00Z"}
        new = {"product": "p", "version": "1.2.0", "state": "done", "ended": "2026-10-14T11:00:00Z"}
        self.assertEqual(wants([train(version="1.2.0")], cfg=cfg, installs=[old])["R1"], "Built")
        self.assertEqual(wants([train(version="1.2.0")], cfg=cfg, installs=[new])["R1"], "Live")

    def test_never_backwards_and_unmerged_train_gives_nothing(self):
        tasks = [{"id": "R1", "release": 1, "status": "Live"}, {"id": "A", "status": "Live", "rides": "R1"}]
        self.assertEqual(wants([train(smoke={"state": None})], tasks=tasks), {})
        self.assertEqual(wants([train(state="ci", merged_at=None)]), {})

    def test_merge_and_tag_done_by_hand(self):
        got = wants([], git=({"X": "origin/X-fix"}, set()))
        self.assertEqual(got, {"X": "Live"})
        tasks = [dict(TASKS[0], tag="v1")] + TASKS[1:3]
        self.assertEqual(wants([], tasks=tasks, git=({}, {"v1"})), {"R1": "Live", "A": "Live", "B": "Live"})
        self.assertEqual(wants([], tasks=tasks, git=({}, set())), {})
        cfg = {"install_state_files": [{"product": "p", "path": "x"}]}       # tagged, not installed yet
        self.assertEqual(wants([], tasks=tasks, git=({}, {"v1"}), cfg=cfg)["R1"], "Built")


class DriftTests(unittest.TestCase):
    def test_drift_names_rows_and_the_fix(self):
        root = make_root()
        lines = P.drift(root, led={"trains": [train()], "installs": [], "agents": []}, tasks=[dict(t) for t in TASKS],
                        manifest={}, cfg={}, git=NO_GIT)
        self.assertIn("A is Running; the ledger and git say Built", lines[0])
        self.assertTrue(lines[-1].startswith("fix: python3 "))
        self.assertTrue(lines[-1].endswith(' sync'))

    def test_lock_failure_is_listed_and_clean_is_silent(self):
        root = make_root()
        self.assertEqual(P.drift(root, led={"trains": [], "agents": []}, tasks=[], manifest={}, cfg={}, git=NO_GIT), [])
        f = root / ".claude" / "artifacts-record.lock-failed"
        f.parent.mkdir()
        f.write_text(json.dumps({"at": "2026-10-14T10:00:00+00:00", "message": "the record is locked"}))
        lines = P.drift(root, led={"trains": [], "agents": []}, tasks=[], manifest={}, cfg={}, git=NO_GIT)
        self.assertIn("a record write failed at 2026-10-14", lines[0])


RECORD = Path(__file__).resolve().parents[2] / "docs" / "scripts" / "project_artifacts.py"


def run_record(root, *args):
    return subprocess.run([sys.executable, str(RECORD), *args], cwd=str(root), capture_output=True, text=True)


class WatcherWritesStatusTests(unittest.TestCase):
    def setUp(self):
        self.root = make_root({"ledger_retention_days": 0, "smoke": {"required": False, "reason": "library"}})
        subprocess.run(["git", "init", "-q", "-b", "main"], cwd=self.root, check=True)
        subprocess.run(["git", "-c", "user.email=a@b", "-c", "user.name=n", "commit", "-q", "--allow-empty", "-m", "i"],
                       cwd=self.root, check=True)
        for cmd in (["init", "--project", "Demo", "--project-prefix", "DM"],
                    ["task-add", "--owner", "project", "--item", "Rel", "--detail", "d", "--release", "--status", "Running",
                     "--phase", "agents=09:00-10:00", "--phase", "join=10:00-10:10", "--phase", "ci=10:10-10:20",
                     "--phase", "merge=10:20-10:30"],
                    ["task-add", "--owner", "project", "--item", "Work", "--detail", "d", "--expected", "05 Jan ~10:00",
                     "--status", "Running", "--rides", "RELEASE-1"]):
            self.assertEqual(run_record(self.root, *cmd).returncode, 0)
        T.seed(self.root, [{"branch": "release/1", "pr": 5, "state": "merged", "release_no": 1,
                            "merged_at": "2026-10-14T10:00:00Z", "cargo": [{"task": "DM2"}]}])

    def statuses(self):
        reg = json.loads((self.root / "docs" / "project" / "registry.json").read_text())
        return {t["id"]: t["status"] for t in reg["tasks"]}

    def test_merged_train_sets_statuses_once(self):
        lines = []
        w = W.Watcher(self.root, sh=T.FakeShell({}), now=lambda: T.NOW, out=lines.append, ci_runs=False)
        w.pass_record()
        self.assertEqual(self.statuses(), {"DM1": "Live", "DM2": "Live"})
        before = (self.root / "docs" / "project" / "registry.json").read_bytes()
        w.pass_record()                                                     # idempotent: nothing to write
        self.assertEqual((self.root / "docs" / "project" / "registry.json").read_bytes(), before)
        self.assertEqual([e["kind"] for e in L.load(self.root)["events"]].count("record.synced"), 1)

    def test_failed_write_is_reported_not_swallowed(self):
        lines = []
        real = P.apply
        P.apply = lambda root, rows, run=None: (1, "locked")
        try:
            w = W.Watcher(self.root, sh=T.FakeShell({}), now=lambda: T.NOW, out=lines.append, ci_runs=False)
            w.pass_record()
            w.pass_record()
        finally:
            P.apply = real
        self.assertEqual(len([x for x in lines if "RECORD WRITE FAILED" in x]), 1)
        self.assertEqual([e["kind"] for e in L.load(self.root)["events"]].count("record.failed"), 1)
        self.assertEqual(self.statuses(), {"DM1": "Running", "DM2": "Running"})


if __name__ == "__main__":
    unittest.main()
