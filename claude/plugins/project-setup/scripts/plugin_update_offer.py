#!/usr/bin/env python3
"""SO9, DL628: offer the new project config when the files claude-setup writes would change, and offer the hardened settings preset.

  python3 plugin_update_offer.py hook                 SessionStart hook: prints the offers as additionalContext
  python3 plugin_update_offer.py status               what would change (writes nothing)
  python3 plugin_update_offer.py apply                record the current files as applied (after claude-setup ran)
  python3 plugin_update_offer.py decline              record the current files as declined (not asked again until they change)
  python3 plugin_update_offer.py harden plan          show what the hardened preset would add to .claude/settings.json (writes nothing)
  python3 plugin_update_offer.py harden apply --yes   merge the preset into .claude/settings.json (only after the owner said yes)
  python3 plugin_update_offer.py harden decline       do not ask about the preset again until it changes

The stamp is `.claude/plugin-versions.json` in the project: {"applied": {plugin: version}, "declined": {...},
"files": {path: hash}, "declined_files": {path: hash}, "hardened": "declined" | "applied", "hardened_hash": hash}.
A plugin version change alone asks nothing: the offer fires only when a file that claude-setup writes differs from the
applied one, and it lists the changed files, hook files first. The preset is never applied by the hook: it is offered,
the owner is asked, and only `harden apply --yes` writes it. A project is one that turns on a luismc plugin in
`.claude/settings.json`; any other directory gets no offer. Fails open. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

STAMP = Path(".claude/plugin-versions.json")
SETTINGS = Path(".claude/settings.json")
PLUGIN_GLOB = "claude/plugins/*/.claude-plugin/plugin.json"
ASSETS = Path("claude/plugins/project-setup/skills/claude-setup/assets")
PRESET = Path("presets/hardened-settings.json")  # inside ASSETS; offered, never part of the update offer
# Files the skill copies byte for byte, so a project copy can be compared with the asset.
VERBATIM = (".claude/hooks/", ".claude/statusline.sh", ".claude/agents/", ".claude/output-styles/")
MAX_LISTED = 15


def project_root() -> Path:
    for key in ("CLAUDE_PROJECT_DIR",):
        if os.environ.get(key):
            return Path(os.environ[key])
    return Path.cwd()


def read_json(p: Path) -> dict:
    try:
        d = json.loads(p.read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def uses_luismc(root: Path) -> bool:
    plugins = read_json(root / SETTINGS).get("enabledPlugins")
    return isinstance(plugins, dict) and any(k.startswith("luismc-") and v for k, v in plugins.items())


def marketplace_root(config_dir: Path | None = None) -> Path | None:
    cfg = config_dir or Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    known = read_json(cfg / "plugins/known_marketplaces.json")
    for entry in known.values():
        loc = entry.get("installLocation") if isinstance(entry, dict) else None
        if loc and any(Path(loc).glob(PLUGIN_GLOB)):
            return Path(loc)
    return None


def installed(config_dir: Path | None = None) -> dict[str, str]:
    """Plugin name -> version of the marketplace checkout the plugins are installed from."""
    root = marketplace_root(config_dir)
    out: dict[str, str] = {}
    for f in sorted(root.glob(PLUGIN_GLOB)) if root else []:
        d = read_json(f)
        if d.get("name") and d.get("version"):
            out[str(d["name"])] = str(d["version"])
    return out


def digest(p: Path) -> str:
    """Hash of a file with line endings normalised, so a Windows checkout does not look changed."""
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16]


def setup_files(config_dir: Path | None = None) -> dict[str, str]:
    """Asset path (relative to the assets folder) -> hash, for every file claude-setup can write."""
    mk = marketplace_root(config_dir)
    base = mk / ASSETS if mk else None
    out: dict[str, str] = {}
    if base and base.is_dir():
        for f in sorted(base.rglob("*")):
            rel = f.relative_to(base).as_posix()
            if f.is_file() and not rel.startswith("presets/") and "__pycache__" not in rel:
                out[rel] = digest(f)
    return out


def project_path(rel: str) -> str | None:
    """Where claude-setup puts an asset in the project, for the assets it copies unchanged; else None."""
    return rel if rel.startswith(VERBATIM) else None


def changed_files(now: dict[str, str], stamp: dict, root: Path) -> list[str]:
    """Asset files that differ from what was applied. With no recorded hashes, only files copied unchanged
    can be judged, against the project's own copy."""
    applied = stamp.get("files")
    out = []
    for rel, h in now.items():
        if isinstance(applied, dict):
            if applied.get(rel) != h:
                out.append(rel)
            continue
        target = project_path(rel)
        if target and (not (root / target).is_file() or digest(root / target) != h):
            out.append(rel)
    return out


def is_marketplace_source(root: Path) -> bool:
    """True in the repository that holds the plugins themselves: it builds them, so it is never offered an update of them."""
    return (root / ".claude-plugin/marketplace.json").is_file() and any(root.glob(PLUGIN_GLOB))


def _listing(files: list[str]) -> list[str]:
    hooks = [f for f in files if f.startswith(".claude/hooks/") or f == ".claude/statusline.sh"]
    rest = [f for f in files if f not in hooks]
    lines = []
    if hooks:
        lines.append("hook files: " + ", ".join(hooks[:MAX_LISTED]))
    if rest:
        more = f" (and {len(rest) - MAX_LISTED} more)" if len(rest) > MAX_LISTED else ""
        lines.append("other files: " + ", ".join(rest[:MAX_LISTED]) + more)
    return lines


def offer(root: Path, config_dir: Path | None = None) -> str:
    """The update offer text, or '' when no file claude-setup writes would change."""
    if not uses_luismc(root) or is_marketplace_source(root):
        return ""
    now = setup_files(config_dir)
    if not now:
        return ""
    stamp = read_json(root / STAMP)
    if stamp.get("declined_files") == now:
        return ""
    files = changed_files(now, stamp, root)
    if not files:
        return ""
    me = Path(__file__).resolve()
    return (
        "The files claude-setup writes have changed since this project was last set up:\n- " + "\n- ".join(_listing(files)) + "\n"
        "Ask the owner now, once, with AskUserQuestion: apply the new project config? Yes: run "
        f"/luismc-project-setup:claude-setup (it adds what is missing and never overwrites), then `python3 {me} apply`. "
        f"No: run `python3 {me} decline`; it is not asked again until one of these files changes. "
        "When you tell the owner to commit the config change, suggest the branch name `<task>-integration`: the session guard "
        "refuses a ready pull request from any other branch name."
    )


# --- hardened settings preset ---------------------------------------------------------------

def preset(config_dir: Path | None = None) -> dict:
    mk = marketplace_root(config_dir)
    return read_json(mk / ASSETS / PRESET) if mk else {}


def preset_hash(p: dict) -> str:
    return hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()[:16]


def merge_plan(current: dict, want: dict, path: str = "") -> tuple[dict, list[str], list[str]]:
    """Merge `want` into a copy of `current`. Returns (merged, added, kept).
    Adds missing keys, adds list items that are missing, and never changes a value the project already set:
    a differing value goes to `kept` so the owner sees it."""
    merged = json.loads(json.dumps(current))
    added: list[str] = []
    kept: list[str] = []
    for k, v in want.items():
        here = f"{path}.{k}" if path else k
        if k not in merged:
            merged[k] = v
            added.append(here)
        elif isinstance(v, dict) and isinstance(merged[k], dict):
            merged[k], a, c = merge_plan(merged[k], v, here)
            added += a
            kept += c
        elif isinstance(v, list) and isinstance(merged[k], list):
            new = [x for x in v if x not in merged[k]]
            if new:
                merged[k] = merged[k] + new
                added.append(f"{here} (+{len(new)})")
        elif merged[k] != v:
            kept.append(f"{here} (yours: {json.dumps(merged[k])}, preset: {json.dumps(v)})")
    return merged, added, kept


def harden_plan(root: Path, config_dir: Path | None = None):
    want = preset(config_dir)
    cur = read_json(root / SETTINGS)
    merged, added, kept = merge_plan(cur, want)
    return want, merged, added, kept


def harden_offer(root: Path, config_dir: Path | None = None) -> str:
    """The preset offer text, or '' when it is applied, declined, or has nothing to add."""
    if not uses_luismc(root) or is_marketplace_source(root):
        return ""
    want, _merged, added, _kept = harden_plan(root, config_dir)
    if not want or not added:
        return ""
    stamp = read_json(root / STAMP)
    if stamp.get("hardened") == "declined" and stamp.get("hardened_hash") == preset_hash(want):
        return ""
    me = Path(__file__).resolve()
    return (
        "Optional: a hardened settings preset is available (sandbox with failIfUnavailable, a network allow list, deny rules "
        "for secret files). It is not applied on its own. Ask the owner once with AskUserQuestion whether to apply it. "
        "The sandbox needs Linux, macOS or WSL2: with failIfUnavailable true, a machine without it (native Windows) "
        "cannot run commands, so say so when asking. "
        f"Show the change first with `python3 {me} harden plan`. Yes: `python3 {me} harden apply --yes` "
        f"(it adds keys, never changes a value the project set). No: `python3 {me} harden decline`."
    )


def harden(root: Path, action: str, yes: bool, config_dir: Path | None = None) -> tuple[int, str]:
    want, merged, added, kept = harden_plan(root, config_dir)
    if not want:
        return 1, "hardened preset not found in the installed plugins"
    if action == "plan":
        lines = ["hardened preset: adds " + (", ".join(added) if added else "nothing (already in .claude/settings.json)")]
        if kept:
            lines.append("left as you set it: " + "; ".join(kept))
        lines.append("nothing was written")
        return 0, "\n".join(lines)
    stamp = read_json(root / STAMP)
    if action == "decline":
        stamp.update(hardened="declined", hardened_hash=preset_hash(want))
        _write(root / STAMP, stamp)
        return 0, "harden: declined; not asked again until the preset changes"
    if action == "apply":
        if not yes:
            return 2, "harden apply needs --yes, after the owner said yes"
        if added:
            _write(root / SETTINGS, merged)
        stamp.update(hardened="applied", hardened_hash=preset_hash(want))
        _write(root / STAMP, stamp)
        note = "; left as you set it: " + "; ".join(kept) if kept else ""
        return 0, "harden: added " + (", ".join(added) if added else "nothing") + note
    return 2, __doc__ or ""


def _write(p: Path, data: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2, sort_keys=p.name == "plugin-versions.json") + "\n", "utf-8")


def write_stamp(root: Path, key: str, config_dir: Path | None = None) -> dict[str, str]:
    now = installed(config_dir)
    files = setup_files(config_dir)
    stamp = read_json(root / STAMP)
    stamp[key] = now
    if key == "applied":
        stamp["files"] = files
        stamp.pop("declined", None)
        stamp.pop("declined_files", None)
    else:
        stamp["declined_files"] = files
    _write(root / STAMP, stamp)
    return now


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "hook"
    try:
        root = project_root()
        if cmd == "hook":
            try:
                sys.stdin.read()
            except Exception:
                pass
            text = "\n\n".join(t for t in (offer(root), harden_offer(root)) if t)
            if text:
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
        elif cmd == "status":
            print("\n\n".join(t for t in (offer(root), harden_offer(root)) if t) or "project setup is in step with the plugins")
        elif cmd in ("apply", "decline"):
            now = write_stamp(root, "applied" if cmd == "apply" else "declined")
            print(f"{cmd}: recorded {len(now)} plugin versions and {len(setup_files())} setup files in {STAMP}")
        elif cmd == "harden":
            code, msg = harden(root, argv[2] if len(argv) > 2 else "plan", "--yes" in argv)
            print(msg)
            return code
        else:
            print(__doc__)
            return 2
    except Exception as e:  # fail open: a hook must never break a session
        if cmd != "hook":
            print(f"plugin_update_offer: {e}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
