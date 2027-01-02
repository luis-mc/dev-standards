"""DL443 (D399): the watcher finds lost cloud agents, head mismatches and rows that need the owner."""
import sys
import unittest
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_watch as T   # noqa: E402
import delivery_ledger as L   # noqa: E402

NOW = T.NOW
SHA = T.SHA
OLD = T.OLD
MAIN = "c" * 40


def ago(minutes):
    return L.iso(NOW - timedelta(minutes=minutes))


def row(**kw):
    a = {"task": "DL9", "where": "cloud", "id": "trig_1", "branch": "DL9-x", "state": "running",
         "started": ago(20), "eta": {"breakdown": {"setup": 2, "work": 60, "checks": 5}}}
    a.update(kw)
    return a


def go(agent, remote=None, cfg=None, ancestor=True, report=None, commit_at=None, registry=False):
    root = T.make_root(cfg or {})
    if registry:
        p = Path(root) / "docs" / "project" / "registry.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('{"tasks": []}', encoding="utf-8")
    T.seed(root, agents=[agent])

    def merge_base(argv):
        if argv[3:5] == [OLD, SHA]:       # the head-mismatch check: reported head vs origin head
            return (0 if ancestor else 1), ""
        return 1, ""                      # the merged check: not merged
    routes = {
        ("git", "ls-remote"): (0, ("%s\trefs/heads/DL9-x\n" % remote) if remote else ""),
        ("git", "symbolic-ref"): (0, "origin/main\n"),
        ("git", "fetch"): (0, ""),
        ("git", "rev-parse"): (0, MAIN + "\n"),
        ("git", "merge-base"): merge_base,
        ("git", "ls-tree"): (0, "docs/work/reports/DL9.md\n" if report else ""),
        ("git", "show"): (0, report or ""),
        ("git", "log"): (0, (commit_at or ago(30)) + "\n"),
        ("gh", "api"): (1, ""),
    }
    sh = T.FakeShell(routes)
    T.watcher(root, sh).pass_agents()
    led = L.load(root)
    return led["agents"][0], [e["kind"] for e in led["events"]], led, sh


class LostTests(unittest.TestCase):
    def test_lost_after_15_min(self):
        a, kinds, _, _ = go(row(started=ago(15)))
        self.assertEqual(a["state"], "lost")
        self.assertIn("agent.lost", kinds)
        self.assertIn("no push", a["close_reason"])

    def test_not_lost_before_15_min(self):
        a, kinds, _, _ = go(row(started=ago(14)))
        self.assertEqual(a["state"], "running")
        self.assertNotIn("agent.lost", kinds)

    def test_no_branch_is_not_judged(self):
        a, kinds, _, sh = go(row(branch=None, started=ago(120)))
        self.assertEqual(a["state"], "running")
        self.assertNotIn("agent.lost", kinds)
        self.assertFalse([c for c in sh.calls if c[:2] == ["git", "ls-remote"]])

    def test_branch_on_origin_is_not_lost(self):
        a, kinds, _, _ = go(row(started=ago(120)), remote=SHA)
        self.assertNotEqual(a["state"], "lost")
        self.assertNotIn("agent.lost", kinds)

    def test_local_row_is_not_judged(self):
        a, kinds, _, _ = go(row(where="local", started=ago(120)))
        self.assertNotEqual(a["state"], "lost")

    def test_config_value_respected(self):
        cfg = {"watcher": {"lost_after_min": 30}}
        a, _, _, _ = go(row(started=ago(20)), cfg=cfg)
        self.assertEqual(a["state"], "running")
        a, kinds, _, _ = go(row(started=ago(30)), cfg=cfg)
        self.assertEqual(a["state"], "lost")
        self.assertIn("agent.lost", kinds)


class HeadMismatchTests(unittest.TestCase):
    def test_head_mismatch_is_flagged(self):
        a, kinds, _, _ = go(row(head_sha=OLD), remote=SHA, ancestor=False)
        self.assertIn("agent.head_mismatch", kinds)
        self.assertEqual(a["head_sha"], SHA)

    def test_normal_push_is_no_mismatch(self):
        _, kinds, _, _ = go(row(head_sha=OLD), remote=SHA, ancestor=True)
        self.assertNotIn("agent.head_mismatch", kinds)

    def test_same_head_is_no_mismatch(self):
        _, kinds, _, _ = go(row(head_sha=SHA), remote=SHA)
        self.assertNotIn("agent.head_mismatch", kinds)


class NeedsYouTests(unittest.TestCase):
    def test_not_ready_report_writes_needs_you(self):
        a, kinds, led, _ = go(row(head_sha=SHA), remote=SHA, report="body\nNOT READY: tests fail\n")
        self.assertEqual((a["state"], a["done_by"]), ("done", "report-not-ready"))
        self.assertIn("agent.needs_you", kinds)
        ev = [e for e in led["events"] if e["kind"] == "agent.needs_you"][0]
        self.assertIn("DL9", ev["ref"])
        self.assertIn("NOT READY: tests fail", ev["ref"])
        self.assertEqual(a["needs_you_reason"], "NOT READY: tests fail")

    def test_ready_report_writes_no_needs_you(self):
        _, kinds, _, _ = go(row(head_sha=SHA), remote=SHA, report="body\nREADY\n")
        self.assertNotIn("agent.needs_you", kinds)

    def test_session_closed_not_ready_row(self):
        a, kinds, _, _ = go(row(state="done", result="not-ready", done_by="session", done_at=ago(5), head_sha=SHA))
        self.assertIn("agent.needs_you", kinds)

    def test_ended_with_no_push(self):
        a, kinds, led, _ = go(row(state="done", done_at=ago(5)))
        ev = [e for e in led["events"] if e["kind"] == "agent.needs_you"]
        self.assertEqual(len(ev), 1)
        self.assertIn("no push", ev[0]["ref"])

    def test_old_closed_row_stays_quiet(self):
        _, kinds, _, _ = go(row(state="done", result="not-ready", done_at=ago(60 * 48), head_sha=SHA))
        self.assertNotIn("agent.needs_you", kinds)

    def test_needs_you_is_written_once(self):
        root = T.make_root()
        T.seed(root, agents=[row(state="done", result="not-ready", done_at=ago(5), head_sha=SHA)])
        w = T.watcher(root, T.FakeShell({}))
        w.pass_agents()
        w.pass_agents()
        kinds = [e["kind"] for e in L.load(root)["events"]]
        self.assertEqual(kinds.count("agent.needs_you"), 1)

    def test_task_status_set_when_record_exists(self):
        _, _, _, sh = go(row(state="done", result="not-ready", done_at=ago(5), head_sha=SHA), registry=True)
        calls = [c for c in sh.calls if "set-task-status" in c]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][-5:-2], ["set-task-status", "DL9", "Needs you"])
        self.assertEqual(calls[0][-2], "--reason")        # DL579: Needs you always carries a reason

    def test_no_task_status_without_record(self):
        _, _, _, sh = go(row(state="done", result="not-ready", done_at=ago(5), head_sha=SHA))
        self.assertFalse([c for c in sh.calls if "set-task-status" in c])


if __name__ == "__main__":
    unittest.main()
