"""DL547: --read-events never replays old events: a session with no mark starts at the newest event,
and events another session claimed, or older than a day, are skipped."""
import json
import shutil
import unittest
from datetime import timedelta

from test_dl477_writer import make_root
import delivery_wake as DW


class NoReplay(unittest.TestCase):
    def setUp(self):
        self.root = make_root()
        self.addCleanup(shutil.rmtree, self.root, True)

    def seqs(self, session, now=None):
        return [e["seq"] for e in DW.do_read_events(self.root, session, now=now)]

    def test_no_mark_starts_at_the_newest_event(self):
        DW.append_events(self.root, ["READY T%d b s: x" % i for i in range(30)])
        self.assertEqual(self.seqs("new"), [])
        self.assertEqual(DW.get_mark(self.root, "new"), 30)
        DW.append_events(self.root, ["EVENT agent.needs_you T9"])   # DL617: NO PUSH is batch news now
        self.assertEqual(self.seqs("new"), [31])

    def test_no_mark_on_an_empty_log_reads_the_first_event(self):
        self.assertEqual(self.seqs("new"), [])
        DW.append_events(self.root, ["READY T1 b s: x"])
        self.assertEqual(self.seqs("new"), [1])

    def test_events_another_session_claimed_are_skipped(self):
        DW.set_mark(self.root, "A", 0)
        DW.append_events(self.root, ["READY T1 b s: x", "READY T2 b s: x", "READY T3 b s: x"])
        self.assertEqual(DW.claim(self.root, 2, "B"), (True, "B"))
        self.assertEqual(DW.claim(self.root, 3, "A"), (True, "A"))
        self.assertEqual(self.seqs("A"), [1, 3])
        self.assertEqual(DW.get_mark(self.root, "A"), 3)

    def test_day_old_events_are_skipped_and_the_mark_moves_past_them(self):
        DW.set_mark(self.root, "A", 0)
        DW.append_events(self.root, ["READY T1 b s: x", "READY T2 b s: x"])
        later = DW.utcnow() + timedelta(hours=DW.READ_MAX_AGE_H, minutes=1)
        self.assertEqual(self.seqs("A", now=later), [])
        self.assertEqual(DW.get_mark(self.root, "A"), 2)

    def test_the_cap_still_counts_only_returned_events(self):
        DW.set_mark(self.root, "A", 0)
        DW.append_events(self.root, ["READY T%d b s: x" % i for i in range(25)])
        for seq in range(1, 6):
            DW.claim(self.root, seq, "B")
        self.assertEqual(self.seqs("A"), list(range(6, 26)))

    def test_cli_read_events_with_no_mark_prints_nothing(self):
        import subprocess, sys
        from _helpers import SCRIPTS
        from pathlib import Path
        DW.append_events(self.root, ["READY T1 b s: x"])
        r = subprocess.run([sys.executable, str(Path(SCRIPTS) / "delivery_wake.py"), "--root", str(self.root),
                            "--read-events", "--session", "fresh"], capture_output=True, text=True, timeout=60)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, ""))
        self.assertEqual(json.loads((self.root / ".delivery/state/marks/fresh.json").read_text())["seq"], 1)


if __name__ == "__main__":
    unittest.main()
