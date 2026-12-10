"""delivery_wake.py: every way an agent's end is caught, against real temporary git repositories (gh is faked)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from _helpers import SCRIPTS  # noqa: F401  (puts scripts/ on sys.path)
import delivery_wake as DW

ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid", GIT_COMMITTER_NAME="t",
           GIT_COMMITTER_EMAIL="t@example.invalid")


def git(cwd, *args):
    return subprocess.run(["git", "-c", "init.defaultBranch=main", *args], cwd=cwd, capture_output=True, text=True,
                          env=ENV, check=True).stdout


class GitAndFakeGh:
    """Real git; gh answers from `prs` and `runs` (sha -> list of runs)."""

    def __init__(self):
        self.prs, self.runs = [], {}
        self.real = DW.Shell()

    def run(self, argv, cwd=None, timeout=120):
        if argv[0] == "gh" and argv[1:3] == ["pr", "list"]:
            return 0, json.dumps(self.prs)
        if argv[0] == "gh" and argv[1:3] == ["run", "list"]:
            return 0, json.dumps(self.runs.get(argv[argv.index("--commit") + 1], []))
        return self.real.run(argv, cwd, timeout)


class WakeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="wake-"))
        self.origin = self.tmp / "origin.git"
        git(self.tmp, "init", "--bare", str(self.origin))
        self.root = self.tmp / "work"            # the session's clone
        self.agent = self.tmp / "agent"          # where an agent pushes from
        git(self.tmp, "clone", "-q", str(self.origin), str(self.root))
        (self.root / ".delivery").mkdir()
        (self.root / "README.md").write_text("x\n")
        git(self.root, "add", "README.md")
        git(self.root, "commit", "-qm", "base")
        git(self.root, "push", "-q", "origin", "HEAD:main")
        git(self.root, "remote", "set-head", "origin", "main")
        git(self.tmp, "clone", "-q", str(self.origin), str(self.agent))
        self.sh = GitAndFakeGh()
        self.clock = [datetime.now(timezone.utc)]
        self.ledger({"agents": [], "events": []})

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ledger(self, led):
        (self.root / ".delivery" / "ledger.json").write_text(json.dumps(led))

    def running(self, *tasks):
        reg = self.root / "docs" / "project"
        reg.mkdir(parents=True, exist_ok=True)
        (reg / "registry.json").write_text(json.dumps({"tasks": {t: {"status": "Running"} for t in tasks}}))

    def push(self, branch, files, msg="work", delete=()):
        git(self.agent, "fetch", "-q", "origin")
        try:
            git(self.agent, "checkout", "-q", "-B", branch, "origin/" + branch)
        except subprocess.CalledProcessError:
            git(self.agent, "checkout", "-q", "-B", branch, "origin/main")
        for path, text in files.items():
            p = self.agent / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
            git(self.agent, "add", path)
        for path in delete:
            git(self.agent, "rm", "-rq", path)
        git(self.agent, "commit", "-qm", msg, "--allow-empty")
        git(self.agent, "push", "-q", "-f", "origin", "HEAD:" + branch)
        return git(self.agent, "rev-parse", "HEAD").strip()

    def wake(self, **cfg):
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={"wake": cfg})
        news = w.tick()
        w.save()
        return news

    # -- what the owner sees --
    def test_status_file_lists_agents_and_news(self):
        self.running("T7")
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={"wake": {}})
        w.tick()
        line = w.write_status([])
        self.assertIn(" ok | no agents | task: T7", line)
        self.assertEqual((self.root / ".delivery/state/wake-status.txt").read_text().strip(), line)
        line = w.write_status(["VERDICT T7 READY"])
        self.assertIn("1 news: VERDICT T7 READY", line)
        log = (self.root / ".delivery/state/wake-status.log").read_text()
        self.assertIn("  VERDICT T7 READY", log)

    def test_cloud_run_final_message_is_told_once(self):
        self.ledger({"agents": [{"task": "T8", "where": "cloud", "id": "trig_1", "state": "running",
                                 "started": "2026-12-08T10:00:00Z"}], "events": []})
        st = self.root / ".delivery" / "state"
        st.mkdir(parents=True, exist_ok=True)
        res = {"trig_1": {"task": "T8", "session": "cse_1", "at": "t1", "worker": "idle",
                          "verdict": "NOT READY", "text": "NOT READY the push is blocked"}}
        (st / "cloud-results.json").write_text(json.dumps(res))
        news = self.wake()
        self.assertTrue(any(n.startswith("CLOUD T8 NOT READY (cse_1)") for n in news), news)
        self.assertFalse(any(n.startswith("CLOUD") for n in self.wake()))
        res["trig_1"].update(at="t2", verdict="", text="Waiting for the gate")
        (st / "cloud-results.json").write_text(json.dumps(res))
        self.assertTrue(any("run stopped with no READY/NOT READY" in n for n in self.wake()))

    def test_needs_you_after_the_session_closed_the_agent_is_no_news(self):
        self.wake()   # sets the event cursor
        self.ledger({"agents": [], "events": [
            {"at": "2099-01-01T10:00:00Z", "kind": "agent.done", "ref": "T9 by session (not-ready)"},
            {"at": "2099-01-01T10:01:00Z", "kind": "agent.needs_you", "ref": "T9 NOT READY"},
            {"at": "2099-01-01T10:02:00Z", "kind": "agent.needs_you", "ref": "T10 NOT READY"}]})
        news = [n for n in self.wake() if n.startswith("EVENT")]
        self.assertEqual(news, ["EVENT agent.needs_you T10 NOT READY"])

    # -- verdicts --
    def test_report_status_line_ready_is_told_once(self):
        self.running("T1")
        self.wake()
        self.push("T1-fix", {"docs/work/T1/report.md": "# T1 report\n\nStatus: READY (all green)\n"})
        news = self.wake()
        self.assertEqual(len(news), 1)
        self.assertTrue(news[0].startswith("READY T1 T1-fix"))
        self.push("T1-fix", {"src.txt": "more"})
        self.assertEqual(self.wake(), [])

    def test_last_line_and_heading_forms(self):
        self.running("T2", "T3")
        self.wake()
        self.push("T2-a", {"docs/work/T2/report.md": "# T2\n" + "line\n" * 20 + "NOT READY: tests red\n"})
        self.push("T3-a", {"docs/work/T3-report.md": "# T3 report (READY)\n"})
        news = sorted(self.wake())
        self.assertTrue(news[0].startswith("NOT READY T2"), news)
        self.assertTrue(news[1].startswith("READY T3"), news)

    def test_in_progress_is_not_a_verdict(self):
        self.running("T4")
        self.wake()
        self.push("T4-a", {"docs/work/T4/report.md": "Status: NOT READY, work in progress\n"})
        self.assertEqual(self.wake(), [])

    def test_research_findings_on_a_shared_branch(self):
        self.running("R7")
        self.wake()
        self.push("notes", {"docs/work/R7/report.md": "Status: READY. Findings in findings.md\n",
                            "docs/work/R7/brief.md": "READY means done\n", "docs/work/X9/brief.md": "READY x\n"})
        news = self.wake()
        self.assertEqual(len(news), 1, news)
        self.assertTrue(news[0].startswith("READY R7 notes"))

    def test_report_removed_before_the_pull_request(self):
        self.running("T5")
        self.wake()
        self.push("T5-a", {"docs/work/T5/report.md": "READY\n"}, msg="report")
        self.push("T5-a", {}, msg="remove work files", delete=["docs/work/T5"])
        news = self.wake()
        self.assertEqual(len(news), 1, news)
        self.assertIn("report removed later", news[0])

    def test_head_commit_removing_own_work_files_is_a_finish(self):
        self.running("T11")
        self.wake()
        self.push("T11-a", {"docs/work/T11/report.md": "Status: code and tests done; pushing\n"}, msg="work")
        self.assertEqual(self.wake(), [])
        self.push("T11-a", {}, msg="remove work files", delete=["docs/work/T11"])
        news = self.wake()
        self.assertEqual(len(news), 1, news)
        self.assertTrue(news[0].startswith("FINISHED T11"), news)
        self.assertIn("code and tests done", news[0])

    def test_removing_work_files_while_in_progress_is_not_a_finish(self):
        self.running("T12")
        self.wake()
        self.push("T12-a", {"docs/work/T12/report.md": "Status: IN PROGRESS. Pages ported; screenshots next\n"})
        self.push("T12-a", {}, msg="move work files", delete=["docs/work/T12"])
        self.assertEqual(self.wake(), [])

    def test_ready_in_the_pull_request_body_beats_a_stale_in_progress_report(self):
        self.running("T14")
        self.wake()
        self.push("T14-a", {"docs/work/T14/report.md": "Status: IN PROGRESS. Ported; parity next\n"})
        self.assertEqual(self.wake(), [])
        sha = self.push("T14-a", {}, msg="remove the work notes", delete=["docs/work/T14"])
        self.sh.prs = [{"number": 7, "headRefName": "T14-a", "headRefOid": sha, "isDraft": True,
                        "body": "# T14 report\n\nStatus: READY. All ported, parity list below.\n"}]
        news = self.wake()
        self.assertEqual(len(news), 1, news)
        self.assertTrue(news[0].startswith("READY T14"), news)
        self.assertIn("pull request", news[0])

    def test_a_task_the_record_ended_is_not_watched(self):
        reg = self.root / "docs" / "project"
        reg.mkdir(parents=True, exist_ok=True)
        (reg / "registry.json").write_text(json.dumps({"tasks": {"T13": {"status": "Built"}}}))
        start = self.clock[0]
        self.ledger({"agents": [{"task": "T13", "id": "trig_9", "where": "cloud", "state": "running",
                                 "started": DW.iso(start)}], "events": []})
        self.wake()
        self.clock[0] = start + timedelta(hours=2)
        self.assertEqual(self.wake(), [])

    def test_commit_subject_verdict(self):
        self.running("T6")
        self.wake()
        self.push("T6-a", {"a.txt": "1"}, msg="T6: READY, branch pushed")
        self.assertTrue(self.wake()[0].startswith("READY T6"))

    def test_a_task_branch_does_not_speak_for_an_inherited_report(self):
        self.running("T7", "B1")
        self.push("B1-integration", {"docs/work/B1/report.md": "READY\n"})
        self.wake()
        git(self.agent, "fetch", "-q", "origin")
        git(self.agent, "checkout", "-q", "-B", "T7-a", "origin/B1-integration")
        git(self.agent, "commit", "-qm", "start", "--allow-empty")
        git(self.agent, "push", "-q", "origin", "HEAD:T7-a")
        self.assertEqual(self.wake(), [])

    # -- quiet and no push --
    def test_quiet_branch_after_a_push(self):
        self.running("T8")
        self.wake()
        sha = self.push("T8-a", {"docs/work/T8/report.md": "Status: fix done\n"})
        self.assertEqual(self.wake(quiet_min=20), [])
        self.clock[0] += timedelta(minutes=25)
        news = self.wake(quiet_min=20)
        self.assertEqual(len(news), 1)
        self.assertIn("QUIET T8 T8-a %s" % sha[:9], news[0])
        self.assertIn("Status: fix done", news[0])
        self.clock[0] += timedelta(minutes=25)
        self.assertEqual(self.wake(quiet_min=20), [])        # once per head

    def test_an_integration_branch_is_a_join_not_an_agent(self):
        self.running("T14")
        self.wake()
        self.push("T14-integration", {"docs/work/T14/report.md": "Status: READY\n"}, msg="join")
        self.assertEqual(self.wake(), [])
        self.clock[0] += timedelta(hours=2)
        self.assertEqual(self.wake(), [])

    def test_an_old_state_entry_for_an_integration_branch_is_never_quiet(self):
        self.running("T16")
        self.wake()
        self.push("T16-integration", {"a.txt": "1"}, msg="join")
        self.wake()
        st = self.root / ".delivery" / "state" / "wake.json"
        d = json.loads(st.read_text())
        d["pushed_at"]["T16@T16-integration"] = DW.iso(self.clock[0])   # written by an older wake
        st.write_text(json.dumps(d))
        self.clock[0] += timedelta(hours=3)
        self.assertEqual(self.wake(), [])

    def test_quiet_counts_from_the_push_not_an_old_commit_date(self):
        self.running("T15")
        self.wake()
        self.clock[0] += timedelta(hours=3)      # the commit below is dated hours before the wake sees its push
        sha = self.push("T15-a", {"a.txt": "1"})
        self.assertEqual(self.wake(quiet_min=20), [])
        self.clock[0] += timedelta(minutes=25)
        news = self.wake(quiet_min=20)
        self.assertEqual(len(news), 1)
        self.assertIn("QUIET T15 T15-a %s: no push for 25 min" % sha[:9], news[0])

    def test_no_quiet_for_an_inactive_task(self):
        self.push("T9-a", {"a.txt": "1"})
        self.clock[0] += timedelta(hours=2)
        self.assertEqual(self.wake(), [])

    def test_cloud_agent_that_never_pushed_wakes_the_session_to_read_its_run(self):
        start = self.clock[0]
        self.ledger({"agents": [{"task": "T10", "id": "trig_1", "where": "cloud", "state": "running",
                                 "started": DW.iso(start)}], "events": []})
        self.wake()
        self.clock[0] = start + timedelta(minutes=13)
        news = self.wake()
        self.assertEqual(len(news), 1)
        self.assertTrue(news[0].startswith("CHECK RUN T10 trig_1"), news)
        self.assertIn("no push", news[0])
        self.assertEqual(self.wake(), [])                   # once per step
        self.clock[0] = start + timedelta(minutes=45)
        news = self.wake()
        self.assertEqual(len(news), 1)                      # the next step; never a false NO PUSH
        self.assertTrue(news[0].startswith("CHECK RUN T10"))

    def test_check_run_stops_after_four_lines_and_when_the_row_closes(self):
        start = self.clock[0]
        row = {"task": "T10", "id": "trig_1", "where": "cloud", "state": "running", "started": DW.iso(start)}
        self.ledger({"agents": [row], "events": []})
        self.wake()
        told = 0
        for i in range(1, 9):
            self.clock[0] = start + timedelta(minutes=12 * i + 1)
            told += len(self.wake())
        self.assertEqual(told, 4)
        row["state"] = "done"
        self.ledger({"agents": [row], "events": []})
        self.clock[0] = start + timedelta(minutes=300)
        self.assertEqual(self.wake(), [])

    def test_a_verdict_already_told_ends_check_run(self):
        start = self.clock[0]
        self.ledger({"agents": [{"task": "T10", "id": "trig_1", "where": "cloud", "state": "running",
                                 "started": DW.iso(start)}], "events": []})
        self.wake()
        self.push("T10-a", {"docs/work/T10/report.md": "Status: READY\n"})
        self.assertEqual(len(self.wake()), 1)
        self.clock[0] = start + timedelta(minutes=13)
        self.assertEqual([n for n in self.wake() if n.startswith("CHECK RUN")], [])

    def test_agent_on_a_shared_branch_is_watched_by_its_row(self):
        start = self.clock[0]
        self.push("T20-integration", {"x.txt": "a\n"}, msg="join")
        self.ledger({"agents": [{"task": "T21", "id": "trig_2", "where": "cloud", "state": "running",
                                 "branch": "T20-integration", "started": DW.iso(start)}], "events": []})
        self.wake()
        self.push("T20-integration", {"docs/work/T21/report.md": "Status: NOT READY\n"}, msg="join fix")
        news = self.wake()
        self.assertTrue(any(n.startswith("NOT READY T21 T20-integration") for n in news), news)
        self.clock[0] = start + timedelta(minutes=90)
        self.assertFalse(any(n.startswith("NO PUSH") for n in self.wake()))

    def test_a_local_agent_without_a_log_is_still_no_push(self):
        start = self.clock[0]
        self.ledger({"agents": [{"task": "T22", "id": "loc_1", "where": "local", "state": "running",
                                 "started": DW.iso(start)}], "events": []})
        self.wake()
        self.clock[0] = start + timedelta(minutes=45)
        news = self.wake(quiet_min=20)
        self.assertTrue(news and news[0].startswith("NO PUSH T22"), news)

    # -- DL476: the progress branch is written by script, with no model --
    def _progress_project(self, enabled):
        rec = self.root / "docs" / "project"
        rec.mkdir(parents=True)
        (rec / "registry.json").write_text('{"tasks": []}')
        (rec / "manifest.json").write_text(json.dumps({"progress_branch": {"enabled": enabled}}))
        script = self.root / "scripts" / "project_artifacts.py"
        script.parent.mkdir(parents=True)
        calls = self.root / "calls.txt"
        script.write_text("import sys" + chr(10) + "open(%r, 'a').write(' '.join(sys.argv[1:]) + chr(10))" % str(calls))
        return rec, script, calls

    def test_progress_branch_runs_when_the_record_changes_and_is_quiet(self):
        rec, script, calls = self._progress_project(True)
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.assertEqual(w.progress_branch_sync(), [])
        self.assertEqual(calls.read_text().split(chr(10))[:-1], ["progress-branch --push"])
        self.assertEqual(w.progress_branch_sync(), [])                      # same record: no second run
        self.assertEqual(len(calls.read_text().split(chr(10))[:-1]), 1)
        (rec / "registry.json").write_text('{"tasks": [{"id": "T1"}]}')
        self.assertEqual(w.progress_branch_sync(), [])
        self.assertEqual(len(calls.read_text().split(chr(10))[:-1]), 2)

    def test_progress_branch_is_off_unless_enabled(self):
        _rec, _script, calls = self._progress_project(False)
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.assertEqual(w.progress_branch_sync(), [])
        self.assertFalse(calls.exists())

    def test_progress_branch_failure_is_told_once(self):
        _rec, script, _calls = self._progress_project(True)
        script.write_text(chr(10).join(["import sys", "print('boom')", "sys.exit(1)"]))
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.assertEqual(w.progress_branch_sync(), ["PROGRESS BRANCH not written: boom"])
        self.clock[0] += timedelta(minutes=11)
        self.assertEqual(w.progress_branch_sync(), [])                      # the same failure is not told again

    # -- DL541: the CI runs of the record are refreshed with no model --
    def _ci_project(self, state):
        rec, script, calls = self._progress_project(True)
        (rec / "registry.json").write_text(json.dumps({"tasks": [
            {"id": "T1", "status": "Running", "ci_runs": {"runs": [{"name": "CI", "state": state}]}}]}))
        return rec, script, calls

    def _calls(self, calls):
        return calls.read_text().split(chr(10))[:-1] if calls.exists() else []

    def test_ci_refresh_runs_every_interval_while_a_stored_run_is_live(self):
        _rec, _script, calls = self._ci_project("running")
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.assertEqual(w.ci_runs_refresh(), [])
        self.assertEqual(self._calls(calls), ["render"])
        self.clock[0] += timedelta(minutes=DW.CI_REFRESH_EVERY_MIN - 1)
        self.assertEqual(w.ci_runs_refresh(), [])
        self.assertEqual(self._calls(calls), ["render"])                    # not yet due
        self.clock[0] += timedelta(minutes=1)
        w.ci_runs_refresh()
        self.assertEqual(self._calls(calls), ["render", "render"])

    def test_ci_refresh_interval_is_configurable(self):
        _rec, _script, calls = self._ci_project("queued")
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={"wake": {"ci_refresh_min": 2}})
        w.ci_runs_refresh()
        self.clock[0] += timedelta(minutes=2)
        w.ci_runs_refresh()
        self.assertEqual(self._calls(calls), ["render", "render"])

    def test_ci_refresh_costs_nothing_when_no_run_is_live_and_nothing_changed(self):
        _rec, _script, calls = self._ci_project("passed")
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.clock[0] += timedelta(hours=3)
        self.assertEqual(w.ci_runs_refresh(), [])
        self.assertEqual(self._calls(calls), [])

    def test_ci_refresh_is_off_unless_the_progress_branch_is_enabled(self):
        rec, _script, calls = self._ci_project("running")
        (rec / "manifest.json").write_text(json.dumps({"progress_branch": {"enabled": False}}))
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        w._ci_changed = True
        self.assertEqual(w.ci_runs_refresh(), [])
        self.assertEqual(self._calls(calls), [])

    def test_a_started_or_finished_run_refreshes_and_the_gap_only_delays_it(self):
        _rec, _script, calls = self._ci_project("passed")
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.sh.prs = [{"number": 7, "headRefName": "T1-x", "headRefOid": "s7", "isDraft": False}]
        self.sh.runs = {"s7": [{"name": "CI", "status": "in_progress", "conclusion": None}]}
        w.ci({})
        w.ci_runs_refresh()                                                 # a run started: refresh
        self.assertEqual(self._calls(calls), ["render"])
        w.ci({})
        self.clock[0] += timedelta(seconds=DW.CI_REFRESH_GAP_S)
        w.ci_runs_refresh()                                                 # same live head, stored "passed": nothing
        self.assertEqual(self._calls(calls), ["render"])
        self.sh.runs["s7"][0].update(status="completed", conclusion="success")
        w.ci({})
        w.ci_runs_refresh()                                                 # the run finished: refresh
        self.assertEqual(self._calls(calls), ["render", "render"])
        self.sh.prs[0]["headRefOid"] = "s8"
        self.sh.runs["s8"] = [{"name": "CI", "status": "queued", "conclusion": None}]
        w.ci({})
        self.clock[0] += timedelta(seconds=10)
        w.ci_runs_refresh()                                                 # within the gap: held, not lost
        self.assertEqual(self._calls(calls), ["render", "render"])
        self.clock[0] += timedelta(seconds=DW.CI_REFRESH_GAP_S)
        w.ci_runs_refresh()
        self.assertEqual(self._calls(calls), ["render", "render", "render"])

    def test_a_finished_run_refreshes_after_the_gap(self):
        _rec, _script, calls = self._ci_project("passed")
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.sh.prs = [{"number": 7, "headRefName": "T1-x", "headRefOid": "s7", "isDraft": False}]
        self.sh.runs = {"s7": [{"name": "CI", "status": "completed", "conclusion": "success"}]}
        w.ci({})
        self.assertEqual(w.ci_runs_refresh(), [])
        self.assertEqual(self._calls(calls), ["render"])

    def test_tick_refreshes_ci_then_writes_the_progress_branch_once(self):
        _rec, _script, calls = self._ci_project("running")
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        w.tick()
        self.assertEqual(self._calls(calls)[-2:], ["render", "progress-branch --push"])

    def test_ci_refresh_failure_is_told_once(self):
        _rec, script, _calls = self._ci_project("running")
        script.write_text(chr(10).join(["import sys", "print('gh down')", "sys.exit(1)"]))
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.assertEqual(w.ci_runs_refresh(), ["CI REFRESH failed: gh down"])
        self.clock[0] += timedelta(minutes=DW.CI_REFRESH_EVERY_MIN)
        self.assertEqual(w.ci_runs_refresh(), [])

    # -- DL460: no model for overdue rows and status --
    def test_overdue_sweep_runs_the_record_script_and_tells_what_moved(self):
        (self.root / "docs" / "project").mkdir(parents=True)
        script = self.root / "scripts" / "project_artifacts.py"
        script.parent.mkdir(parents=True)
        script.write_text("print('x: overdue-sweep DL1 DL2')" + chr(10))
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.assertEqual(w.overdue_sweep(), ["OVERDUE moved to Needs you: DL1 DL2"])
        self.assertEqual(w.overdue_sweep(), [])                   # at most every 10 minutes
        self.clock[0] += timedelta(minutes=11)
        script.write_text("print('x: overdue-sweep nothing')" + chr(10))
        self.assertEqual(w.overdue_sweep(), [])

    def test_overdue_sweep_is_silent_without_a_record(self):
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        self.assertEqual(w.overdue_sweep(), [])

    def test_status_is_one_line(self):
        st = self.root / ".delivery" / "state"
        st.mkdir(parents=True, exist_ok=True)
        (st / "wake-status.txt").write_text("18:20 ok | agent: none" + chr(10))
        (self.root / "docs" / "project").mkdir(parents=True)
        script = self.root / "scripts" / "project_artifacts.py"
        script.parent.mkdir(parents=True)
        script.write_text("import json; print(json.dumps({'artifacts': [], 'queue': []}))" + chr(10))
        w = DW.Wake(self.root, sh=self.sh, now=lambda: self.clock[0], cfg={})
        line = w.status_one_line()
        self.assertEqual(line.count(chr(10)), 0)
        self.assertEqual(line, "18:20 ok | agent: none | Full Progress pending: none")

    # -- local agents --
    def test_local_log_verdict_and_quiet(self):
        log = self.tmp / "agent.log"
        log.write_text("working\n")
        self.ledger({"agents": [{"task": "L1", "id": "a1", "where": "local", "state": "running",
                                 "log_path": str(log), "started": DW.iso(self.clock[0])}], "events": []})
        self.assertEqual(self.wake(), [])
        self.clock[0] += timedelta(minutes=30)
        self.assertTrue(self.wake(quiet_min=20)[0].startswith("QUIET L1 local"))
        log.write_text("working\nREADY all done\n")
        self.assertTrue(self.wake()[0].startswith("READY L1 local"))

    # -- CI and events --
    def test_ci_on_a_ready_pr_and_an_active_draft_only(self):
        self.running("C1")
        self.sh.prs = [{"number": 1, "headRefName": "C1-a", "headRefOid": "s1", "isDraft": True},
                       {"number": 2, "headRefName": "OLD9-x", "headRefOid": "s2", "isDraft": True},
                       {"number": 3, "headRefName": "R-integration", "headRefOid": "s3", "isDraft": False}]
        ok = [{"name": "CI", "status": "completed", "conclusion": "success"}]
        self.sh.runs = {"s1": ok, "s2": ok, "s3": [{"name": "CI", "status": "in_progress", "conclusion": None}]}
        news = self.wake()
        self.assertEqual(news, ["CI green (1 runs) draft PR #1 C1-a s1"])
        self.sh.runs["s3"] = [{"name": "CI", "status": "completed", "conclusion": "failure"}]
        self.assertEqual(self.wake(), ["CI red: CI PR #3 R-integration s3"])
        self.assertEqual(self.wake(), [])

    def test_a_held_cancelled_run_is_no_result_until_it_reruns(self):
        self.running("C2")
        self.sh.prs = [{"number": 4, "headRefName": "C2-a", "headRefOid": "s4", "isDraft": True}]
        self.sh.runs = {"s4": [{"name": "CI", "status": "completed", "conclusion": "success"},
                               {"name": "website", "status": "completed", "conclusion": "cancelled"}]}
        self.assertEqual(self.wake(), [])
        self.sh.runs["s4"][1]["conclusion"] = "success"
        self.assertEqual(self.wake(), ["CI green (2 runs) draft PR #4 C2-a s4"])

    def test_ledger_events_after_the_cursor_only(self):
        self.ledger({"agents": [], "events": [{"at": "2026-01-01T00:00:00Z", "kind": "train.red", "ref": "old"}]})
        self.assertEqual(self.wake(), [])
        self.ledger({"agents": [], "events": [
            {"at": "2026-01-01T00:00:00Z", "kind": "train.red", "ref": "old"},
            {"at": "2026-01-01T00:05:00Z", "kind": "agent.running", "ref": "noise"},
            {"at": "2026-01-01T00:06:00Z", "kind": "agent.needs_you", "ref": "T1 NOT READY"}]})
        self.assertEqual(self.wake(), ["EVENT agent.needs_you T1 NOT READY"])
        self.assertEqual(self.wake(), [])

    def test_first_run_seeds_old_work_silently(self):
        self.push("OLD1-a", {"docs/work/OLD1/report.md": "READY\n"})
        self.assertEqual(self.wake(), [])

    def test_timer_default_is_five_minutes(self):
        self.assertEqual(DW.Wake(self.root, sh=self.sh, cfg={}).every, 300)


class VerdictTest(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(DW.verdict_of("Status: READY. x")[0], "READY")
        self.assertEqual(DW.verdict_of("# X report (NOT READY)")[0], "NOT READY")
        self.assertEqual(DW.verdict_of("Status: NOT READY, work in progress")[0], None)
        self.assertEqual(DW.verdict_of("Status: fix done"), (None, "Status: fix done"))
        self.assertEqual(DW.verdict_of("a\n" * 30 + "READY: all good")[0], "READY")

if __name__ == "__main__":
    unittest.main()
