"""DL481: `install` is a release phase for the time between merge, tag and self-update."""
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _helpers  # noqa: F401,E402  (puts scripts on the path)
import project_artifacts as P  # noqa: E402
import render_artifacts as R  # noqa: E402

NOW = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)
SPECS = ["agents=09:00-09:10", "join=09:10-09:15", "ci=09:15-09:30", "merge=09:30-09:36", "install=09:36-09:50"]


class InstallPhase(unittest.TestCase):
    def test_install_is_ordered_after_merge(self):
        self.assertEqual(P.PHASE_NAMES[-2:], ("merge", "install"))
        self.assertEqual(R.RELEASE_PHASES[-2:], ("merge", "install"))

    def test_phase_flag_accepts_install_and_numbered_form(self):
        phases = P.parse_phases(SPECS, NOW)
        self.assertEqual([p["name"] for p in phases][-1], "install")
        self.assertTrue(P.phase_known("install"))
        self.assertTrue(P.phase_known("install2"))
        self.assertFalse(P.phase_known("deploy"))

    def test_unknown_name_lists_install(self):
        with self.assertRaises(P.Fail) as cm:
            P.parse_phases(["repair=09:00-09:10"], NOW)
        self.assertIn("merge, install", str(cm.exception))

    def test_expected_is_the_end_of_install(self):
        task = {"id": "DL1", "release": 1, "status": "Running", "phases": P.parse_phases(SPECS, NOW)}
        self.assertEqual(P.phase_expected(task), "08 Dec ~09:50")
        task["expected"] = "08 Dec ~09:50"
        self.assertEqual([m for r, m in P.release_problems(task, {"DL1": task}) if r == "R5.41"], [])
        task["expected"] = "08 Dec ~09:36"
        self.assertTrue([m for r, m in P.release_problems(task, {"DL1": task}) if r == "R5.41"])

    def test_timeline_labels_and_legend_name_install(self):
        ref = datetime(2026, 12, 8, 9, 40, tzinfo=timezone.utc)
        task = {"id": "DL1", "item": "RELEASE-1", "release": 1, "status": "Running", "expected": "08 Dec ~09:50",
                "phases": P.parse_phases(SPECS, NOW)}
        html = R.release_timeline([task], ref, "t")
        self.assertIn("rt-bar install", html)
        self.assertIn("rt-swatch install", html)
        self.assertEqual(R.PHASE_LABELS["install"], "install")


if __name__ == "__main__":
    unittest.main()
