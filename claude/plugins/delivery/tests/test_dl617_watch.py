"""DL617: no model wake for green news in auto mode, batched quiet news, default estimates extended by code,
and the four shipped ci.yml templates without a pull-request path filter."""
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE.parent / "templates" / "shared" / "scripts" / "delivery"))
import delivery_wake as DW  # noqa: E402

T0 = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)


def mkroot(cfg=None):
    root = Path(tempfile.mkdtemp(prefix="dl617-"))
    (root / ".delivery").mkdir()
    if cfg is not None:
        (root / ".delivery" / "config.json").write_text(json.dumps(cfg))
    return root


class GreenIsSilentInAuto(unittest.TestCase):
    def test_classify(self):
        for t in ("CI green (2 runs) PR #4 a/b abc", "EVENT train.green T1"):
            self.assertEqual(DW.classify(t, "auto")[1], False, t)
            self.assertEqual(DW.classify(t, "manual")[1], True, t)
        for t in ("CI red: unit PR #4 a abc", "EVENT train.red T1", "EVENT merge.failed T1", "READY T1"):
            self.assertTrue(DW.classify(t, "auto")[1], t)

    def test_writer_uses_the_config(self):
        for mode, want in (("auto", False), ("manual", True)):
            root = mkroot({"watcher": {"merge_mode": mode}})
            DW.append_events(root, ["CI green (1 runs) PR #1 x abc"], T0)
            self.assertEqual(DW.read_events(root)[0]["wake"], want, mode)
            shutil.rmtree(root)
        root = mkroot()                               # no config: auto is the default
        DW.append_events(root, ["CI green (1 runs) PR #1 x abc"], T0)
        self.assertFalse(DW.read_events(root)[0]["wake"])
        shutil.rmtree(root)


class BatchedNews(unittest.TestCase):
    def setUp(self):
        self.root = mkroot({"wake": {"batch_min": 10}})
        DW.set_mark(self.root, "s", 0)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def read(self, minutes):
        return DW.do_read_events(self.root, "s", now=T0 + timedelta(minutes=minutes))

    def test_young_quiet_news_waits_then_comes_together(self):
        DW.append_events(self.root, ["QUIET T1 nothing for 20 min"], T0)
        DW.append_events(self.root, ["NO PUSH T2 nothing on origin"], T0 + timedelta(minutes=3))
        self.assertEqual(self.read(5), [])
        self.assertEqual(DW.get_mark(self.root, "s"), 0)        # held, not lost
        got = self.read(11)
        self.assertEqual([e["seq"] for e in got], [1, 2])
        self.assertEqual(self.read(12), [])

    def test_urgent_news_takes_the_batch_with_it(self):
        DW.append_events(self.root, ["QUIET T1 x"], T0)
        DW.append_events(self.root, ["CI red: unit PR #1 a abc"], T0 + timedelta(minutes=1))
        self.assertEqual([e["seq"] for e in self.read(2)], [1, 2])

    def test_non_waking_rows_do_not_block(self):
        DW.append_events(self.root, ["EVENT train.merged T1"], T0)
        self.assertEqual(self.read(1), [])
        self.assertEqual(DW.get_mark(self.root, "s"), 1)


class Sh:
    def __init__(self):
        self.calls = []

    def run(self, cmd, cwd=None, timeout=None):
        self.calls.append(cmd)
        return 0, ""


class DefaultEstimateExtended(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="dl617-"))
        rec = self.root / "docs" / "project"
        rec.mkdir(parents=True)
        (self.root / ".delivery").mkdir()
        (self.root / "claude" / "plugins").mkdir(parents=True)
        try:
            (self.root / "claude" / "plugins" / "docs").symlink_to(ROOT / "claude" / "plugins" / "docs")
        except OSError:
            shutil.copytree(ROOT / "claude" / "plugins" / "docs" / "scripts",
                            self.root / "claude" / "plugins" / "docs" / "scripts",
                            ignore=shutil.ignore_patterns("__pycache__"))
        (self.root / "scripts").mkdir()
        (self.root / "scripts" / "project_artifacts.py").write_text("print('x')\n")
        (rec / "manifest.json").write_text(json.dumps({"timezone": "UTC"}))
        self.rec = rec
        self.clock = [datetime(2026, 12, 17, 12, 5, tzinfo=timezone.utc)]
        self.sh = Sh()
        self.w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def tasks(self, rows):
        (self.rec / "registry.json").write_text(json.dumps({"tasks": rows}))

    def row(self, i, basis):
        return {"id": i, "status": "Running", "item": "x", "expected": "17 Dec ~12:00", "expected_basis": basis}

    def ledger(self, minutes):
        agents = [{"id": "a%d" % i, "state": "done", "where": "cloud",
                   "started": "2026-12-01T10:00:00Z",
                   "finished_at": (datetime(2026, 12, 1, 10, 0) + timedelta(minutes=m)).strftime("%Y-%m-%dT%H:%M:%SZ")}
                  for i, m in enumerate(minutes)]
        (self.root / ".delivery" / "ledger.json").write_text(json.dumps({"agents": agents, "events": []}))

    def test_default_expected_is_extended_from_measured_p75_with_no_wake(self):
        self.ledger([20, 30, 40, 50])                       # p75 = 40
        self.tasks([self.row("DL1", "default ETA, study: 20 min")])
        self.assertEqual(self.w.overdue_sweep(), [])
        cmd = self.sh.calls[0]
        self.assertEqual(cmd[2:5], ["set-task-status", "DL1", "Running"])
        self.assertEqual(cmd[cmd.index("--expected") + 1], "17 Dec ~12:45")
        self.assertIn("measured p75 40 min", cmd[cmd.index("--basis") + 1])

    def test_no_history_doubles_the_default(self):
        self.tasks([self.row("DL1", "default ETA, study: 20 min")])
        self.assertEqual(self.w.overdue_sweep(), [])
        cmd = self.sh.calls[0]
        self.assertEqual(cmd[cmd.index("--expected") + 1], "17 Dec ~12:45")   # 12:05 + 40 min

    def test_real_estimates_wake_once_for_the_whole_group(self):
        self.tasks([self.row("DL1", "waits on CI"), self.row("DL2", "waits on CI"), self.row("DL3", "")])
        news = self.w.overdue_sweep()
        self.assertEqual(len(news), 1)
        self.assertTrue(news[0].startswith("OVERDUE 3 tasks: DL1 (17 Dec ~12:00), DL2"))
        self.assertEqual(self.sh.calls, [])

    def test_an_extended_task_that_is_late_again_wakes(self):
        self.tasks([self.row("DL1", "auto: measured p75 40 min")])
        self.assertEqual(len(self.w.overdue_sweep()), 1)

    def test_failed_write_falls_back_to_a_wake(self):
        self.sh.run = lambda cmd, cwd=None, timeout=None: (1, "")
        self.tasks([self.row("DL1", "default ETA, study: 20 min")])
        self.assertEqual(len(self.w.overdue_sweep()), 1)


class CiTemplates(unittest.TestCase):
    def test_no_pull_request_path_filter_in_any_shipped_ci_yml(self):
        import ci_areas_check as C   # the plugin's own rule (DL-116)
        base = HERE.parent / "adapters" / "github-actions"
        files = sorted(base.glob("*/workflows/ci.yml"))
        self.assertEqual({f.parent.parent.name for f in files}, {"ts", "go", "rust", "dotnet"})
        for f in files:
            text = f.read_text(encoding="utf-8")
            self.assertEqual(C.pr_filters(text), [], f.parent.parent.name)
            self.assertNotIn("\n    paths:", text, f.parent.parent.name)
            self.assertEqual(C.findings(text, "ci.yml"), [])
            self.assertIn("docs/**", text)                  # the push filter stays for ci_skip_check.py


if __name__ == "__main__":
    unittest.main()
