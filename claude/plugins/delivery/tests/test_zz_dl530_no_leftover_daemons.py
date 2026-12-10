"""DL530: a test run must leave no delivery_wake or delivery_watch process on a temp root.

The file name sorts last, so `unittest discover` runs it after the other modules. It also checks that the
no-spawn seam (DELIVERY_NO_SPAWN, set in _helpers) is on."""
import os
import re
import subprocess
import tempfile
import unittest

from _helpers import SCRIPTS  # importing _helpers sets DELIVERY_NO_SPAWN

DAEMON = re.compile(r"delivery_(?:wake|watch)\.py\b.*--root\s+(\"[^\"]+\"|\S+)")


def temp_root_daemons(lines, tmp=None, scripts=None):
    """The (pid, root) pairs in `pid commandline` lines whose --root is inside the temp folder.
    With `scripts`, only daemons started from that scripts folder count (another checkout's tests are not ours)."""
    tmp = os.path.normcase(os.path.realpath(tmp or tempfile.gettempdir()))
    found = []
    for line in lines:
        pid, _, cmd = line.strip().partition(" ")
        if scripts and os.path.normcase(str(scripts)).replace("\\", "/") not in os.path.normcase(cmd).replace("\\", "/"):
            continue
        m = DAEMON.search(cmd)
        if not m or not pid.isdigit():
            continue
        root = os.path.normcase(os.path.realpath(m.group(1).strip('"')))
        if root.startswith(tmp + os.sep):
            found.append((int(pid), root))
    return found


def process_lines():
    if os.name == "nt":
        ps = ("Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'delivery_(wake|watch)' } "
              "| ForEach-Object { \"$($_.ProcessId) $($_.CommandLine)\" }")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60).stdout
    else:
        out = subprocess.run(["ps", "-eo", "pid=,args="], capture_output=True, text=True, timeout=60).stdout
    return out.splitlines()


class NoLeftoverDaemons(unittest.TestCase):
    def test_spawn_seam_is_on(self):
        self.assertEqual(os.environ.get("DELIVERY_NO_SPAWN"), "1")

    def test_detector_matches_only_temp_roots(self):
        tmp = tempfile.gettempdir()
        inside = os.path.join(tmp, "dl-abc")
        lines = ["11 python delivery_wake.py --root %s --writer" % inside,
                 "12 python delivery_watch.py --root %s" % inside,
                 "13 python delivery_watch.py --root C:\\GitHub\\project",
                 "14 python other.py --root %s" % inside]
        self.assertEqual([p for p, _ in temp_root_daemons(lines)], [11, 12])
        self.assertEqual(temp_root_daemons(lines, scripts="/elsewhere/scripts"), [])

    def test_no_daemon_left_on_a_temp_root(self):
        left = temp_root_daemons(process_lines(), scripts=SCRIPTS)
        self.assertEqual(left, [], "a test left delivery_wake or delivery_watch running on a temp root")


if __name__ == "__main__":
    unittest.main()
