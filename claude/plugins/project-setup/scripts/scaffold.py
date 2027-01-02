#!/usr/bin/env python3
"""Scripted scaffolding for tech-stack-setup: copy the tooling of one track, and update it later.

    scaffold.py plan   --track ts|go|rust|dotnet [--root DIR]
    scaffold.py apply  --track ts|go|rust|dotnet [--root DIR]
    scaffold.py update [--root DIR]            the same as apply, for the track recorded in the manifest
    scaffold.py status [--root DIR]

What it copies: `assets/tooling/shared/` and `assets/tooling/<track>/`, to the same relative paths in the root.
The manifest `.dev-standards/scaffold.json` holds the track, the plugin version and the SHA-256 of each file as
it was written. Each file gets one state:

    add      the file is absent: write it
    ok       the file equals the template
    update   the file still equals what was written before and the template changed: replace it
    keep     the file was edited here (it differs from what was written): leave it, show it
    seed     a file the owner edits after the first copy (lockfile, workspace manifest, quarantine list,
             lint config with placeholders): written once, never replaced

`apply` writes only `add` and `update` files and the manifest. It never deletes a file and never commits.
The pre-commit hook is made executable. The delivery plugin's installer (CI, delivery scripts) is a separate
step. The stack choice and the product modules stay with the model. Standard library only.
Exit codes: 0 done, 1 a file needs attention (`keep`) on `status`, 2 bad arguments.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import stat
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
TOOLING = PLUGIN / "skills/tech-stack-setup/assets/tooling"
TRACKS = ("ts", "go", "rust", "dotnet")
MANIFEST = Path(".dev-standards/scaffold.json")
SEEDS = {"e2e/quarantine.json", "Cargo.lock", "Cargo.toml", ".golangci.yml", "tsconfig.json", "turbo.jsonc",
         "tests/Guards/Guards.csproj", "playwright.config.ts", "eslint.config.mjs", ".dependency-cruiser.cjs"}
EXEC = {".githooks/pre-commit"}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def version() -> str:
    try:
        return json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text("utf-8")).get("version", "?")
    except (OSError, ValueError):
        return "?"


def template(track: str) -> dict[str, bytes]:
    out: dict[str, bytes] = {}
    for part in ("shared", track):
        base = TOOLING / part
        for f in sorted(base.rglob("*")):
            if f.is_file():
                out[f.relative_to(base).as_posix()] = f.read_bytes()
    return out


def load(root: Path) -> dict:
    try:
        d = json.loads((root / MANIFEST).read_text("utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def plan(root: Path, track: str) -> list[dict]:
    man = load(root).get("files", {})
    rows = []
    for rel, data in template(track).items():
        p = root / rel
        new = sha(data)
        if not p.exists():
            st = "add"
        else:
            cur = sha(p.read_bytes())
            if cur == new:
                st = "ok"
            elif rel in SEEDS:
                st = "seed"
            elif man.get(rel) == cur:
                st = "update"
            else:
                st = "keep"
        rows.append({"path": rel, "state": st, "sha256": new})
    return rows


def apply(root: Path, track: str) -> list[dict]:
    rows = plan(root, track)
    tpl = template(track)
    files = dict(load(root).get("files", {}))
    for r in rows:
        rel = r["path"]
        p = root / rel
        if r["state"] in ("add", "update"):
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(tpl[rel])
            if rel in EXEC:
                p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            files[rel] = r["sha256"]
        elif r["state"] == "ok":
            files[rel] = r["sha256"]
    m = root / MANIFEST
    m.parent.mkdir(parents=True, exist_ok=True)
    m.write_text(json.dumps({"track": track, "plugin_version": version(), "files": dict(sorted(files.items()))},
                            indent=2) + "\n", "utf-8")
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="scaffold.py", description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["plan", "apply", "update", "status"])
    ap.add_argument("--track", choices=TRACKS)
    ap.add_argument("--root", default=".")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    rec = load(root).get("track")
    track = a.track or rec
    if track not in TRACKS:
        print("scaffold: give --track ts|go|rust|dotnet (none recorded in %s)" % MANIFEST, file=sys.stderr)
        return 2
    if rec and a.track and rec != a.track:
        print("scaffold: this root was scaffolded as %s, not %s" % (rec, a.track), file=sys.stderr)
        return 2
    rows = apply(root, track) if a.action in ("apply", "update") else plan(root, track)
    for r in rows:
        if r["state"] != "ok":
            print("%-6s %s" % (r["state"], r["path"]))
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    print("track %s: %s" % (track, ", ".join("%d %s" % (v, k) for k, v in sorted(counts.items()))))
    if a.action == "status" and counts.get("keep"):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
