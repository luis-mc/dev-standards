"""DL620: a merged pull request and a failed CI watch are applied to the record by code at the end of the turn, with no
model turn; every other event stays queued; one batch command sets many tasks of any status."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _helpers  # noqa: F401,E402  (puts scripts on the path)
import artifact_events as EV  # noqa: E402
import artifact_queue as Q  # noqa: E402

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SCRIPT = SCRIPTS / "project_artifacts.py"
GIT = ["git", "-c", "user.email=a@b", "-c", "user.name=n"]


def ev(task, status, event, **more):
    return dict({"id": task, "suggested_status": status, "event": event}, **more)


class Plan(unittest.TestCase):
    tasks = [{"id": "A1", "status": "Running"}, {"id": "A2", "status": "Waiting"}, {"id": "A3", "status": "Live"},
             {"id": "A4", "status": "To do"}]

    def test_a_merge_gives_its_status(self):
        items, left = EV.plan([ev("A1", "Live", "pull request merged"), ev("A2", "Built", "gh pr merge")], self.tasks)
        self.assertEqual([(i["id"], i["status"]) for i in items], [("A1", "Live"), ("A2", "Built")])
        self.assertEqual(left, [])

    def test_a_failed_watch_fails_only_an_open_task(self):
        items, left = EV.plan([ev("A1", "Failed", "ci_watch failed"), ev("A3", "Failed", "gh run watch failed")], self.tasks)
        self.assertEqual([(i["id"], i["status"]) for i in items], [("A1", "Failed")])
        self.assertEqual([e["id"] for e in left], ["A3"])

    def test_judgement_events_stay_queued(self):
        queue = [ev("A1", "On hold", "pull request closed unmerged"), ev("A2", "Waiting", "ci_watch passed"),
                 ev("A4", "Running", "gh pr create"), ev("A1", "Waiting", "gh pr ready"), ev("A2", "Waiting", "gh pr ready")]
        items, left = EV.plan(queue, self.tasks)
        self.assertEqual((items, len(left)), ([], 5))

    def test_a_task_with_a_mixed_queue_is_left_whole(self):
        queue = [ev("A1", "Live", "pull request merged"), ev("A1", "On hold", "pull request closed unmerged"),
                 ev("A2", "Live", "pull request merged"), ev("A2", "Failed", "ci_watch failed")]
        items, left = EV.plan(queue, self.tasks)
        self.assertEqual((items, len(left)), ([], 4))

    def test_an_unknown_task_is_left(self):
        items, left = EV.plan([ev("ZZ9", "Live", "pull request merged")], self.tasks)
        self.assertEqual((items, len(left)), ([], 1))

    def test_a_repeated_merge_of_one_task_is_one_item(self):
        items, _ = EV.plan([ev("A1", "Live", "pull request merged"), ev("A1", "Live", "gh pr merge")], self.tasks)
        self.assertEqual(len(items), 1)


def run(cwd, *args, stdin=None, env=None):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(cwd), capture_output=True, text=True, input=stdin,
                          env=dict(os.environ, **(env or {})))


class Project(unittest.TestCase):
    """A real record: a release, and three tasks that ride it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve() / "main"
        self.root.mkdir()
        subprocess.run([*GIT, "init", "-q", "-b", "main"], cwd=self.root, check=True)
        subprocess.run([*GIT, "commit", "-q", "--allow-empty", "-m", "i"], cwd=self.root, check=True)
        (self.root / ".gitignore").write_text(".claude/\n")
        cmds = [["init", "--project", "Demo", "--project-prefix", "DM", "--progress-branch", "no"],
                ["task-add", "--owner", "project", "--item", "Rel", "--detail", "d", "--release", "--status", "Running",
                 "--phase", "agents=09:00-10:00", "--phase", "join=10:00-10:10", "--phase", "ci=10:10-10:20",
                 "--phase", "merge=10:20-10:30"]]
        for n in ("One", "Two", "Three"):
            cmds.append(["task-add", "--owner", "project", "--item", n, "--detail", "d", "--expected", "05 Jan ~10:00",
                         "--status", "Running", "--rides", "RELEASE-1"])
        for c in cmds:
            r = run(self.root, *c)
            self.assertEqual(r.returncode, 0, (c, r.stderr))
        subprocess.run([*GIT, "add", "-A"], cwd=self.root, check=True)
        subprocess.run([*GIT, "commit", "-q", "-m", "record"], cwd=self.root, check=True)

    def status(self):
        return {t["id"]: t["status"] for t in json.loads((self.root / "docs/project/registry.json").read_text())["tasks"]}

    def stop(self, env=None):
        payload = json.dumps({"session_id": "s1", "cwd": str(self.root)})
        r = subprocess.run([sys.executable, str(SCRIPTS / "hook_stop_artifacts.py")], cwd=str(self.root), input=payload,
                           capture_output=True, text=True, env=dict(os.environ, **(env or {})))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    # --- the batch command ---------------------------------------------------------------------------
    def test_batch_takes_any_status_and_clears_the_queue(self):
        Q.append_event(str(self.root), "DM2", "Failed", "ci_watch failed")
        items = [{"id": "DM2", "status": "Failed"}, {"id": "DM3", "status": "Needs you", "reason": "pick the name"},
                 {"id": "DM4", "status": "Waiting"}]
        r = run(self.root, "set-task-statuses", "--json", "--file", "-", stdin=json.dumps(items))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual({x["id"]: x["result"] for x in json.loads(r.stdout)["tasks"]},
                         {"DM2": "set", "DM3": "set", "DM4": "set"})
        self.assertEqual((self.status()["DM2"], self.status()["DM3"], self.status()["DM4"]), ("Failed", "Needs you", "Waiting"))
        self.assertEqual(Q.read_queue(str(self.root)), [])

    def test_batch_does_not_move_a_finished_row_or_repeat(self):
        run(self.root, "set-task-statuses", "--file", "-", stdin=json.dumps([{"id": "DM2", "status": "Live"}]))
        r = run(self.root, "set-task-statuses", "--json", "--file", "-",
                stdin=json.dumps([{"id": "DM2", "status": "Failed"}, {"id": "DM3", "status": "Running"}]))
        self.assertEqual({x["id"]: x["result"] for x in json.loads(r.stdout)["tasks"]}, {"DM2": "skipped", "DM3": "skipped"})
        self.assertEqual(self.status()["DM2"], "Live")

    def test_batch_refuses_an_unknown_status_and_reports_a_refusal(self):
        r = run(self.root, "set-task-statuses", "--file", "-", stdin=json.dumps([{"id": "DM2", "status": "Bogus"}]))
        self.assertEqual(r.returncode, 1)
        r = run(self.root, "set-task-statuses", "--json", "--file", "-",
                stdin=json.dumps([{"id": "DM2", "status": "Needs you"}, {"id": "DM3", "status": "Failed"}]))
        res = {x["id"]: x["result"] for x in json.loads(r.stdout)["tasks"]}
        self.assertEqual((res["DM2"], res["DM3"]), ("refused", "set"))      # Needs you wants a reason
        self.assertEqual((self.status()["DM2"], self.status()["DM3"]), ("Running", "Failed"))

    # --- the Stop hook -----------------------------------------------------------------------------
    def test_stop_applies_a_merge_without_a_block(self):
        Q.append_event(str(self.root), "DM2", "Live", "pull request merged", prs=[7])
        out = self.stop()
        self.assertEqual(self.status()["DM2"], "Live")
        self.assertEqual(Q.read_queue(str(self.root)), [])
        self.assertIn("DM2 -> Live", out.get("systemMessage", ""))
        self.assertNotIn("Queued status change", out.get("reason", ""))

    def test_stop_applies_a_failed_ci_watch(self):
        Q.append_event(str(self.root), "DM3", "Failed", "ci_watch failed")
        out = self.stop()
        self.assertEqual(self.status()["DM3"], "Failed")
        self.assertIn("DM3 -> Failed", out.get("systemMessage", ""))

    def test_stop_leaves_a_closed_pull_request_to_the_session(self):
        Q.append_event(str(self.root), "DM2", "On hold", "pull request closed unmerged")
        Q.append_event(str(self.root), "DM3", "Live", "pull request merged", prs=[8])
        out = self.stop()
        self.assertEqual((self.status()["DM2"], self.status()["DM3"]), ("Running", "Live"))
        self.assertEqual(out.get("decision"), "block")
        self.assertIn("DM2 -> On hold", out["reason"])
        self.assertNotIn("DM3 -> Live", out["reason"])

    def test_stop_names_the_batch_command_when_several_wait(self):
        Q.append_event(str(self.root), "DM2", "On hold", "pull request closed unmerged")
        Q.append_event(str(self.root), "DM3", "Waiting", "ci_watch passed")
        out = self.stop()
        self.assertIn("set-task-statuses --file -", out["reason"])

    def test_the_switch_turns_it_off(self):
        Q.append_event(str(self.root), "DM2", "Live", "pull request merged", prs=[7])
        out = self.stop({"CLAUDE_ARTIFACTS_AUTO_EVENTS": "off"})
        self.assertEqual(self.status()["DM2"], "Running")
        self.assertIn("DM2 -> Live", out["reason"])

    def test_a_refused_write_stays_queued(self):
        Q.append_event(str(self.root), "DM2", "Live", "pull request merged", prs=[7])
        (self.root / "docs/project/registry.json").write_text("not json")
        out = self.stop()
        self.assertEqual(len(Q.read_queue(str(self.root))), 1)
        self.assertNotIn("applied", out.get("systemMessage", ""))


if __name__ == "__main__":
    unittest.main()
