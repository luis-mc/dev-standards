"""DL575: the ledger is written only when something changed, answered questions expire, the watcher beats in its own
file, and one agent pass makes one write."""
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from _helpers import L, make_root
import delivery_watch as W
import hooklib as H
import hook_post_tool as P

NOW = datetime(2026, 10, 14, 12, 0, tzinfo=timezone.utc)


def ago(days=0, minutes=0, now=None):
    return L.iso((now or L.utcnow()) - timedelta(days=days, minutes=minutes))


def question(n, days, answered=True):
    return {"id": "Q%d" % n, "text": "t", "asked_at": ago(days), "answered_at": ago(days) if answered else None, "blocks": []}


class DeadShell:
    def run(self, argv, cwd=None, timeout=120):
        return 1, "", "offline"


class Writes:
    """Counts real ledger writes."""

    def __enter__(self):
        self.n, real = 0, L.write_atomic

        def counted(root, data):
            self.n += 1
            real(root, data)
        self.p = mock.patch.object(L, "write_atomic", counted)
        self.p.start()
        return self

    def __exit__(self, *a):
        self.p.stop()


class PruneQuestions(unittest.TestCase):
    def test_old_answered_go_recent_open_and_highest_stay(self):
        led = {"owner_questions": [question(1, 40), question(2, 40, answered=False), question(3, 2), question(4, 40)]}
        L.prune(led, 14)
        self.assertEqual([q["id"] for q in led["owner_questions"]], ["Q2", "Q3", "Q4"])
        P.rec_question(led | {"events": []}, {"tool_input": {"questions": [{"question": "new"}]}}, {}, L.iso())
        self.assertEqual(led["owner_questions"][-1]["id"], "Q5")

    def test_retention_zero_keeps_all(self):
        led = {"owner_questions": [question(1, 400), question(2, 400)]}
        self.assertEqual(L.prune(led, 0), 0)
        self.assertEqual(len(led["owner_questions"]), 2)


class SkipUnchanged(unittest.TestCase):
    def test_only_a_real_change_is_written(self):
        root = make_root()
        with Writes() as w:
            L.update(root, lambda led: L.add_event(led, "x"))
            self.assertEqual(w.n, 1)
            before = L.ledger_path(root).read_bytes()
            L.update(root, lambda led: None)
            self.assertEqual((w.n, L.ledger_path(root).read_bytes()), (1, before))

    def test_first_write_and_prune_only_write_happen(self):
        root = make_root()
        L.ledger_path(root).unlink(missing_ok=True)
        L.update(root, lambda led: None)
        self.assertTrue(L.ledger_path(root).exists())
        data = json.loads(L.ledger_path(root).read_text(encoding="utf-8"))
        data["owner_questions"] = [question(1, 40), question(2, 40)]
        L.write_atomic(root, data)
        L.update(root, lambda led: None)
        self.assertEqual([q["id"] for q in L.load(root)["owner_questions"]], ["Q2"])


class Heartbeat(unittest.TestCase):
    def row(self, pid, minutes, **kw):
        return {"pid": pid, "kind": "delivery_watch", "started": "s", "heartbeat_at": ago(minutes=minutes), **kw}

    def loaded(self, root):
        a = {w["pid"]: w for w in L.load(root)["watchers"]}
        self.assertEqual(a, {w["pid"]: w for w in H.load_ledger(str(root))["watchers"]})
        return a

    def test_newest_of_file_and_ledger_wins(self):
        root = make_root()
        L.update(root, lambda led: led["watchers"].extend([self.row(1, 15), self.row(2, 1), self.row(3, 5)]))
        L.write_beat(root, self.row(1, 0))        # new watcher: the file is newer
        L.write_beat(root, self.row(2, 30))       # an older version took the pid: the ledger is newer
        got = self.loaded(root)
        self.assertEqual([H.minutes_since(got[p]["heartbeat_at"], L.utcnow()) < 2 for p in (1, 2, 3)], [True, True, False])

    def test_ended_row_stays_ended_until_a_later_beat(self):
        root = make_root()
        L.write_beat(root, self.row(1, 5))
        L.update(root, lambda led: led["watchers"].append(self.row(1, 9, ended=ago(minutes=2))))
        self.assertTrue(self.loaded(root)[1].get("ended"))
        L.write_beat(root, self.row(1, 0))
        self.assertFalse(self.loaded(root)[1].get("ended"))

    def test_broken_beat_file_is_ignored(self):
        root = make_root()
        L.update(root, lambda led: None)
        L.write_beat(root, self.row(1, 0))
        L.beat_path(root, 2).write_text("{", encoding="utf-8")
        self.assertEqual(list(self.loaded(root)), [1])

    def test_ledger_row_is_refreshed_only_every_ten_minutes(self):
        root, clock = make_root({"ledger_retention_days": 0}), [NOW]
        w = W.Watcher(root, sh=DeadShell(), now=lambda: clock[0], ci_runs=False, out=lambda *_: None)
        counts = []
        with Writes() as c:
            for minute in range(0, 12):
                clock[0] = NOW + timedelta(minutes=minute)
                w.run_once("2026-10-14T12:00:00Z")
                counts.append(c.n)
        self.assertEqual(counts, [1] * 10 + [2] * 2)       # an idle cycle writes nothing
        self.assertEqual(self.loaded(root)[os.getpid()]["heartbeat_at"], L.iso(clock[0]))

    def test_old_beat_files_are_removed(self):
        root = make_root()
        L.write_beat(root, self.row(1, 60 * 30))
        W.Watcher(root, sh=DeadShell()).heartbeat("s")
        self.assertFalse(L.beat_path(root, 1).exists())


class Batch(unittest.TestCase):
    def setUp(self):
        self.root = make_root({"ledger_retention_days": 0})
        self.said = []
        self.w = W.Watcher(self.root, sh=DeadShell(), now=lambda: NOW, ci_runs=False, out=self.said.append)

    def agents(self, n):
        def fn(led):
            led["agents"] = [{"task": "T%d" % i, "id": "a%d" % i, "where": "local", "state": "running", "branch": None,
                              "started": ago(minutes=90, now=NOW)} for i in range(n)]
        L.update(self.root, fn)

    def test_many_agents_one_write_then_none(self):
        self.agents(20)
        self.w.heartbeat("s")
        with Writes() as c:
            self.w.run_once("s")
            self.assertEqual(c.n, 1)
            self.w.run_once("s")
            self.assertEqual(c.n, 1)
        led = L.load(self.root)
        self.assertTrue(all(a["last_checked"] and a["last_activity"] for a in led["agents"]))
        self.assertEqual(sum(e["kind"] == "agent.checked" for e in led["events"]), 20)

    def test_a_slow_pass_writes_before_its_end(self):
        with mock.patch.object(W, "BATCH_MAX_S", 0), Writes() as c, self.w.batched():
            self.w.mut(lambda led: L.add_event(led, "x"))
            self.assertEqual(c.n, 1)

    def test_one_bad_change_keeps_the_rest(self):
        with self.w.batched():
            self.w.mut(lambda led: L.add_event(led, "one"))
            self.w.mut(lambda led: led["agents"].append({"id": "no-task"}))      # refused by the write guard
            self.w.mut(lambda led: L.add_event(led, "two"))
        led = L.load(self.root)
        self.assertEqual(([e["kind"] for e in led["events"]], led["agents"]), (["one", "two"], []))
        self.assertTrue(any("refused" in s for s in self.said))

    def test_pending_changes_are_written_when_the_pass_is_interrupted(self):
        with self.assertRaises(KeyboardInterrupt), self.w.batched():
            self.w.mut(lambda led: L.add_event(led, "kept"))
            raise KeyboardInterrupt
        self.assertEqual([e["kind"] for e in L.load(self.root)["events"]], ["kept"])

    def test_a_hook_write_in_between_is_not_lost(self):
        self.agents(1)
        before = L.load(self.root)["agents"][0]
        with self.w.batched():
            self.w._apply_agent(0, before, {"state": "stalled"})
            L.update(self.root, lambda led: led["agents"][0].update(state="done"))
        self.assertEqual(L.load(self.root)["agents"][0]["state"], "done")


if __name__ == "__main__":
    unittest.main()
