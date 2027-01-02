"""DL477: one writer per repo, the events file, per-session marks, claims, the no-push fix, the waiting text."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from _helpers import SCRIPTS
import delivery_wake as DW
import test_wake as TW


def make_root():
    tmp = Path(tempfile.mkdtemp(prefix="writer-"))
    (tmp / ".delivery" / "state").mkdir(parents=True)
    (tmp / ".delivery" / "ledger.json").write_text('{"agents": [], "events": []}')
    return tmp


def wait_for(cond, timeout=20.0, step=0.05):
    """Poll a real condition; stop at the timeout and let the caller's assert fail."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            if cond():
                return True
        except (OSError, ValueError):
            pass
        time.sleep(step)  # test-cost: allow the poll interval of the bounded wait itself
    return False


def writer_cmd(root, every=1):
    return [sys.executable, str(Path(SCRIPTS) / "delivery_wake.py"), "--root", str(root), "--writer",
            "--no-takeover", "--every", str(every)]


class WriterTest(unittest.TestCase):
    def setUp(self):
        self.root = make_root()
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            if p.poll() is None:
                p.kill()
            p.wait()
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def start(self):
        p = subprocess.Popen(writer_cmd(self.root), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.procs.append(p)
        return p

    def test_two_writers_started_together_leave_one(self):
        a, b = self.start(), self.start()
        wait_for(lambda: a.poll() is not None or b.poll() is not None)
        alive = [p for p in (a, b) if p.poll() is None]
        self.assertEqual(len(alive), 1)
        dead = [p for p in (a, b) if p.poll() is not None][0]
        self.assertEqual(dead.returncode, 0)
        self.assertEqual(dead.stdout.read(), b"")
        lock = json.loads((self.root / ".delivery/state/writer.lock").read_text())
        self.assertEqual(lock["pid"], alive[0].pid)

    def test_killed_writers_stale_lock_is_taken_over(self):
        a = self.start()
        lock_file = self.root / ".delivery/state/writer.lock"
        wait_for(lambda: lock_file.exists() and json.loads(lock_file.read_text() or "{}").get("pid") == a.pid)
        a.kill()
        a.wait()
        self.assertFalse(DW.pid_alive(a.pid))
        lock_file = self.root / ".delivery/state/writer.lock"
        self.assertEqual(json.loads(lock_file.read_text())["pid"], a.pid)
        b = self.start()
        wait_for(lambda: json.loads(lock_file.read_text() or "{}").get("pid") == b.pid)
        self.assertIsNone(b.poll())
        self.assertEqual(json.loads(lock_file.read_text())["pid"], b.pid)

    def test_old_lock_of_a_live_process_is_stale(self):
        old = DW.iso(datetime.now(timezone.utc) - timedelta(seconds=400))
        DW.write_json_atomic(self.root / ".delivery/state/writer.lock", {"pid": os.getpid(), "at": old, "version": ""})
        self.assertFalse(DW.writer_live(self.root, 100))
        self.assertTrue(DW.writer_live(self.root, 300))
        self.assertTrue(DW.take_lock(self.root, 100, pid=os.getpid() + 1))

    def test_event_is_appended_once_with_the_next_seq(self):
        DW.append_events(self.root, ["READY T1 T1-a abc: ok"])
        DW.append_events(self.root, ["CI red: x PR #1 b c", "EVENT train.merged T9"])
        evs = DW.read_events(self.root)
        self.assertEqual([e["seq"] for e in evs], [1, 2, 3])
        self.assertEqual([e["kind"] for e in evs], ["verdict", "ci_red", "merged"])
        self.assertEqual([e["wake"] for e in evs], [True, True, False])
        self.assertEqual(len((self.root / ".delivery/state/events.jsonl").read_text().splitlines()), 3)
        self.assertEqual(evs[0]["text"], "READY T1 T1-a abc: ok")

    def test_two_sessions_each_read_every_wake_event_once(self):
        DW.set_mark(self.root, "A", 0)
        DW.set_mark(self.root, "B", 0)
        DW.append_events(self.root, ["READY T1 b s: x", "EVENT train.merged T2", "QUIET T3 b s: x"])
        a1 = [e["seq"] for e in DW.do_read_events(self.root, "A")]
        b1 = [e["seq"] for e in DW.do_read_events(self.root, "B")]
        self.assertEqual((a1, b1), ([1, 3], [1, 3]))
        self.assertEqual(DW.do_read_events(self.root, "A"), [])
        DW.append_events(self.root, ["EVENT agent.lost T4"])   # DL617: NO PUSH alone is batch news now
        self.assertEqual([e["seq"] for e in DW.do_read_events(self.root, "A")], [4])
        self.assertEqual([e["seq"] for e in DW.do_read_events(self.root, "B")], [4])

    def test_read_events_caps_at_20_and_catchup_gives_last_10(self):
        DW.set_mark(self.root, "A", 0)
        DW.append_events(self.root, ["READY T%d b s: x" % i for i in range(25)])
        self.assertEqual(len(DW.do_read_events(self.root, "A")), 20)
        self.assertEqual(len(DW.do_read_events(self.root, "A")), 5)
        got = DW.do_catchup(self.root, "C")
        self.assertEqual([e["seq"] for e in got], list(range(16, 26)))
        self.assertEqual(DW.do_read_events(self.root, "C"), [])

    def test_claim_is_exclusive(self):
        self.assertEqual(DW.claim(self.root, 5, "A"), (True, "A"))
        self.assertEqual(DW.claim(self.root, 5, "A"), (True, "A"))
        self.assertEqual(DW.claim(self.root, 5, "B"), (False, "A"))
        self.assertEqual(DW.claim(self.root, 6, "B"), (True, "B"))
        r = subprocess.run([sys.executable, str(Path(SCRIPTS) / "delivery_wake.py"), "claim", "--root", str(self.root),
                            "--seq", "5", "--session", "B"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("A", r.stdout)
        r = subprocess.run([sys.executable, str(Path(SCRIPTS) / "delivery_wake.py"), "claim", "--root", str(self.root),
                            "--seq", "7", "--session", "B"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)

    def test_wake_loop_writes_heartbeat_and_exits_with_events(self):
        DW.set_mark(self.root, "S", 0)
        p = subprocess.Popen([sys.executable, str(Path(SCRIPTS) / "delivery_wake.py"), "--root", str(self.root),
                              "--wake", "--session", "S", "--poll", "0.3"], stdout=subprocess.PIPE, text=True)
        self.procs.append(p)
        hb = self.root / ".delivery/state/wake-heartbeat-S"
        wait_for(lambda: hb.exists() or p.poll() is not None)
        self.assertIsNone(p.poll())
        self.assertTrue((self.root / ".delivery/state/wake-heartbeat-S").exists())
        DW.append_events(self.root, ["READY T1 b s: x"])
        out, _ = p.communicate(timeout=10)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(out.splitlines()[0])["seq"], 1)


class PaneFloodTest(unittest.TestCase):
    """Reuses the git fixture of test_wake.WakeTest without re-running its cases."""

    def setUp(self):
        self.h = TW.WakeTest("test_timer_default_is_five_minutes")
        self.h.setUp()
        for n in ("root", "sh", "clock", "ledger", "running", "push", "wake"):
            setattr(self, n, getattr(self.h, n))

    def tearDown(self):
        self.h.tearDown()

    def test_unchanged_status_writes_no_new_line_within_five_minutes(self):
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={"wake": {}})
        w.tick()
        log = self.root / ".delivery/state/wake-status.log"
        w.write_status([], throttle=True)
        self.clock[0] += timedelta(seconds=60)
        w.write_status([], throttle=True)
        self.assertEqual(len(log.read_text().splitlines()), 1)
        self.clock[0] += timedelta(seconds=250)
        w.write_status([], throttle=True)
        self.assertEqual(len(log.read_text().splitlines()), 2)
        self.running("T7")
        w.tick()
        w.write_status([], throttle=True)
        self.assertEqual(len(log.read_text().splitlines()), 3)
        w.write_status(["READY T7 x"], throttle=True)
        self.assertEqual(len(log.read_text().splitlines()), 5)

    def test_no_push_is_not_told_when_the_branch_carries_the_task_id(self):
        old = DW.iso(self.clock[0] - timedelta(hours=2))
        self.ledger({"agents": [
            {"task": "DL479", "where": "cloud-less", "id": "a1", "state": "running", "started": old},
            {"task": "DL480", "where": "local", "id": "a2", "state": "running", "started": old,
             "branch": "origin/DL478-integration"},
            {"task": "DL481", "where": "local", "id": "a3", "state": "running", "started": old}], "events": []})
        self.push("DL479-publisher", {"x.txt": "1"})
        self.push("DL478-integration", {"y.txt": "1"})
        news = self.wake()
        self.assertEqual([n for n in news if n.startswith("NO PUSH")], [n for n in news if "DL481" in n])
        self.assertTrue(any("NO PUSH DL481" in n for n in news), news)
        self.assertFalse(any(n.startswith("NO PUSH DL479") or n.startswith("NO PUSH DL480") for n in news), news)
        self.push("DL4811-other", {"z.txt": "1"})
        self.assertFalse(DW.Wake.branch_of_task("DL481", {"DL4811-other": "s"}))

    def test_status_text_shows_tasks_waiting_on_you(self):
        reg = self.root / "docs" / "project"
        reg.mkdir(parents=True)
        (reg / "registry.json").write_text(json.dumps({"tasks": {
            "DL477": {"status": "Needs you"},
            "DL480": {"status": "Waiting", "expected_basis": "the owner's answer"},
            "DL481": {"status": "Waiting", "expected_basis": "CI"},
            "DL482": {"status": "Running"}}}))
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={"wake": {}})
        w.tick()
        line = w.write_status([])
        self.assertIn("waiting on you: DL477, DL480", line)
        self.assertNotIn("DL481", line.split("waiting on you:")[1])
        short = (self.root / ".delivery/state/wake-status-short.txt").read_text().strip()
        self.assertLessEqual(len(short), DW.SHORT_MAX)
        self.assertIn("DL477", short)
        self.assertIn("DL480", short)

    def test_status_text_reads_waits_on_before_the_basis(self):
        """R5.331 (DL536): waits_on owner counts; work and project do not, even when the basis names the owner."""
        reg = self.root / "docs" / "project"
        reg.mkdir(parents=True)
        (reg / "registry.json").write_text(json.dumps({"tasks": {
            "DS1": {"status": "Waiting", "waits_on": "project", "expected_basis": "weekly check (owner, 09 Dec)"},
            "DS2": {"status": "Waiting", "waits_on": "work", "expected_basis": "the owner's answer"},
            "DS3": {"status": "Waiting", "waits_on": "owner", "expected_basis": "CI"},
            "DS4": {"status": "Waiting", "expected_basis": "the owner's answer"}}}))
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={"wake": {}})
        self.assertEqual(w.waiting_on_you(), ["DS3", "DS4"])

    def test_status_text_without_a_record_shows_no_waiting_part(self):
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={"wake": {}})
        w.tick()
        self.assertNotIn("waiting on you", w.write_status([]))


class HookTextTest(unittest.TestCase):
    def setUp(self):
        self.root = make_root()
        self.env = dict(os.environ, DELIVERY_NO_SPAWN="1")
        self.env.pop("CLAUDE_DELIVERY_HOOKS", None)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.root, ignore_errors=True)

    def hook(self, name, **data):
        r = subprocess.run([sys.executable, str(Path(SCRIPTS) / name)], input=json.dumps(dict(data, cwd=str(self.root))),
                           capture_output=True, text=True, env=self.env)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_session_start_tells_the_session_to_start_its_wake(self):
        out = self.hook("hook_session_start.py", session_id="abc")
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("--wake --session abc", ctx)
        self.assertIn("run_in_background", ctx)

    def test_stop_never_blocks_on_a_stale_wake_heartbeat(self):
        """DL-142: a missing wake is a note for the owner, not a Stop block; the wake hook starts it from code."""
        DW.write_json_atomic(self.root / ".delivery/state/writer.lock",
                             {"pid": os.getpid(), "at": DW.iso(DW.utcnow()), "version": ""})
        out = self.hook("hook_stop.py", session_id="abc")
        self.assertNotIn("decision", out)
        import hook_stop as S
        self.assertIsNotNone(S.wake_missing(str(self.root), "abc", {}))
        (self.root / ".delivery/state/wake-heartbeat-abc").write_text("now")
        self.assertIsNone(S.wake_missing(str(self.root), "abc", {}))

    def test_a_live_pane_module_means_no_wake_is_missing(self):
        import hook_stop as S
        DW.write_json_atomic(self.root / ".delivery/state/writer.lock",
                             {"pid": os.getpid(), "at": DW.iso(DW.utcnow()), "version": ""})
        self.assertIsNotNone(S.wake_missing(str(self.root), "abc", {}))
        DW.touch_pane_marker(self.root, "abc")
        self.assertIsNone(S.wake_missing(str(self.root), "abc", {}))


if __name__ == "__main__":
    unittest.main()
