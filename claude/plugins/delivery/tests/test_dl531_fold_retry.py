"""DL531: the watcher retries a pending release fold with a growing delay, up to 24 hours.

Run:  python3 -I claude/plugins/delivery/tests/test_dl531_fold_retry.py
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import delivery_watch as W  # noqa: E402
import delivery_ledger as L  # noqa: E402
from test_ds334_release_fold import Sh, ON  # noqa: E402

T0 = datetime(2026, 12, 9, 16, 0, tzinfo=timezone.utc)


def setup(sh, fold=None):
    d = Path(tempfile.mkdtemp(prefix="dl531-"))
    (d / ".delivery").mkdir()
    train = {"id": "T1", "pr": 42, "release_no": 7, "state": "merged"}
    if fold:
        train["fold"] = fold
    L.update(d, lambda led: led["trains"].append(train))
    w = W.Watcher(d, sh=sh)
    w.cfg = ON
    w.clock = T0
    w.now = lambda: w.clock
    return w, d


def fold_of(w):
    return L.find_train(L.load(w.root), "T1").get("fold")


def kinds(w):
    return [e.get("kind") for e in L.load(w.root).get("events", [])]


class RetryTests(unittest.TestCase):
    def mk(self, sh, fold=None):
        w, d = setup(sh, fold)
        self.addCleanup(shutil.rmtree, d, True)
        return w

    def test_failed_fold_then_next_pass_succeeds(self):
        sh = Sh(fail=("fold.py",))
        w = self.mk(sh)
        self.assertEqual(w.release_fold(L.find_train(L.load(w.root), "T1")), "pending")
        self.assertEqual(fold_of(w)["state"], "pending")
        sh.fail = ()
        w.clock = T0 + timedelta(minutes=2, seconds=1)
        w.retry_folds()
        f = fold_of(w)
        self.assertEqual(f["state"], "pushed")
        self.assertEqual(f["retries"], 1)
        self.assertIn("fold.pushed", kinds(w))
        self.assertEqual(len(sh.pushes()), 1)

    def test_backoff_is_respected(self):
        sh = Sh(fail=("fold.py",))
        w = self.mk(sh)
        w.release_fold(L.find_train(L.load(w.root), "T1"))
        base = len(sh.folds())
        w.clock = T0 + timedelta(minutes=1)
        w.retry_folds()
        self.assertEqual(len(sh.folds()), base)            # too early
        w.clock = T0 + timedelta(minutes=2)
        w.retry_folds()
        self.assertEqual(len(sh.folds()), base + 1)
        self.assertEqual(fold_of(w)["retries"], 1)
        self.assertIn("fold.retry", kinds(w))
        w.clock += timedelta(minutes=9)                    # next wait is 10
        w.retry_folds()
        self.assertEqual(len(sh.folds()), base + 1)
        w.clock += timedelta(minutes=1)
        w.retry_folds()
        self.assertEqual(len(sh.folds()), base + 2)
        w.clock += timedelta(minutes=30)                   # third wait is 30
        w.retry_folds()
        self.assertEqual(len(sh.folds()), base + 3)
        w.clock += timedelta(minutes=59)                   # then hourly
        w.retry_folds()
        self.assertEqual(len(sh.folds()), base + 3)
        w.clock += timedelta(minutes=1)
        w.retry_folds()
        self.assertEqual(len(sh.folds()), base + 4)

    def test_cap_is_respected(self):
        sh = Sh(fail=("fold.py",))
        w = self.mk(sh)
        w.release_fold(L.find_train(L.load(w.root), "T1"))
        base = len(sh.folds())
        w.clock = T0 + timedelta(hours=24, minutes=1)
        w.retry_folds()
        self.assertEqual(len(sh.folds()), base)
        self.assertTrue(fold_of(w)["exhausted"])
        self.assertEqual(fold_of(w)["state"], "pending")
        self.assertIn("fold.exhausted", kinds(w))
        w.clock += timedelta(hours=5)
        w.retry_folds()
        self.assertEqual(len(sh.folds()), base)

    def test_pushed_and_none_are_not_retried(self):
        for state in ("pushed", "none"):
            sh = Sh()
            w = self.mk(sh, {"state": state, "at": L.iso(T0), "detail": ""})
            w.clock = T0 + timedelta(hours=3)
            w.retry_folds()
            self.assertEqual(sh.calls, [], state)

    def test_corrupt_object_gets_fsck_hint(self):
        class Bad(Sh):
            def run(self, argv, cwd=None, timeout=120):
                if argv[:2] == ["git", "checkout"]:
                    self.calls.append(argv)
                    return 1, "", "error: inflate: data stream error\nfatal: packed object is corrupt"
                return super().run(argv, cwd, timeout)
        w = self.mk(Bad())
        w.release_fold(L.find_train(L.load(w.root), "T1"))
        self.assertIn("run git fsck", fold_of(w)["detail"])
        ev = [e for e in L.load(w.root)["events"] if e.get("kind") == "fold.pending"][-1]
        self.assertIn("run git fsck", str(ev))


if __name__ == "__main__":
    unittest.main()
