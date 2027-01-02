#!/usr/bin/env python3
"""DL629: claude_setup.py, start.py, doctor.py and scaffold.py, the skills that call them, and the READMEs.

Every case builds a real temporary repository and user folder. No network.
Run:  python3 claude/plugins/project-setup/tests/test_dl629_setup.py
"""
import contextlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[4]
PLUGINS = ROOT / "claude/plugins"
PS = PLUGINS / "project-setup"
sys.path.insert(0, str(PS / "scripts"))
import claude_setup  # noqa: E402
import doctor  # noqa: E402
import scaffold  # noqa: E402
import start  # noqa: E402


def run(mod, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


def repo():
    d = pathlib.Path(tempfile.mkdtemp())
    subprocess.run(["git", "init", "-q", str(d)], check=True)
    return d


class ClaudeSetup(unittest.TestCase):
    def setUp(self):
        self.r, self.h = repo(), pathlib.Path(tempfile.mkdtemp())
        self.base = ["--root", str(self.r), "--home", str(self.h)]

    def test_plan_writes_nothing(self):
        rc, out, _ = run(claude_setup, ["plan"] + self.base)
        self.assertEqual(rc, 0)
        self.assertFalse((self.r / ".claude").exists())
        self.assertGreater(json.loads(out)["counts"]["add"], 5)

    def test_apply_verify_and_second_run_is_quiet(self):
        run(claude_setup, ["apply"] + self.base)
        rc, out, _ = run(claude_setup, ["verify"] + self.base)
        self.assertEqual(rc, 0, out)
        plan = json.loads(run(claude_setup, ["plan"] + self.base)[1])
        self.assertEqual(set(plan["counts"]), {"ok"}, plan["counts"])
        s = json.loads((self.r / ".claude/settings.json").read_text())
        self.assertNotIn("{{", json.dumps(s))
        self.assertNotIn("Stop", s["hooks"])  # questions hook is user level only
        self.assertFalse(any("gh pr merge" in x for x in s["permissions"]["allow"]))
        self.assertTrue((self.r / ".claude/statusline.sh").stat().st_mode & 0o100)

    def test_verify_fails_on_broken_state(self):
        run(claude_setup, ["apply"] + self.base)
        (self.r / ".claude/rules/agents-and-integration.md").write_text("{{SUBAGENT_EFFORT}}")
        rc, out, _ = run(claude_setup, ["verify"] + self.base)
        self.assertEqual(rc, 1)
        self.assertIn("FAIL", out)

    def test_existing_values_kept_and_model_is_a_conflict(self):
        (self.r / ".claude").mkdir()
        (self.r / ".claude/settings.json").write_text(json.dumps({"model": "opus", "outputStyle": "Mine", "env": {"X": "1"}}))
        (self.r / "CLAUDE.md").write_text("mine")
        plan = json.loads(run(claude_setup, ["plan"] + self.base)[1])
        self.assertTrue(any(i["op"] == "conflict" and "model" in i["detail"] for i in plan["items"]))
        run(claude_setup, ["apply"] + self.base)
        s = json.loads((self.r / ".claude/settings.json").read_text())
        self.assertEqual((s["model"], s["outputStyle"], s["env"]["X"]), ("opus", "Mine", "1"))
        self.assertEqual((self.r / "CLAUDE.md").read_text(), "mine")
        run(claude_setup, ["apply", "--replace", "model"] + self.base)
        self.assertEqual(json.loads((self.r / ".claude/settings.json").read_text())["model"], "sonnet")

    def test_effort_answer_is_written_over_an_old_value(self):
        run(claude_setup, ["apply"] + self.base)
        run(claude_setup, ["apply", "--effort-opus", "high", "--effort-subagent", "high"] + self.base)
        s = json.loads((self.r / ".claude/settings.json").read_text())
        self.assertEqual(s["modelSettings"]["claude-opus-5-5"]["effortLevel"], "high")
        self.assertIn('effort: "high"', (self.r / ".claude/rules/agents-and-integration.md").read_text())

    def test_bad_effort_refused(self):
        with self.assertRaises(SystemExit):
            run(claude_setup, ["plan", "--effort-opus", "xhigh"] + self.base)

    def test_old_model_delegation_removed_and_old_plugin_keys_dropped(self):
        (self.r / ".claude/rules").mkdir(parents=True)
        (self.r / ".claude/rules/model-delegation.md").write_text("old")
        (self.r / ".claude/settings.json").write_text(json.dumps({"enabledPlugins": {"luismc-specs@dev-standards": True, "other@x": False}}))
        run(claude_setup, ["apply"] + self.base)
        self.assertFalse((self.r / ".claude/rules/model-delegation.md").exists())
        ep = json.loads((self.r / ".claude/settings.json").read_text())["enabledPlugins"]
        self.assertNotIn("luismc-specs@dev-standards", ep)
        self.assertIs(ep["other@x"], False)

    def test_user_target_and_keybinding_conflict(self):
        (self.h / "keybindings.json").write_text(json.dumps({"bindings": [{"context": "Global", "bindings": {"ctrl+x d": "other:action", "ctrl+k": "x"}}]}))
        (self.h / "settings.json").write_text(json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine"}]}]}}))
        args = ["--target", "user"] + self.base
        plan = json.loads(run(claude_setup, ["plan"] + args)[1])
        self.assertTrue(any(i["op"] == "conflict" and "ctrl+x d" in i["detail"] for i in plan["items"]))
        run(claude_setup, ["apply"] + args)
        kb = json.loads((self.h / "keybindings.json").read_text())["bindings"][0]["bindings"]
        self.assertEqual(kb["ctrl+x d"], "other:action")
        self.assertEqual(kb["ctrl+x f"], "theme:editCustom")
        stops = json.loads((self.h / "settings.json").read_text())["hooks"]["Stop"]
        self.assertEqual(len(stops), 2)
        self.assertEqual(stops[0]["hooks"][0]["command"], "mine")
        self.assertIn("questions_stop.py", stops[1]["hooks"][0]["command"])
        self.assertNotIn("enabledPlugins", json.loads((self.h / "settings.json").read_text()))
        self.assertFalse((self.h / "rules").exists())  # the root is a repo: rules stay at project level
        run(claude_setup, ["apply", "--replace", "keybindings"] + args)
        kb = json.loads((self.h / "keybindings.json").read_text())["bindings"][0]["bindings"]
        self.assertEqual(kb["ctrl+x d"], "theme:toggleSyntaxHighlighting")

    def test_unparsable_settings_left_alone(self):
        (self.r / ".claude").mkdir()
        (self.r / ".claude/settings.json").write_text("{not json")
        plan = json.loads(run(claude_setup, ["plan"] + self.base)[1])
        self.assertTrue(any(i["op"] == "error" for i in plan["items"]))
        run(claude_setup, ["apply"] + self.base)
        self.assertEqual((self.r / ".claude/settings.json").read_text(), "{not json")

    def test_stale_or_form_drift_hook_replaced(self):
        (self.r / ".claude").mkdir()
        old = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/effort_drift.py" || python "$CLAUDE_PROJECT_DIR/.claude/hooks/effort_drift.py"'
        (self.r / ".claude/settings.json").write_text(json.dumps({"hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": old}]}]}}))
        run(claude_setup, ["apply"] + self.base)
        cmds = [h["command"] for e in json.loads((self.r / ".claude/settings.json").read_text())["hooks"]["SessionStart"] for h in e["hooks"]]
        self.assertFalse(any(" || " in c for c in cmds))
        self.assertEqual(sum("effort_drift.py" in c for c in cmds), 1)


class Start(unittest.TestCase):
    def test_plan_only_without_yes(self):
        r, h = repo(), pathlib.Path(tempfile.mkdtemp())
        rc, out, _ = run(start, ["--root", str(r), "--home", str(h)])
        self.assertEqual(rc, 0)
        self.assertFalse((r / ".claude").exists())

    def test_yes_applies_and_verifies(self):
        r, h = repo(), pathlib.Path(tempfile.mkdtemp())
        rc, out, _ = run(start, ["--profile", "solo", "--yes", "--root", str(r), "--home", str(h)])
        self.assertEqual(rc, 0, out)
        self.assertIn("0 failed", out)
        self.assertIn("warn mode", out)

    def test_tune_config_touches_only_existing_keys(self):
        f = pathlib.Path(tempfile.mkdtemp()) / "config.json"
        f.write_text(json.dumps({"enforcement": {"mode": "block"}, "watcher": {"push_trains": True, "merge_on_green": True}}))
        notes = start.tune_config(f, "solo")
        d = json.loads(f.read_text())
        self.assertEqual(d["enforcement"]["mode"], "warn")
        self.assertEqual(d["watcher"], {"push_trains": False, "merge_on_green": False})  # open_prs was absent: not added
        self.assertEqual(len(notes), 3)

    def test_profiles_differ_only_in_watcher_and_target(self):
        self.assertEqual(start.PROFILES["solo"]["target"], "project")
        self.assertEqual(start.PROFILES["full"]["target"], "both")
        self.assertFalse(start.PROFILES["team"]["watcher"]["merge_on_green"])
        self.assertTrue(start.PROFILES["full"]["watcher"]["merge_on_green"])

    def test_existing_delivery_config_left_alone(self):
        r, h = repo(), pathlib.Path(tempfile.mkdtemp())
        (r / ".delivery").mkdir()
        (r / ".delivery/config.json").write_text('{"enforcement": {"mode": "block"}}')
        _, out, _ = run(start, ["--yes", "--root", str(r), "--home", str(h)])
        self.assertIn("left alone", out)
        self.assertEqual(json.loads((r / ".delivery/config.json").read_text())["enforcement"]["mode"], "block")


def fake_plugin(home, name, version, doctor_exit=None, line="all good"):
    d = home / "cache" / name / version
    (d / "scripts").mkdir(parents=True)
    if doctor_exit is not None:
        (d / "scripts/doctor.py").write_text(f"import sys\nprint({line!r})\nsys.exit({doctor_exit})\n")
    return {"scope": "project", "installPath": str(d), "version": version}


class Doctor(unittest.TestCase):
    def setUp(self):
        self.h = pathlib.Path(tempfile.mkdtemp())
        self.r = repo()

    def write(self, plugins):
        (self.h / "plugins").mkdir(exist_ok=True)
        (self.h / "plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": plugins}))

    def test_one_line_each_and_fail_exit(self):
        self.write({"luismc-a@m": [fake_plugin(self.h, "luismc-a", "1.0.0", 0)],
                    "luismc-b@m": [fake_plugin(self.h, "luismc-b", "1.0.0", 1, "FAIL hooks")],
                    "luismc-c@m": [fake_plugin(self.h, "luismc-c", "1.0.0", 2, "no .delivery")],
                    "luismc-d@m": [fake_plugin(self.h, "luismc-d", "1.0.0")]})
        rc, out, _ = run(doctor, ["--root", str(self.r), "--home", str(self.h)])
        self.assertEqual(rc, 1)
        lines = out.strip().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[0].startswith("ok") and "luismc-a" in lines[0])
        self.assertTrue(lines[1].startswith("FAIL"))
        self.assertTrue(lines[2].startswith("n/a"))
        self.assertIn("no doctor", lines[3])

    def test_drift_two_versions_marketplace_and_stamp(self):
        self.write({"luismc-a@m": [fake_plugin(self.h, "luismc-a", "1.0.0", 0), fake_plugin(self.h, "luismc-a", "1.2.0", 0)]})
        mk = self.h / "mk"
        (mk / "claude/plugins/a/.claude-plugin").mkdir(parents=True)
        (mk / "claude/plugins/a/.claude-plugin/plugin.json").write_text('{"name": "luismc-a", "version": "1.3.0"}')
        (self.h / "plugins/known_marketplaces.json").write_text(json.dumps({"m": {"installLocation": str(mk)}}))
        (self.r / ".claude").mkdir()
        (self.r / ".claude/plugin-versions.json").write_text('{"applied": {"luismc-a": "1.0.0"}}')
        rc, out, _ = run(doctor, ["--root", str(self.r), "--home", str(self.h)])
        self.assertEqual(rc, 0)  # drift warns, never fails
        self.assertEqual(out.count("DRIFT"), 3, out)

    def test_no_drift_no_line(self):
        self.write({"luismc-a@m": [fake_plugin(self.h, "luismc-a", "1.0.0", 0)]})
        self.assertNotIn("DRIFT", run(doctor, ["--root", str(self.r), "--home", str(self.h)])[1])

    def test_delivery_doctor_is_called_with_self_check(self):
        d = self.h / "cache/luismc-delivery/1"
        (d / "scripts").mkdir(parents=True)
        (d / "scripts/delivery_doctor.py").write_text("import sys\nprint('args', sys.argv[1:2])\n")
        self.write({"luismc-delivery@m": [{"installPath": str(d), "version": "1"}]})
        self.assertIn("self-check", run(doctor, ["--root", str(self.r), "--home", str(self.h)])[1])


class Scaffold(unittest.TestCase):
    def test_add_update_keep_seed(self):
        r = pathlib.Path(tempfile.mkdtemp())
        rc, out, _ = run(scaffold, ["apply", "--track", "ts", "--root", str(r)])
        self.assertEqual(rc, 0)
        self.assertTrue((r / ".githooks/pre-commit").stat().st_mode & 0o100)
        self.assertEqual(run(scaffold, ["status", "--root", str(r)])[0], 0)
        man = json.loads((r / ".dev-standards/scaffold.json").read_text())
        self.assertEqual(man["track"], "ts")
        # simulate an older template: the disk file matches the manifest but not the template
        (r / ".prettierrc").write_text("old\n")
        man["files"][".prettierrc"] = scaffold.sha(b"old\n")
        # an owner edit
        (r / ".prettierignore").write_text("mine\n")
        # a seed file edited by the owner
        (r / "tsconfig.json").write_text("{}\n")
        (r / ".dev-standards/scaffold.json").write_text(json.dumps(man))
        out = run(scaffold, ["plan", "--root", str(r)])[1]
        self.assertIn("update .prettierrc", out)
        self.assertIn("keep   .prettierignore", out)
        self.assertIn("seed   tsconfig.json", out)
        run(scaffold, ["update", "--root", str(r)])
        self.assertNotEqual((r / ".prettierrc").read_text(), "old\n")
        self.assertEqual((r / ".prettierignore").read_text(), "mine\n")
        self.assertEqual((r / "tsconfig.json").read_text(), "{}\n")
        self.assertEqual(run(scaffold, ["status", "--root", str(r)])[0], 1)

    def test_track_needed_and_not_switchable(self):
        r = pathlib.Path(tempfile.mkdtemp())
        self.assertEqual(run(scaffold, ["plan", "--root", str(r)])[0], 2)
        run(scaffold, ["apply", "--track", "go", "--root", str(r)])
        self.assertEqual(run(scaffold, ["plan", "--track", "ts", "--root", str(r)])[0], 2)

    def test_every_track_has_files(self):
        for t in scaffold.TRACKS:
            self.assertGreater(len(scaffold.template(t)), 3, t)


class Skills(unittest.TestCase):
    def fm(self, path):
        t = path.read_text("utf-8")
        return t.split("---")[1]

    def test_one_time_skills_hidden_from_the_model(self):
        for n in ("claude-setup", "start", "tech-stack-setup"):
            self.assertIn("disable-model-invocation: true", self.fm(PS / "skills" / n / "SKILL.md"), n)
        self.assertNotIn("disable-model-invocation", self.fm(PS / "skills/doctor/SKILL.md"))

    def test_claude_setup_skill_is_short_and_calls_the_script(self):
        t = (PS / "skills/claude-setup/SKILL.md").read_text("utf-8")
        self.assertLess(len(t), 3500)
        for w in ("claude_setup.py", "plan", "apply", "verify"):
            self.assertIn(w, t)

    def test_tech_stack_setup_calls_scaffold(self):
        self.assertIn("scaffold.py apply", (PS / "skills/tech-stack-setup/SKILL.md").read_text("utf-8"))

    def test_every_plugin_readme_opens_with_the_four_answers(self):
        for d in sorted(PLUGINS.iterdir()):
            r = d / "README.md"
            if not r.is_file():
                continue
            head = r.read_text("utf-8").split("## What it does")[0]
            for w in ("**What you get:**", "**Install:**", "**First command:**", "**Turn off:**"):
                self.assertIn(w, head, f"{d.name} {w}")


if __name__ == "__main__":
    unittest.main(verbosity=1)
