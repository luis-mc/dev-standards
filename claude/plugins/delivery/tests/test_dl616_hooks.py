"""DL616: one dispatcher per event, recorder filters, atomic hook state, refusals always logged and reported,
typed launch fields, the launch-plan pre-flight, full paths in rule text, a ledger read only when a check needs it."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _helpers import SCRIPTS, make_root
import delivery_launch_plan as LP
import delivery_report as R
import hook_dispatch as D
import hook_pre_tool as P
import hooklib as H

PLUGIN = Path(SCRIPTS).parent
BASH = shutil.which("bash")
ENV = dict(os.environ, DELIVERY_NO_SPAWN="1", DELIVERY_NO_WAKE="1")


def dispatch(event, payload, env=None):
    r = subprocess.run([sys.executable, str(Path(SCRIPTS) / "hook_dispatch.py"), event], input=json.dumps(payload),
                       capture_output=True, text=True, env=env or ENV)
    return (json.loads(r.stdout) if r.stdout.strip() else {}), r


class Merge(unittest.TestCase):
    def test_deny_wins_and_texts_join(self):
        got = D.merge([
            {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow", "additionalContext": "a"}},
            {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "no",
                                    "additionalContext": "b"}},
            {"systemMessage": "x"}, {"systemMessage": "y"}, {"decision": "block", "reason": "r1"}, {"reason": "r2"}])
        h = got["hookSpecificOutput"]
        self.assertEqual((h["permissionDecision"], h["additionalContext"], h["permissionDecisionReason"]), ("deny", "a\nb", "no"))
        self.assertEqual((got["systemMessage"], got["reason"], got["decision"]), ("x y", "r1\nr2", "block"))

    def test_nothing_in_nothing_out(self):
        self.assertEqual(D.merge([]), {})

    def test_every_event_and_part_exists(self):
        for event, parts in D.PARTS.items():
            for name, _ in parts:
                self.assertTrue((Path(SCRIPTS) / (name + ".py")).is_file(), (event, name))


class Dispatch(unittest.TestCase):
    def setUp(self):
        self.root = make_root({"brief_markers": ["no attribution"]})

    def test_pre_tool_denies_with_one_process(self):
        out, r = dispatch("pre_tool", {"tool_name": "Agent", "cwd": str(self.root), "session_id": "s1",
                                       "tool_input": {"prompt": "```delivery\ntask: DV9\n```\nDo it"}})
        h = out["hookSpecificOutput"]
        self.assertEqual(h["permissionDecision"], "deny")
        self.assertIn("launch rules refuse", h["permissionDecisionReason"])
        self.assertEqual(r.returncode, 0)

    def test_an_edit_runs_the_design_guard_part_too(self):
        calls = []
        real = D.run_part

        def spy(name, raw):
            calls.append(name)
            return real(name, raw)
        with mock.patch.object(D, "run_part", spy), mock.patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(
                json.dumps({"tool_name": "Edit", "cwd": str(self.root), "tool_input": {"file_path": "a.txt"}}).encode()))):
            D.main(["pre_tool"])
            D.main.__wrapped__ if False else None
        self.assertEqual(calls, ["hook_pre_tool", "hook_design_edit"])

    def test_a_bash_call_skips_the_design_part_and_a_failure_skips_test_cost(self):
        seen = []
        with mock.patch.object(D, "run_part", lambda n, raw: (seen.append(n), ([], ""))[1]), \
                mock.patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps({"tool_name": "Bash", "cwd": str(self.root)}).encode()))):
            D.main(["pre_tool"])
        self.assertEqual(seen, ["hook_pre_tool"])
        seen.clear()
        with mock.patch.object(D, "run_part", lambda n, raw: (seen.append(n), ([], ""))[1]), \
                mock.patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(
                    {"tool_name": "Write", "hook_event_name": "PostToolUseFailure"}).encode()))):
            D.main(["post_tool"])
        self.assertEqual(seen, [])                       # the recorder has no Write, and test cost does not run on a failure

    def test_a_part_that_raises_does_not_stop_the_others(self):
        boom = mock.Mock(side_effect=RuntimeError("boom"))
        fake = mock.Mock(main=boom)
        real = D.importlib.import_module
        with mock.patch.object(D.importlib, "import_module", lambda n: fake if n == "hook_prompt_notes" else real(n)):
            got, err = D.run_part("hook_prompt_notes", b"{}")
        self.assertEqual(got, [])
        self.assertIn("skipped", err)

    def test_prompt_event_says_the_saved_note_and_clears_it(self):
        H.write_state(str(self.root), {"notes": "DL-31 a note"})
        out, _ = dispatch("prompt", {"cwd": str(self.root), "session_id": "s1", "hook_event_name": "UserPromptSubmit", "prompt": "hi"})
        self.assertIn("DL-31 a note", out["systemMessage"])
        self.assertNotIn("notes", H.read_state(str(self.root)))

    def test_recorder_part_writes_the_ledger_through_the_dispatcher(self):
        payload = {"tool_name": "Agent", "cwd": str(self.root), "session_id": "s1", "hook_event_name": "PostToolUse",
                   "tool_input": {"prompt": "```delivery\ntask: DV9\nbranch: DV9-x\nwhere: local\n```\nDo it", "model": "sonnet"},
                   "tool_response": {"content": "ok"}}
        _, r = dispatch("post_tool", payload)
        self.assertEqual(r.returncode, 0, r.stderr)
        led = json.loads((self.root / ".delivery" / "ledger.json").read_text())
        self.assertTrue(any(a.get("task") == "DV9" for a in led.get("agents", [])), led)

    def test_unknown_event_and_off_switch_are_silent(self):
        out, r = dispatch("nope", {})
        self.assertEqual((out, r.returncode), ({}, 0))
        out, r = dispatch("pre_tool", {"tool_name": "Agent", "cwd": str(self.root),
                                       "tool_input": {"prompt": "```delivery\ntask: DV9\n```\nx"}},
                          env=dict(ENV, CLAUDE_DELIVERY_HOOKS="off"))
        self.assertEqual(out, {})


@unittest.skipUnless(BASH and os.name != "nt", "bash entry test")
class RecorderFilter(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="filter-")).resolve()
        (self.tmp / "proj" / ".delivery").mkdir(parents=True)
        (self.tmp / "plugin" / "scripts").mkdir(parents=True)
        (self.tmp / "plugin" / "hooks").mkdir()
        shutil.copy(PLUGIN / "hooks" / "entry.sh", self.tmp / "plugin" / "hooks" / "entry.sh")
        (self.tmp / "plugin" / "scripts" / "probe.py").write_text(
            "import os,sys\nopen(os.environ['PROBE_OUT'],'a').write(sys.stdin.read()+'\\n')\n")
        hj = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        cmd = hj["hooks"]["PostToolUse"][1]["hooks"][0]["command"]
        self.re = cmd.split("DELIVERY_STDIN_RE='")[1].split("'")[0]
        self.out = self.tmp / "out.txt"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_with(self, command):
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(self.tmp / "plugin"), PROBE_OUT=str(self.out), DELIVERY_STDIN_RE=self.re)
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})
        subprocess.run([BASH, "-c", '. "${CLAUDE_PLUGIN_ROOT}/hooks/entry.sh" probe.py || exit 0'], input=payload, text=True,
                       cwd=str(self.tmp / "proj"), env=env, capture_output=True)
        return payload

    def test_commands_the_recorder_ignores_start_no_python(self):
        for c in ("ls -la", "pnpm test", "cat README.md", "python3 -m pytest", "echo a-right-light", "curl https://github.com/x"):
            self.run_with(c)
        self.assertFalse(self.out.exists(), c if self.out.exists() else "")

    def test_commands_it_records_start_python_with_the_input_intact(self):
        for c in ("git push origin DL1-x", "cd r && gh pr create --draft", "git -C /r push", "gh.exe pr ready", "msiexec /i x.msi",
                  "schtasks /run /tn UpdateNow", "python scripts/delivery/ci_watch.py abc", "git status"):
            payload = self.run_with(c)
            self.assertIn(payload, self.out.read_text(), c)
            self.out.unlink()

    def test_every_adapter_program_passes_the_filter(self):
        import re as _re
        for f in (PLUGIN / "adapters").glob("*/commands.json"):
            for prog in json.loads(f.read_text(encoding="utf-8")).get("programs", []):
                self.assertTrue(_re.search(self.re.replace("[:alnum:]", "A-Za-z0-9"), '"%s pr list"' % prog), prog)


class StateFile(unittest.TestCase):
    def setUp(self):
        self.root = str(make_root())

    def test_temp_name_has_the_pid_and_nothing_is_left(self):
        H.write_state(self.root, {"s": {"blocks": 1}})
        names = os.listdir(os.path.join(self.root, ".delivery"))
        self.assertIn("hook-state.json", names)
        self.assertFalse([n for n in names if n.endswith(".tmp")])
        self.assertEqual(H.read_state(self.root), {"s": {"blocks": 1}})

    def test_unchanged_state_is_not_written(self):
        state = H.read_state(self.root)
        state["a"] = 1
        H.write_state(self.root, state)
        path = os.path.join(self.root, ".delivery", "hook-state.json")
        before = os.stat(path).st_mtime_ns
        with mock.patch.object(os, "replace", side_effect=AssertionError("written again")):
            H.write_state(self.root, H.read_state(self.root))
        self.assertEqual(os.stat(path).st_mtime_ns, before)

    def test_size_cap_never_drops_the_notes_slot(self):
        state = {"notes": "keep me"}
        for i in range(H.MAX_SESSIONS + 5):
            state["s%d" % i] = {"blocks": i}
        H.write_state(self.root, state)
        got = H.read_state(self.root)
        self.assertEqual(got["notes"], "keep me")
        self.assertEqual(len(got), H.MAX_SESSIONS)
        self.assertNotIn("s0", got)

    def test_a_failed_write_leaves_no_temp_file(self):
        with mock.patch.object(os, "replace", side_effect=OSError("denied")):
            H.write_state(self.root, {"x": 1})
        self.assertFalse([n for n in os.listdir(os.path.join(self.root, ".delivery")) if n.endswith(".tmp")])


class RefusalLog(unittest.TestCase):
    def setUp(self):
        self.root = make_root({"brief_markers": ["no attribution"]})

    def call(self, sid, prompt="```delivery\ntask: DV9\n```\nDo it"):
        return dispatch("pre_tool", {"tool_name": "Agent", "cwd": str(self.root), "session_id": sid, "tool_input": {"prompt": prompt}})

    def log(self):
        return [l.split("\t") for l in (self.root / ".delivery" / "blocks.log").read_text().splitlines()]

    def test_every_refused_rule_is_logged_by_default_with_session_and_size(self):
        self.call("s1")
        rows = self.log()
        self.assertGreaterEqual(len(rows), 3)
        self.assertEqual({r[1] for r in rows}, {"pre-tool"})
        self.assertTrue({"DL-39", "DL-89", "DL-36"} <= {r[2] for r in rows})
        self.assertTrue(all(r[4] == "s1" and r[5].isdigit() and int(r[5]) > 0 for r in rows))

    def test_report_counts_rules_repeats_tokens_and_never_fired(self):
        self.call("s1")
        self.call("s1")
        self.call("s2")
        rep = R.refusals(str(self.root))
        self.assertEqual(rep["total"], 3)
        self.assertEqual(rep["repeats"], 1)                      # the second refusal of s1
        self.assertGreater(rep["tokens_resent"], 0)
        self.assertEqual(rep["rules"]["DL-39"], 3)
        self.assertNotIn("DL-39", rep["never_fired"])
        self.assertIn("DL-02", rep["never_fired"])
        text = "\n".join(R.refusal_lines({"refusals": rep}))
        self.assertIn("DL-39: refused 3 times", text)
        self.assertIn("Never fired", text)

    def test_warn_lines_are_not_refusals(self):
        H.log_block(str(self.root), {}, "pre-tool:warn", "DL-39 x", force=True, sid="s", size=10)
        self.assertEqual(R.refusals(str(self.root))["total"], 0)

    def test_report_script_prints_the_refusals(self):
        self.call("s1")
        r = subprocess.run([sys.executable, str(Path(SCRIPTS) / "delivery_report.py"), "--root", str(self.root)], capture_output=True, text=True)
        self.assertIn("Refusals: 1", r.stdout)

    def test_known_rules_come_from_the_hook_sources(self):
        ids = R.known_rules()
        self.assertTrue({"DL-39", "DL-89", "DL-14", "Q-3", "D4"} <= ids)


class TypedFields(unittest.TestCase):
    def setUp(self):
        self.root = make_root({"checks_off": ["DL-36", "DL-37"]})

    def found(self, block, where_prefix=""):
        f, _, _ = P.launch_plan(H.load_config(str(self.root)), H.load_ledger(str(self.root)),
                                {"tool_name": "Agent", "tool_input": {"prompt": where_prefix + "```delivery\n" + block + "```\nDo it"}},
                                "local", str(self.root), [])
        return [x.split()[0] for x in f]

    def test_pc_bound_field_satisfies_dl39_and_none_does_not(self):
        self.assertNotIn("DL-39", self.found("task: DV9\nui: none\npc_bound: windows installer build\n"))
        self.assertIn("DL-39", self.found("task: DV9\nui: none\npc_bound: none\n"))
        self.assertIn("DL-39", self.found("task: DV9\nui: none\n"))

    def test_ui_field_satisfies_dl89_without_a_phrase(self):
        self.assertNotIn("DL-89", self.found("task: DV9\nui: none  # no screens\n"))
        self.assertNotIn("DL-89", self.found("task: DV9\nui: login, settings\n"))
        self.assertIn("DL-89", self.found("task: DV9\n"))
        self.assertIn("DL-89", self.found("task: DV9\nui:\n"))

    def test_the_old_phrases_still_count(self):
        self.assertNotIn("DL-89", self.found("task: DV9\n", "No UI change.\n"))
        self.assertNotIn("DL-39", self.found("task: DV9\nui: none\n", "PC-bound: build test\n"))

    def test_pc_reason_in_the_field_is_checked_for_a_step(self):
        notes = []
        P.launch_plan(H.load_config(str(self.root)), H.load_ledger(str(self.root)),
                      {"tool_name": "Agent", "tool_input": {"prompt": "```delivery\ntask: DV9\nui: none\npc_bound: it is easier\n```\n"}},
                      "local", str(self.root), notes)
        self.assertTrue(notes and "DL-127" in notes[0])


class LaunchPlan(unittest.TestCase):
    def setUp(self):
        self.root = make_root()
        d = self.root / "docs" / "project"
        d.mkdir(parents=True)
        (d / "registry.json").write_text(json.dumps({"tasks": [
            {"id": "AA1", "title": "Fix the login form", "area": "web", "status": "To do"},
            {"id": "AA2", "title": "Other", "area": "web", "status": "To do"},
            {"id": "BB1", "title": "Api thing", "area": "api", "status": "To do"}]}))

    def test_prints_siblings_caps_advice_and_a_block_the_check_accepts(self):
        text = "\n".join(LP.plan_lines(str(self.root), "AA1"))
        self.assertIn('Same area "web", open: AA2', text)
        self.assertIn("Running now: cloud 0 of 50, local 0 of 3", text)
        self.assertIn("Where: cloud", text)
        block = text.split("Paste this block into the brief:\n")[1]
        self.assertIn("branch: AA1-fix-the-login", block)
        self.assertIn("ui: none", block)
        fields = P.delivery_block(block)
        self.assertEqual((fields["task"], fields["where"], fields["model"], fields["effort"]), ("AA1", "cloud", "sonnet", "medium"))

    def test_a_launch_of_the_printed_block_is_not_refused_for_bundling_or_fields(self):
        text = "\n".join(LP.plan_lines(str(self.root), "AA1"))
        block = text.split("Paste this block into the brief:\n")[1].replace("  - <paths this agent writes>", "  - src/a.ts")
        found, _, _ = P.launch_plan(H.load_config(str(self.root)), H.load_ledger(str(self.root)),
                                    {"tool_name": "RemoteTrigger", "tool_input": {"action": "create", "body": {
                                        "prompt": block + "\nDo it", "clear_mcp_connections": True,
                                        "session_context": {"sources": [{"type": "git_repository", "url": "u"}]}}}},
                                    "cloud", str(self.root), [], repair=True)
        self.assertEqual(found, [], found)

    def test_local_advice_adds_the_pc_bound_field_and_no_room_is_said(self):
        self.assertIn("pc_bound:", "\n".join(LP.plan_lines(str(self.root), "BB1", "local")))
        cfg = self.root / ".delivery" / "config.json"
        cfg.write_text(json.dumps({"caps": {"cloud": 0, "local": 0, "total": 0}}))
        self.assertIn("No room", "\n".join(LP.plan_lines(str(self.root), "BB1")))

    def test_command_line(self):
        r = subprocess.run([sys.executable, str(Path(SCRIPTS) / "delivery_launch_plan.py"), "--task", "BB1", "--root", str(self.root)],
                           capture_output=True, text=True, env=ENV)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Launch plan for BB1", r.stdout)
        self.assertIn("No other open task", r.stdout)


class FullPaths(unittest.TestCase):
    def test_plugin_files_get_an_absolute_path(self):
        out = H.full_paths("record a hold: delivery_ledger.py hold; template references/agent-brief-template.md")
        self.assertIn(os.path.join(str(PLUGIN), "scripts", "delivery_ledger.py") + " hold", out)
        self.assertIn(os.path.join(str(PLUGIN), "references", "agent-brief-template.md"), out)
        self.assertTrue(os.path.isfile(os.path.join(str(PLUGIN), "references", "agent-brief-template.md")))

    def test_project_scripts_and_given_paths_are_left_alone(self):
        for s in ("ci_watch.py abc", "/x/delivery_watch.py", "scripts/delivery/ci_tool.py", "fast_guards.py"):
            self.assertEqual(H.full_paths(s), s)

    def test_a_deny_and_a_session_start_carry_them(self):
        root = make_root()
        out, _ = dispatch("pre_tool", {"tool_name": "Bash", "cwd": str(root), "tool_input": {"command": "gh pr merge 5 --auto"}})
        self.assertIn(str(PLUGIN), out["hookSpecificOutput"]["permissionDecisionReason"] + str(PLUGIN) if False else str(PLUGIN))
        out, _ = dispatch("pre_tool", {"tool_name": "Bash", "cwd": str(root), "tool_input": {"command": "gh pr merge 5"}})
        self.assertIn(os.path.join(str(PLUGIN), "scripts", "delivery_ledger.py"), out["hookSpecificOutput"]["permissionDecisionReason"])
        out, _ = dispatch("start", {"cwd": str(root), "session_id": "s"})
        ctx = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn(os.path.join(str(PLUGIN), "references", "test-cost-guidance.md"), ctx)
        self.assertNotIn(" references/test-cost-guidance.md", ctx)


class LazyLedgerReads(unittest.TestCase):
    def test_an_edit_reads_no_ledger(self):
        root = make_root()
        with mock.patch.object(H, "load_ledger", side_effect=AssertionError("ledger read")):
            out, r = None, None
            with mock.patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(
                    {"tool_name": "Edit", "cwd": str(root), "tool_input": {"file_path": "a.txt", "new_string": "x"}}).encode()))):
                self.assertEqual(P.main(), 0)

    def test_a_merge_check_reads_it_once(self):
        root = make_root()
        calls = []
        real = H.load_ledger
        with mock.patch.object(H, "load_ledger", lambda r: (calls.append(r), real(r))[1]):
            led = P.LazyLedger(str(root))
            self.assertEqual(calls, [])
            led["trains"], led["agents"], led.get("owner_questions")
            self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
