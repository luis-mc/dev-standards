"""DL543: delivery_wake tells each ledger event once, even when the event cursor goes back."""
import json
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from _helpers import SCRIPTS  # noqa: F401  (puts scripts/ on sys.path)
import delivery_wake as DW

FAILED = {"at": "2026-12-10T10:00:00Z", "kind": "merge.failed", "ref": "T79 not mergeable", "by": "delivery_watch"}


class EventOnce(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="dl543-"))
        (self.root / ".delivery").mkdir()
        (self.root / ".delivery" / "ledger.json").write_text(json.dumps({"agents": [], "events": [FAILED]}))
        self.addCleanup(shutil.rmtree, self.root, True)

    def wake(self, state=None):
        if state is not None:
            p = self.root / ".delivery" / "state" / "wake.json"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(state))
        w = DW.Wake(self.root, now=lambda: datetime(2026, 12, 10, 11, tzinfo=timezone.utc), cfg={"wake": {}})
        news = w.events(w.ledger())
        w.save()
        DW.append_events(self.root, news)
        return news

    def test_told_once_when_the_cursor_goes_back(self):
        old = {"event_cursor": "2026-12-10T09:00:00Z", "event_seen": []}
        self.assertEqual(self.wake(old), ["EVENT merge.failed T79 not mergeable"])
        self.assertEqual(self.wake(), [])
        self.assertEqual(self.wake(dict(old)), [])     # another process saved an older cursor: not told again
        evs = DW.read_events(self.root)
        self.assertEqual(len(evs), 1)
        self.assertEqual(evs[0]["event"], DW.event_key(FAILED))

    def test_told_once_when_wake_json_is_lost(self):
        self.wake({"event_cursor": "2026-12-10T09:00:00Z"})
        (self.root / ".delivery" / "state" / "wake.json").unlink()
        self.assertEqual(self.wake({"event_cursor": "2026-12-10T09:00:00Z"}), [])

    def test_a_new_event_is_still_told(self):
        self.wake({"event_cursor": "2026-12-10T09:00:00Z"})
        again = dict(FAILED, at="2026-12-10T10:30:00Z")
        (self.root / ".delivery" / "ledger.json").write_text(json.dumps({"agents": [], "events": [FAILED, again]}))
        self.assertEqual(self.wake(), ["EVENT merge.failed T79 not mergeable"])


if __name__ == "__main__":
    unittest.main()
