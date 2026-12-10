"""DS360: Full Progress CI snapshot (R5.71 to R5.75). A stale snapshot is marked, a running run's time ends at the
fetch, an On hold release or task shows `on hold`, a release's CI table names its release, and progress-branch
asks the host again when the snapshot is due. No network: the host is a spy."""
import datetime as dt
import json
import os
import shutil
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(HERE))
import ci_live as CL  # noqa: E402
import progress_md as PM  # noqa: E402
import render_artifacts as R  # noqa: E402
import project_artifacts as PA  # noqa: E402
import test_progress_branch as TPB  # noqa: E402

FETCHED = "2026-12-10T11:31:00+00:00"
LATE = dt.datetime(2026, 12, 10, 15, 4, tzinfo=dt.timezone.utc)      # the publish time of the report: 3 h 33 min later
SOON = dt.datetime(2026, 12, 10, 11, 36, tzinfo=dt.timezone.utc)      # 5 minutes after the fetch: fresh
RUNS = [
    {"name": "spec-lint", "state": "running", "created": "2026-12-10T11:29:00Z", "updated": "2026-12-10T11:30:00Z",
     "url": "https://github.com/o/r/actions/runs/7", "event": "pull_request", "branch": "DS1-x", "kind": "pr"},
    {"name": "build", "state": "passed", "created": "2026-12-10T11:20:00Z", "updated": "2026-12-10T11:24:30Z",
     "url": "https://github.com/o/r/actions/runs/8", "event": "pull_request", "branch": "DS1-x", "kind": "pr"},
]


def rel(number, status="Running", expected="10 Dec ~13:10", runs=True):
    t = {"id": "DS%d" % number, "owner": "demo", "status": status, "item": "RELEASE-%d: Ship %d" % (number, number),
         "release": number, "pr": number, "expected": expected}
    if runs:
        t["ci_runs"] = {"fetched_at": FETCHED, "runs": [dict(r) for r in RUNS]}
    return t


class Stale(unittest.TestCase):
    """Fix 1 (R5.71): a snapshot older than STALE_AFTER_S at the render time is marked stale in md and html."""

    def test_note_marks_stale_with_age(self):
        self.assertEqual(CL.snapshot_note(FETCHED, SOON), "CI as of 11:31 UTC")
        self.assertEqual(CL.snapshot_note(FETCHED, LATE), "CI stale: as of 11:31 UTC, 3 h old")
        self.assertEqual(CL.snapshot_note(FETCHED, SOON + dt.timedelta(minutes=10)), "CI stale: as of 11:31 UTC, 15 min old")
        self.assertEqual(CL.STALE_AFTER_S, 600)

    def test_html_chips_say_stale(self):
        html = R.ci_runs_list(rel(149), now=LATE)
        self.assertIn("RELEASE-149 CI stale: as of 11:31 UTC, 3 h old", html)
        self.assertIn("ci-live-stale", html)
        fresh = R.ci_runs_list(rel(149), now=SOON)
        self.assertIn("RELEASE-149 CI as of 11:31 UTC", fresh)
        self.assertNotIn("stale", fresh)

    def test_md_says_stale_for_release_and_task(self):
        rider = {"id": "DS2", "owner": "demo", "status": "Running", "item": "Rider", "rides": "DS149",
                 "ci_runs": {"fetched_at": FETCHED, "runs": [dict(RUNS[1])]}}
        md = PM.build({"tasks": [rel(149), rider]}, "o/r", now=LATE)
        self.assertIn("**RELEASE-149 CI stale: as of 11:31 UTC, 3 h old**", md)
        self.assertIn("CI 1 workflows: 1 passed · CI stale: as of 11:31 UTC, 3 h old", md)
        self.assertNotIn("stale", PM.build({"tasks": [rel(149), rider]}, "o/r", now=SOON))

    def test_age_does_not_change_the_branch_version(self):
        import progress_branch as PB
        a = PM.build({"tasks": [rel(149)]}, "o/r", now=LATE)
        b = PM.build({"tasks": [rel(149)]}, "o/r", now=LATE + dt.timedelta(hours=2))
        self.assertEqual(PB.version_of(a, ""), PB.version_of(b, ""))


class Elapsed(unittest.TestCase):
    """Fix 2 (R5.72): elapsed ends at the fetch; a stale running run reads `running at HH:MM UTC`."""

    def test_fresh_running_elapsed_ends_at_fetch(self):
        md = PM.build({"tasks": [rel(149)]}, "o/r", now=SOON)
        self.assertIn("elapsed 2m 00s", md)          # 11:29 to the 11:31 fetch, not to 11:36
        self.assertNotIn("elapsed 7m", md)
        self.assertIn("in 4m 30s", md)

    def test_stale_running_shows_running_at_fetch(self):
        md = PM.build({"tasks": [rel(149)]}, "o/r", now=LATE)
        self.assertIn("running at 11:31 UTC", md)
        self.assertNotIn("elapsed", md)
        self.assertNotIn("215m", md)
        html = R.ci_runs_list(rel(149), now=LATE)
        self.assertIn("spec-lint · running at 11:31 UTC · started 11:29 UTC", html)
        self.assertNotIn("elapsed", html)

    def test_html_elapsed_never_uses_the_render_time(self):
        html = R.ci_runs_list(rel(149), now=SOON)
        self.assertIn("spec-lint · running · 11:29 UTC elapsed 2m 00s", html)


class OnHold(unittest.TestCase):
    """Fix 3 (R5.73): an On hold release or task shows `on hold`, not its old Expected."""

    def test_md_release_and_task(self):
        held = rel(149, status="On hold")
        task = {"id": "DS3", "owner": "demo", "status": "On hold", "item": "Paused", "expected": "10 Dec ~14:00"}
        md = PM.build({"tasks": [held, task]}, "o/r", now=LATE)
        self.assertIn("**on hold**", md)
        self.assertNotIn("13:10", md)
        self.assertNotIn("14:00", md)

    def test_html_row_tree_and_heading(self):
        held = rel(149, status="On hold")
        row = R._row(dict(held, detail="d"), "full-progress", {})
        self.assertIn("<td>on hold</td>", row)
        self.assertNotIn("13:10", row)
        ref = dt.datetime(2026, 12, 10, 11, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(R._release_heading(held, ref, [held]), "RELEASE-149 · on hold")
        tree = R.release_timeline([held], ref, "UTC", None)
        self.assertNotIn("~13:10", tree)
        self.assertIn("on hold", tree)


class OwnBlock(unittest.TestCase):
    """Fix 4 (R5.74): a release's CI table names its release and sits inside that release's Show / hide block."""

    def test_md_ci_table_inside_its_release_block(self):
        md = PM.build({"tasks": [rel(148), rel(149)]}, "o/r", now=SOON)
        for n in (148, 149):
            head = md.index("### RELEASE-%d" % n)
            block_end = md.index("</details>", head)
            note = md.index("**RELEASE-%d CI as of 11:31 UTC**" % n)
            table = md.index("| CI workflow |", note)
            self.assertTrue(head < note < table < block_end, n)

    def test_html_note_names_the_release(self):
        self.assertIn("RELEASE-148 CI as of", R.ci_runs_list(rel(148), now=SOON))
        task = {"id": "DS4", "status": "Running", "ci_runs": {"fetched_at": FETCHED, "runs": [dict(RUNS[1])]}}
        self.assertIn(">CI as of 11:31 UTC<", R.ci_runs_list(task, now=SOON))


class Refresh(unittest.TestCase):
    """R5.75: progress-branch asks the host again when a snapshot is due; it never did before DS360."""

    def test_due(self):
        self.assertTrue(CL.due([rel(149)], LATE))
        self.assertFalse(CL.due([rel(149)], SOON + dt.timedelta(minutes=-4)))      # 1 minute old
        self.assertTrue(CL.due([rel(149)], SOON))                                 # running, 5 minutes old
        done = rel(149)
        done["ci_runs"]["runs"] = [dict(RUNS[1])]
        self.assertFalse(CL.due([done], SOON))                                    # all finished and fresh
        self.assertFalse(CL.due([rel(149, runs=False)], LATE))
        self.assertFalse(CL.due([rel(149, status="Live")], LATE))

    def _run(self, fetched):
        d, work = TPB.make_repo()
        calls = []
        old = PA.refresh_ci_runs
        PA.refresh_ci_runs = lambda ctx, adapter=None: calls.append(ctx) or 0
        self.addCleanup(setattr, PA, "refresh_ci_runs", old)
        self.addCleanup(shutil.rmtree, d, True)
        reg_path = next(Path(work).rglob("registry.json"))
        reg = json.loads(reg_path.read_text(encoding="utf-8"))
        t = rel(149)
        t["ci_runs"]["fetched_at"] = fetched
        t.update(id="DM9", owner="demo", detail="d", rides=None)
        t.pop("rides")
        reg["tasks"].append(t)
        reg_path.write_text(json.dumps(reg, indent=2), encoding="utf-8")
        os.environ["CLAUDE_ARTIFACTS_NO_GH"] = "0"
        self.addCleanup(os.environ.pop, "CLAUDE_ARTIFACTS_NO_GH", None)
        code, out, err = TPB.run_cmd(work, "progress-branch")
        return calls, code, out, err, os.path.join(d, "work-progress")

    def test_progress_branch_refreshes_a_stale_snapshot(self):
        old = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=3)).isoformat(timespec="minutes")
        calls, code, out, err, clone = self._run(old)
        self.assertEqual(len(calls), 1, (out, err))
        md = Path(clone, "full-progress.md").read_text(encoding="utf-8")
        self.assertIn("RELEASE-149 CI stale: as of", md)        # the spy changed nothing, so the mark shows
        html = Path(clone, "full-progress.html").read_text(encoding="utf-8")
        self.assertIn("RELEASE-149 CI stale: as of", html)      # the html agrees with the md

    def test_progress_branch_skips_a_fresh_snapshot(self):
        now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        calls, code, out, err, _clone = self._run(now)
        self.assertEqual(calls, [], (out, err))


if __name__ == "__main__":
    unittest.main()
