"""DL542: re-arm signals a pid only when its command line is a readable delivery_watch; stopped or dead rows end."""
import subprocess
import unittest
from datetime import timedelta
from unittest import mock

from _helpers import L, make_root
import hook_session_start as SS
import hooklib as H


def row(pid, version, age_h=0.0):
    beat = L.iso(L.utcnow() - timedelta(hours=age_h))
    return {"pid": pid, "kind": "delivery_watch", "started": beat, "heartbeat_at": beat, "version": version}


def proc(stdout, code=0):
    return subprocess.CompletedProcess([], code, stdout=stdout, stderr="")


class CmdlineTests(unittest.TestCase):
    def test_windows_reads_command_line_with_powershell(self):
        with mock.patch("builtins.open", side_effect=OSError), mock.patch.object(SS.os, "name", "nt"), \
                mock.patch("subprocess.run", return_value=proc("python delivery_watch.py --root x\n")) as run:
            self.assertTrue(SS._cmdline_ok(4242))
        cmd = run.call_args[0][0]
        self.assertEqual(cmd[0], "powershell")
        self.assertIn("ProcessId=4242", cmd[-1])
        self.assertEqual(run.call_args[1]["timeout"], SS.CMDLINE_TIMEOUT_S)

    def test_windows_reused_pid_is_not_a_watcher(self):
        with mock.patch("builtins.open", side_effect=OSError), mock.patch.object(SS.os, "name", "nt"), \
                mock.patch("subprocess.run", return_value=proc("C:\\\\Windows\\\\notepad.exe")):
            self.assertIs(SS._cmdline_ok(4242), False)

    def test_windows_falls_back_to_wmic(self):
        outs = [subprocess.TimeoutExpired("powershell", 5), proc("CommandLine=python delivery_watch.py\n")]
        with mock.patch("builtins.open", side_effect=OSError), mock.patch.object(SS.os, "name", "nt"), \
                mock.patch("subprocess.run", side_effect=outs) as run:
            self.assertTrue(SS._cmdline_ok(4242))
        self.assertEqual(run.call_args[0][0][0], "wmic")

    def test_unreadable_command_line_is_none(self):
        for name in ("nt", "posix"):
            with mock.patch("builtins.open", side_effect=OSError), mock.patch.object(SS.os, "name", name), \
                    mock.patch("subprocess.run", side_effect=OSError):
                self.assertIsNone(SS._cmdline_ok(4242))


class StopTests(unittest.TestCase):
    def test_unreadable_live_pid_is_refused_with_one_line(self):
        with mock.patch("hooklib.pid_alive", return_value=True), mock.patch.object(SS, "_cmdline_ok", return_value=None), \
                mock.patch("os.kill") as kill:
            self.assertFalse(SS.stop_pid(4242))
        kill.assert_not_called()
        self.assertIn("command line could not be read", SS.STOP_REFUSED[4242])
        self.assertNotIn("\n", SS.STOP_REFUSED[4242])

    def rearm(self, rows, alive=True, cmdline=True, kill=lambda *a: None, at=None, watcher_min=10):
        root = make_root()
        L.update(root, lambda led: led["watchers"].extend(rows))
        with mock.patch("os.kill", side_effect=kill) as k, mock.patch("hooklib.pid_alive", return_value=alive), \
                mock.patch.object(SS, "_cmdline_ok", return_value=cmdline), \
                mock.patch.object(SS, "spawn_watcher", return_value=True):
            msgs, gone = SS.rearm_old_watchers(str(root), H.load_ledger(str(root)), "1.12.0", at, watcher_min)
            k2 = k.call_count
        return root, msgs, gone, k2

    def test_reused_pid_is_refused_and_row_kept(self):
        root, msgs, gone, kills = self.rearm([row(4242, "1.0.0")], cmdline=False)
        self.assertEqual((list(gone), kills), ([], 0))
        self.assertTrue(any("now runs another process" in w for w in gone.warnings))
        self.assertFalse(H.load_ledger(str(root))["watchers"][0].get("ended"))

    def test_stopped_row_is_ended_and_never_tried_again(self):
        root, _, gone, _ = self.rearm([row(4242, "1.0.0")])
        self.assertEqual(list(gone), [4242])
        led = H.load_ledger(str(root))
        self.assertTrue(led["watchers"][0].get("ended"))
        with mock.patch.object(SS, "stop_pid") as stop, mock.patch.object(SS, "spawn_watcher", return_value=True):
            SS.rearm_old_watchers(str(root), led, "1.12.0", L.utcnow(), 10)
            SS.restart_dead_watcher(str(root), led, L.utcnow(), 10)
        self.assertNotIn(4242, [c[0][0] for c in stop.call_args_list])

    def test_dead_row_is_ended(self):
        root, _, gone, kills = self.rearm([row(4242, "1.0.0", age_h=3)], alive=False)
        self.assertEqual(kills, 0)
        self.assertTrue(H.load_ledger(str(root))["watchers"][0].get("ended"))

    def test_ended_row_matches_pid_and_start(self):
        root = make_root()
        old, new = row(4242, "1.0.0", age_h=3), row(4242, "1.12.0")
        L.update(root, lambda led: led["watchers"].append(new))
        SS.mark_ended(str(root), [old])
        self.assertFalse(H.load_ledger(str(root))["watchers"][0].get("ended"))

    def test_watcher_min_without_at_does_not_crash(self):
        def denied(*_a):
            raise PermissionError(5, "Access is denied")
        _, _, gone, _ = self.rearm([row(4242, "1.0.0")], kill=denied, at=None, watcher_min=10)
        self.assertEqual(gone.failed, [4242])

    def test_restart_dead_watcher_ends_dead_rows(self):
        root = make_root()
        L.update(root, lambda led: led["watchers"].append(row(77, "1.12.0", age_h=2)))
        with mock.patch("hooklib.pid_alive", return_value=False), mock.patch.object(SS, "spawn_watcher", return_value=True):
            SS.restart_dead_watcher(str(root), H.load_ledger(str(root)), L.utcnow(), 20)
        self.assertTrue(H.load_ledger(str(root))["watchers"][0].get("ended"))


if __name__ == "__main__":
    unittest.main()
