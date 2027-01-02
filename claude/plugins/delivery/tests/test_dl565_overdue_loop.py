"""DL565 (D461), DL579: an overdue task wakes the session at Expected + 5 minutes, once per Expected value. It never changes a status."""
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
import delivery_wake as DW  # noqa: E402


class Sh:
    def __init__(self):
        self.calls = []

    def run(self, cmd, cwd=None, timeout=None):
        self.calls.append(cmd)
        return 0, "x: overdue-sweep DL1"


class OverdueLoop(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="dl565-"))
        rec = self.root / "docs" / "project"
        rec.mkdir(parents=True)
        (self.root / "claude" / "plugins").mkdir(parents=True)
        try:
            (self.root / "claude" / "plugins" / "docs").symlink_to(ROOT / "claude" / "plugins" / "docs")
        except OSError:                           # Windows without the symlink privilege
            shutil.copytree(ROOT / "claude" / "plugins" / "docs" / "scripts",
                            self.root / "claude" / "plugins" / "docs" / "scripts",
                            ignore=shutil.ignore_patterns("__pycache__"))
        (self.root / "scripts").mkdir()
        (self.root / "scripts" / "project_artifacts.py").write_text("print('x')\n")
        (rec / "manifest.json").write_text(json.dumps({"timezone": "UTC"}))
        self.rec = rec
        self.clock = [datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)]
        self.sh = Sh()
        self.w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})

    def set_expected(self, exp):
        (self.rec / "registry.json").write_text(json.dumps(
            {"tasks": [{"id": "DL1", "status": "Running", "item": "x", "expected": exp}]}))

    def at(self, minute):
        self.clock[0] = datetime(2026, 12, 17, 12, minute, tzinfo=timezone.utc)

    def test_wakes_once_at_five_minutes_and_rearms_on_a_new_expected(self):
        self.set_expected("17 Dec ~12:00")
        self.at(4)
        self.assertEqual(self.w.overdue_sweep(), [])
        self.at(5)
        news = self.w.overdue_sweep()
        self.assertEqual(len(news), 1)
        self.assertTrue(news[0].startswith("OVERDUE DL1 expected 17 Dec ~12:00: late is not Needs you"))
        self.assertIn("set-task-status DL1 <status> --expected ... --basis ...", news[0])
        self.at(6)
        self.assertEqual(self.w.overdue_sweep(), [])          # once per Expected value
        self.assertEqual(self.sh.calls, [])                   # no subprocess at all
        self.set_expected("17 Dec ~12:30")
        self.at(36)
        self.assertEqual(len(self.w.overdue_sweep()), 1)       # the new Expected re-armed it

    def test_checked_at_most_once_a_minute(self):
        self.set_expected("17 Dec ~12:00")
        self.at(5)
        self.w.overdue_sweep()
        self.set_expected("17 Dec ~11:00")
        self.assertEqual(self.w.overdue_sweep(), [])

    def test_still_late_at_ten_minutes_runs_no_sweep_and_moves_nothing(self):
        self.set_expected("17 Dec ~12:00")
        self.at(5)
        self.w.overdue_sweep()
        self.at(10)
        self.assertEqual(self.w.overdue_sweep(), [])
        self.assertEqual(self.sh.calls, [])

    def test_wake_threshold_is_five(self):
        sys.path.insert(0, str(ROOT / "claude" / "plugins" / "docs" / "scripts"))
        import artifact_hourly as H
        self.assertFalse(hasattr(H, 'OVERDUE_MOVE_MINUTES'))
        self.assertEqual(H.OVERDUE_WAKE_MINUTES, 5)


if __name__ == "__main__":
    unittest.main()
