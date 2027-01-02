"""DL615: the hook entry (bash builtins, opt-in walk), all launch faults in one refusal, safe defaults through
updatedInput, launch rules for task launches only, and the wake started from code without a Stop block."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

from _helpers import SCRIPTS, make_root
import delivery_wake as DW
import hook_pre_tool as P
import hooklib as H

PLUGIN = Path(SCRIPTS).parent
BASH = shutil.which("bash")


def data(tool, ti, root):
    return {"tool_name": tool, "tool_input": ti, "cwd": str(root)}


def plan(root, tool, ti, repair=True, cfg=None, ledger=None):
    cfg = cfg if cfg is not None else H.load_config(str(root))
    return P.launch_plan(cfg, ledger if ledger is not None else H.load_ledger(str(root)), data(tool, ti, root),
                         "cloud" if tool == "RemoteTrigger" else "local", str(root), [], repair=repair)


class HooksJson(unittest.TestCase):
    def test_every_command_uses_the_builtin_entry(self):
        hj = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        n = 0
        for groups in hj["hooks"].values():
            for g in groups:
                for h in g["hooks"]:
                    n += 1
                    self.assertIn('hooks/entry.sh', h["command"])
                    self.assertNotIn("grep", h["command"])
                    self.assertNotIn("WindowsApps", h["command"])
        self.assertGreaterEqual(n, 8)

    def test_wake_hook_is_async_and_rewakes(self):
        hj = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        for ev in ("SessionStart", "Stop"):
            hooks = [h for g in hj["hooks"][ev] for h in g["hooks"] if "hook_wake.py" in h["command"]]
            self.assertEqual(len(hooks), 1, ev)
            self.assertIs(hooks[0]["async"], True)
            self.assertIs(hooks[0]["asyncRewake"], True)


@unittest.skipUnless(BASH and os.name != "nt", "bash entry test")
class Entry(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="entry-")).resolve()
        self.plugin = self.tmp / "plugin"
        (self.plugin / "scripts").mkdir(parents=True)
        (self.plugin / "hooks").mkdir()
        shutil.copy(PLUGIN / "hooks" / "entry.sh", self.plugin / "hooks" / "entry.sh")
        (self.plugin / "scripts" / "probe.py").write_text(
            "import os,sys\nopen(os.environ['PROBE_OUT'],'a').write(os.getcwd()+'|'+'|'.join(sys.argv[1:])+'\\n')\n")
        self.out = self.tmp / "out.txt"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_entry(self, cwd, project_dir=None):
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(self.plugin), PROBE_OUT=str(self.out))
        env.pop("CLAUDE_PROJECT_DIR", None)
        if project_dir:
            env["CLAUDE_PROJECT_DIR"] = str(project_dir)
        t0 = time.perf_counter()
        r = subprocess.run([BASH, "-c", '. "${CLAUDE_PLUGIN_ROOT}/hooks/entry.sh" probe.py a b || exit 0'],
                           cwd=str(cwd), env=env, capture_output=True, text=True)
        return r, (time.perf_counter() - t0) * 1000

    def ran(self):
        return self.out.exists() and self.out.read_text().strip() != ""

    def test_project_without_delivery_never_starts_python_and_is_fast(self):
        d = self.tmp / "plain" / "sub"
        d.mkdir(parents=True)
        (self.tmp / "plain" / ".git").mkdir()
        best = min(self.run_entry(d)[1] for _ in range(5))
        self.assertFalse(self.ran())
        self.assertLess(best, 100, "near zero cost for a project that did not opt in (target under 100 ms)")

    def test_opted_in_project_runs_the_script_with_args(self):
        d = self.tmp / "proj" / "deep" / "er"
        d.mkdir(parents=True)
        (self.tmp / "proj" / ".delivery").mkdir()
        r, _ = self.run_entry(d)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(self.ran())
        self.assertTrue(self.out.read_text().strip().endswith("|a|b"))

    def test_project_dir_is_walked_too(self):
        (self.tmp / "proj" / ".delivery").mkdir(parents=True)
        elsewhere = self.tmp / "elsewhere"
        elsewhere.mkdir()
        self.run_entry(elsewhere, project_dir=self.tmp / "proj")
        self.assertTrue(self.ran())

    def test_worktree_git_file_hands_over_to_python(self):
        wt = self.tmp / "wt"
        wt.mkdir()
        (wt / ".git").write_text("gitdir: /somewhere/.git/worktrees/wt\n")
        self.run_entry(wt)
        self.assertTrue(self.ran())

    def test_windows_store_stub_is_skipped(self):
        src = (PLUGIN / "hooks" / "entry.sh").read_text()
        self.assertIn("*WindowsApps*", src)
        self.assertIn("BASH_CMDS", src)


class LaunchFindings(unittest.TestCase):
    def setUp(self):
        self.root = make_root({"brief_markers": ["no attribution"], "caps": {"cloud": 50, "local": 1, "total": 51}})

    def agent(self, prompt, **kw):
        return dict({"prompt": prompt}, **kw)

    def test_every_fault_in_one_refusal_state_rules_first(self):
        ledger = H.load_ledger(str(self.root))
        ledger["agents"] = [{"id": "a1", "task": "T1", "where": "local", "state": "running"}]
        found, updated, _ = plan(self.root, "Agent", self.agent("```delivery\ntask: DV9\n```\nDo it"), ledger=ledger)
        ids = [f.split()[0] for f in found]
        self.assertEqual(ids[0], "DL-38", found)                 # the cap no edit can fix comes first
        for rid in ("DL-39", "DL-89", "DL-36"):
            self.assertIn(rid, ids)
        msg = P.refusal(found)
        self.assertIn("%d launch rules refuse this call" % len(found), msg)
        self.assertIsNone(updated)

    def test_one_finding_is_the_plain_reason(self):
        self.assertEqual(P.refusal(["DL-39 x"]), "DL-39 x")

    def test_check_launch_raises_one_deny_with_all_findings(self):
        cfg = H.load_config(str(self.root))
        with self.assertRaises(P.Deny) as cm:
            P.check_launch(cfg, H.load_ledger(str(self.root)), data("Agent", self.agent("```delivery\ntask: DV9\n```\nx"), self.root), "local")
        self.assertGreater(len(cm.exception.findings), 2)

    def test_missing_model_and_effort_are_filled_not_refused(self):
        brief = "```delivery\ntask: DV9\n```\nPC-bound: build test. no UI change. no attribution"
        found, updated, filled = plan(self.root, "Agent", self.agent(brief))
        self.assertEqual(found, [])
        self.assertEqual(updated["model"], "sonnet")
        self.assertIn("effort: medium\n", updated["prompt"])
        self.assertEqual(len(filled), 2)
        # without repair both are findings (the old check)
        found2, _, _ = plan(self.root, "Agent", self.agent(brief), repair=False)
        self.assertEqual([f.split()[0] for f in found2], ["DL-37", "DL-37"])

    def test_a_model_the_author_set_is_kept(self):
        brief = "```delivery\ntask: DV9\neffort: high\n```\nPC-bound: build test. no UI change. no attribution"
        found, updated, filled = plan(self.root, "Agent", self.agent(brief, model="opus"))
        self.assertEqual((found, updated, filled), ([], None, []))

    def test_no_delivery_block_cannot_take_an_effort_line(self):
        brief = "Task DV9\nPC-bound: build test. no UI change. no attribution"
        found, updated, _ = plan(self.root, "Agent", self.agent(brief, model="opus"))
        self.assertEqual([f.split()[0] for f in found], ["DL-37"])

    def test_cloud_body_defaults_filled_in_a_json_string(self):
        body = {"clear_mcp_connections": True, "session_context": {"sources": [{"type": "git_repository", "url": "u"}]},
                "events": [{"data": {"message": {"content": "```delivery\ntask: DV9\nbranch: DV9-x\n```\nno UI change. no attribution"}}}]}
        ti = {"action": "create", "body": json.dumps(body)}
        found, updated, filled = plan(self.root, "RemoteTrigger", ti)
        self.assertEqual(found, [])
        new = json.loads(updated["body"])
        self.assertEqual(new["session_context"]["model"], "sonnet")
        self.assertEqual(new["session_context"]["effort_level"], "medium")
        self.assertIsInstance(updated["body"], str)


class TaskLaunchesOnly(unittest.TestCase):
    def setUp(self):
        self.root = make_root({"brief_markers": ["no attribution"]})

    def test_a_helper_agent_is_not_checked(self):
        for ti in ({"prompt": "Find where hooks load."}, {"prompt": "Summarise the page", "subagent_type": "general-purpose"}):
            self.assertEqual(plan(self.root, "Agent", ti), ([], None, []))

    def test_a_task_launch_is_checked(self):
        found, _, _ = plan(self.root, "Agent", {"prompt": "```delivery\ntask: DV9\n```\nDo it"})
        self.assertTrue(found)
        found, _, _ = plan(self.root, "Agent", {"prompt": "Task DV9 please do it"})
        self.assertTrue(found)

    def test_a_branch_name_is_a_task(self):
        found, _, _ = plan(self.root, "Agent", {"prompt": "Work on branch DV9-fix-thing and push"})
        self.assertTrue(found)

    def test_a_cloud_create_body_is_still_checked_for_connectors(self):
        ti = {"action": "create", "body": {"name": "nightly", "events": [{"data": {"message": {"content": "look around"}}}]}}
        found, _, _ = plan(self.root, "RemoteTrigger", ti)
        self.assertEqual([f.split()[0] for f in found], ["DL-93"])


class Main(unittest.TestCase):
    def call(self, root, payload):
        env = dict(os.environ, DELIVERY_NO_SPAWN="1")
        r = subprocess.run([sys.executable, str(Path(SCRIPTS) / "hook_pre_tool.py")], input=json.dumps(payload),
                           capture_output=True, text=True, env=env)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_updated_input_is_allowed_through(self):
        root = make_root({"checks_off": ["DL-89", "DL-39", "DL-40"]})
        out = self.call(root, data("Agent", {"prompt": "```delivery\ntask: DV9\n```\nDo it"}, root))
        hso = out["hookSpecificOutput"]
        self.assertEqual(hso["permissionDecision"], "allow")
        self.assertEqual(hso["updatedInput"]["model"], "sonnet")
        self.assertIn("DL-37", hso["additionalContext"])

    def test_refusal_lists_all(self):
        root = make_root({"brief_markers": ["no attribution"]})
        out = self.call(root, data("Agent", {"prompt": "```delivery\ntask: DV9\n```\nDo it"}, root))
        reason = out["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        for rid in ("DL-39", "DL-89", "DL-36"):
            self.assertIn(rid, reason)


class WakeFromCode(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="wake615-"))
        (self.root / ".delivery" / "state").mkdir(parents=True)
        (self.root / ".delivery" / "ledger.json").write_text('{"agents": [], "events": []}')
        self.env = dict(os.environ, DELIVERY_NO_SPAWN="1", DELIVERY_WAKE_POLL="0.2")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def hook(self, **d):
        return subprocess.Popen([sys.executable, str(Path(SCRIPTS) / "hook_wake.py")], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=self.env)

    def live_writer(self):
        DW.write_json_atomic(self.root / ".delivery/state/writer.lock",
                             {"pid": os.getpid(), "at": DW.iso(DW.utcnow()), "version": ""})

    def test_exits_2_with_the_events_on_stderr(self):
        self.live_writer()
        DW.set_mark(self.root, "S", 0)
        p = self.hook()
        p.stdin.write(json.dumps({"cwd": str(self.root), "session_id": "S"}))
        p.stdin.close()
        end = time.time() + 10
        while not (self.root / ".delivery/state/wake-heartbeat-S").exists() and time.time() < end:
            time.sleep(0.05)
        DW.append_events(self.root, ["READY T1 b s: x"])
        _, err = p.communicate(timeout=15)
        self.assertEqual(p.returncode, 2)
        self.assertIn("READY T1", err)
        self.assertFalse((self.root / ".delivery/state/wake-heartbeat-S").exists())    # the next turn end starts a new wait

    def test_exits_0_when_the_pane_module_wakes_the_session(self):
        self.live_writer()
        DW.touch_pane_marker(self.root, "S")
        p = self.hook()
        out, err = p.communicate(json.dumps({"cwd": str(self.root), "session_id": "S"}), timeout=10)
        self.assertEqual((p.returncode, out, err), (0, "", ""))

    def test_exits_0_when_another_wait_of_the_session_is_live(self):
        self.live_writer()
        (self.root / ".delivery/state/wake-heartbeat-S").write_text("now")
        p = self.hook()
        p.communicate(json.dumps({"cwd": str(self.root), "session_id": "S"}), timeout=10)
        self.assertEqual(p.returncode, 0)

    def test_no_writer_no_wait(self):
        p = self.hook()
        p.communicate(json.dumps({"cwd": str(self.root), "session_id": "S"}), timeout=10)
        self.assertEqual(p.returncode, 0)

    def test_session_start_text_does_not_order_a_relaunch(self):
        r = subprocess.run([sys.executable, str(Path(SCRIPTS) / "hook_session_start.py")],
                           input=json.dumps({"cwd": str(self.root), "session_id": "S"}), capture_output=True, text=True, env=self.env)
        ctx = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("starts the wake itself", ctx)
        self.assertNotIn("now and after each", ctx)


if __name__ == "__main__":
    unittest.main()
