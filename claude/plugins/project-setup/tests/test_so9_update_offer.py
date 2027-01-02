#!/usr/bin/env python3
"""SO9: the plugin update offer (scripts/plugin_update_offer.py)."""
import json
import os
import subprocess
import sys
import unittest
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "plugin_update_offer.py"
sys.path.insert(0, str(SCRIPT.parent))
import plugin_update_offer as U  # noqa: E402


ASSETS = "claude/plugins/project-setup/skills/claude-setup/assets"
FILES = {".claude/hooks/a.py": "print(1)\n", ".claude/statusline.sh": "echo 1\n", ".claude/rules/r.md": "rule\n"}


def make_world(tmp: Path, versions: dict, enabled=True, stamp=None, files=None, preset=True):
    """A config dir with one marketplace checkout (plugins and claude-setup assets) and a project."""
    mk = tmp / "mk"
    for name, ver in versions.items():
        d = mk / "claude/plugins" / name.replace("luismc-", "") / ".claude-plugin"
        d.mkdir(parents=True)
        (d / "plugin.json").write_text(json.dumps({"name": name, "version": ver}), "utf-8")
    for rel, text in (FILES if files is None else files).items():
        f = mk / ASSETS / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, "utf-8")
    if preset:
        f = mk / ASSETS / "presets/hardened-settings.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"sandbox": {"enabled": True, "failIfUnavailable": True},
                                 "permissions": {"deny": ["Read(**/.env)"]}}), "utf-8")
    cfg = tmp / "cfg"
    (cfg / "plugins").mkdir(parents=True)
    (cfg / "plugins/known_marketplaces.json").write_text(json.dumps({"m": {"installLocation": str(mk)}}), "utf-8")
    proj = tmp / "proj"
    (proj / ".claude").mkdir(parents=True)
    if enabled:
        (proj / ".claude/settings.json").write_text(json.dumps({"enabledPlugins": {"luismc-docs@m": True}}), "utf-8")
    if stamp is not None:
        (proj / ".claude/plugin-versions.json").write_text(json.dumps(stamp), "utf-8")
    return proj, cfg


def applied_stamp(cfg, version="2.17.0"):
    """A stamp as `apply` writes it: the current asset hashes."""
    return {"applied": {"luismc-docs": version}, "files": U.setup_files(cfg)}


class UpdateOffer(unittest.TestCase):
    def test_no_offer_when_only_a_version_changed(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"}, preset=False)
            (proj / ".claude/plugin-versions.json").write_text(json.dumps(applied_stamp(cfg)), "utf-8")
            assert U.offer(proj, cfg) == ""

    def test_offer_lists_changed_hook_files(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            stamp = applied_stamp(cfg)
            (Path(t) / "mk" / ASSETS / ".claude/hooks/a.py").write_text("print(2)\n", "utf-8")
            (Path(t) / "mk" / ASSETS / ".claude/rules/r.md").write_text("rule 2\n", "utf-8")
            (proj / ".claude/plugin-versions.json").write_text(json.dumps(stamp), "utf-8")
            text = U.offer(proj, cfg)
            assert "hook files: .claude/hooks/a.py" in text and "other files: .claude/rules/r.md" in text
            assert "statusline" not in text and "AskUserQuestion" in text and "claude-setup" in text

    def test_line_endings_do_not_count_as_a_change(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            stamp = applied_stamp(cfg)
            (Path(t) / "mk" / ASSETS / ".claude/hooks/a.py").write_bytes(b"print(1)\r\n")
            (proj / ".claude/plugin-versions.json").write_text(json.dumps(stamp), "utf-8")
            assert U.offer(proj, cfg) == ""

    def test_no_offer_in_the_marketplace_source_repository(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            assert "hook files" in U.offer(proj, cfg)
            (proj / ".claude-plugin").mkdir()
            (proj / ".claude-plugin/marketplace.json").write_text("{}", "utf-8")
            d = proj / "claude/plugins/docs/.claude-plugin"
            d.mkdir(parents=True)
            (d / "plugin.json").write_text(json.dumps({"name": "luismc-docs", "version": "2.19.0"}), "utf-8")
            assert U.offer(proj, cfg) == "" and U.harden_offer(proj, cfg) == ""

    def test_no_offer_when_declined_or_not_a_project(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            U.write_stamp(proj, "declined", cfg)
            assert U.offer(proj, cfg) == ""
            (Path(t) / "mk" / ASSETS / ".claude/hooks/a.py").write_text("print(3)\n", "utf-8")
            assert "a.py" in U.offer(proj, cfg)  # a changed file asks again
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"}, enabled=False)
            assert U.offer(proj, cfg) == "" and U.harden_offer(proj, cfg) == ""

    def test_no_stamp_compares_copied_files_with_the_project(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            assert "hook files: .claude/hooks/a.py, .claude/statusline.sh" in U.offer(proj, cfg)
            for rel, text in FILES.items():
                f = proj / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(text, "utf-8")
            assert U.offer(proj, cfg) == ""  # same copies: nothing would change, and rendered files cannot be judged

    def test_apply_writes_the_stamp_with_file_hashes(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            U.write_stamp(proj, "applied", cfg)
            stamp = json.loads((proj / ".claude/plugin-versions.json").read_text("utf-8"))
            assert stamp["applied"] == {"luismc-docs": "2.19.0"} and set(stamp["files"]) == set(FILES)
            assert U.offer(proj, cfg) == ""

    def test_hook_prints_json_and_fails_open(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_CONFIG_DIR": str(cfg)}
            r = subprocess.run([sys.executable, str(SCRIPT), "hook"], input="{}", capture_output=True, text=True, env=env)
            assert r.returncode == 0
            out = json.loads(r.stdout)["hookSpecificOutput"]
            assert out["hookEventName"] == "SessionStart" and "hook files" in out["additionalContext"]
            assert "hardened settings preset" in out["additionalContext"]
            env["CLAUDE_CONFIG_DIR"] = str(Path(t) / "nowhere")
            r = subprocess.run([sys.executable, str(SCRIPT), "hook"], input="{}", capture_output=True, text=True, env=env)
            assert r.returncode == 0 and r.stdout == ""

    def test_hooks_json_runs_the_script(self):
        h = json.loads((HERE.parent / "hooks/hooks.json").read_text("utf-8"))
        cmd = h["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        assert "plugin_update_offer.py" in cmd and "${CLAUDE_PLUGIN_ROOT}" in cmd


class HardenedPreset(unittest.TestCase):
    def test_offered_never_applied_by_the_hook(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            before = (proj / ".claude/settings.json").read_text("utf-8")
            text = U.harden_offer(proj, cfg)
            assert "AskUserQuestion" in text and "failIfUnavailable" in text and "harden apply --yes" in text
            env = {**os.environ, "CLAUDE_PROJECT_DIR": str(proj), "CLAUDE_CONFIG_DIR": str(cfg)}
            subprocess.run([sys.executable, str(SCRIPT), "hook"], input="{}", capture_output=True, text=True, env=env)
            assert (proj / ".claude/settings.json").read_text("utf-8") == before
            assert not (proj / ".claude/plugin-versions.json").exists()

    def test_plan_writes_nothing_and_apply_needs_yes(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            before = (proj / ".claude/settings.json").read_text("utf-8")
            code, msg = U.harden(proj, "plan", False, cfg)
            assert code == 0 and "sandbox" in msg and "nothing was written" in msg
            code, msg = U.harden(proj, "apply", False, cfg)
            assert code == 2 and (proj / ".claude/settings.json").read_text("utf-8") == before

    def test_apply_adds_keys_and_keeps_project_values(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            s = json.loads((proj / ".claude/settings.json").read_text("utf-8"))
            s["sandbox"] = {"enabled": False}
            s["permissions"] = {"deny": ["Read(x)"], "allow": ["Bash(ls)"]}
            (proj / ".claude/settings.json").write_text(json.dumps(s), "utf-8")
            code, msg = U.harden(proj, "apply", True, cfg)
            assert code == 0 and "left as you set it" in msg and "sandbox.enabled" in msg
            got = json.loads((proj / ".claude/settings.json").read_text("utf-8"))
            assert got["sandbox"]["enabled"] is False and got["sandbox"]["failIfUnavailable"] is True
            assert got["permissions"]["deny"] == ["Read(x)", "Read(**/.env)"] and got["permissions"]["allow"] == ["Bash(ls)"]
            assert "enabledPlugins" in got

    def test_no_second_offer_after_apply_or_decline(self):
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            U.harden(proj, "decline", False, cfg)
            assert U.harden_offer(proj, cfg) == ""
        with tempfile.TemporaryDirectory() as t:
            proj, cfg = make_world(Path(t), {"luismc-docs": "2.19.0"})
            U.harden(proj, "apply", True, cfg)
            assert U.harden_offer(proj, cfg) == ""  # nothing left to add
            # a new preset value asks again after a decline
            U.harden(proj, "decline", False, cfg)
            f = Path(t) / "mk" / ASSETS / "presets/hardened-settings.json"
            f.write_text(json.dumps({"permissions": {"deny": ["Read(**/new)"]}}), "utf-8")
            assert "harden apply" in U.harden_offer(proj, cfg)

    def test_shipped_preset_has_the_three_parts(self):
        p = json.loads((HERE.parent / "skills/claude-setup/assets/presets/hardened-settings.json").read_text("utf-8"))
        assert p["sandbox"]["enabled"] is True and p["sandbox"]["failIfUnavailable"] is True
        assert p["sandbox"]["network"]["allowedDomains"]
        deny = p["permissions"]["deny"]
        assert any(".env" in d for d in deny) and any("*.pem" in d for d in deny) and all(d.startswith("Read(") for d in deny)


if __name__ == "__main__":
    unittest.main()
