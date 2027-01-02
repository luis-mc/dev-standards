#!/usr/bin/env python3
"""One first-run command: set a project up with a profile, in warn mode, then check it.

    start.py [--profile solo|team|full] [--root DIR] [--home DIR] [--yes] [--marketplace NAME]

Without --yes it prints the plan (claude_setup.py plan) and stops. With --yes it:
  1. applies the claude-setup plan for the profile,
  2. writes .delivery/config.json through the delivery plugin when the plugin is installed and the file is absent,
  3. sets the profile's values only on keys that already exist in that new file, and only then (warn mode first:
     `enforcement.mode` stays or becomes "warn"; an existing config is never touched),
  4. runs verify and the doctor, and prints the next step.

Profiles:
  solo  one person: project config, model split, plugins on, watcher off (no pushing or merging by script).
  team  project config, plugins on, watcher pushes trains and opens pull requests; merges stay by hand.
  full  team, plus the user-level pieces (questions Stop hook, chords) and the watcher merges a green pull request.

Turn off: remove the plugin entries from .claude/settings.json, or set `enforcement.mode` to "off" in .delivery/config.json.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import claude_setup  # noqa: E402
import doctor  # noqa: E402

PROFILES = {
    "solo": {"target": "project", "watcher": {"push_trains": False, "open_prs": False, "merge_on_green": False}},
    "team": {"target": "project", "watcher": {"push_trains": True, "open_prs": True, "merge_on_green": False}},
    "full": {"target": "both", "watcher": {"push_trains": True, "open_prs": True, "merge_on_green": True}},
}


def tune_config(path: Path, profile: str) -> list[str]:
    """Warn mode first. Touch only keys that exist in the file."""
    try:
        cfg = json.loads(path.read_text("utf-8"))
    except (OSError, ValueError):
        return []
    notes = []
    enf = cfg.get("enforcement")
    if isinstance(enf, dict) and "mode" in enf and enf["mode"] != "warn":
        notes.append("enforcement.mode: %s -> warn" % enf["mode"])
        enf["mode"] = "warn"
    w = cfg.get("watcher")
    if isinstance(w, dict):
        for k, v in PROFILES[profile]["watcher"].items():
            if k in w and w[k] != v:
                notes.append("watcher.%s: %s -> %s" % (k, w[k], v))
                w[k] = v
    if notes:
        path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", "utf-8")
    return notes


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="start.py", description=__doc__.splitlines()[0])
    ap.add_argument("--profile", choices=sorted(PROFILES), default="solo")
    ap.add_argument("--root", default=".")
    ap.add_argument("--home")
    ap.add_argument("--marketplace")
    ap.add_argument("--yes", action="store_true")
    a = ap.parse_args(argv)
    prof = PROFILES[a.profile]
    base = ["--root", a.root, "--target", prof["target"]]
    if a.home:
        base += ["--home", a.home]
    if a.marketplace:
        base += ["--marketplace", a.marketplace]
    if not a.yes:
        print("start: profile %s. Plan only; add --yes to apply." % a.profile)
        return claude_setup.main(["plan"] + base)
    claude_setup.main(["apply"] + base)
    root = Path(a.root).resolve()
    cfg = root / ".delivery/config.json"
    c = claude_setup.Ctx(claude_setup.parser().parse_args(["verify"] + base))
    if not cfg.exists():
        dl = claude_setup.installed_plugin_root(c, "luismc-delivery")
        script = dl / "scripts/delivery_ci_install.py" if dl else None
        if script and script.is_file():
            r = subprocess.run([sys.executable, str(script), "install", "--only", "config,settings", "--root", str(root)],
                               capture_output=True, text=True)
            print("delivery config: %s" % ("written" if r.returncode == 0 else "failed: " + (r.stderr or r.stdout).strip()[:200]))
            if r.returncode == 0:
                for n in tune_config(cfg, a.profile):
                    print("  " + n)
        else:
            print("delivery config: skipped, luismc-delivery is not installed")
    else:
        print("delivery config: already there, left alone")
    print("--- verify")
    rc = claude_setup.cmd_verify(c)
    print("--- doctor")
    doctor.main(["--root", str(root)] + (["--home", a.home] if a.home else []))
    print("next: run /reload-plugins, then commit the new files on a task branch. Enforcement starts in warn mode.")
    return rc


if __name__ == "__main__":
    sys.exit(main())
