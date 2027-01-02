#!/usr/bin/env python3
"""One doctor for the suite: run every installed plugin's doctor, one line each, and flag version drift.

    doctor.py [--root DIR] [--home DIR] [--json]

A plugin's doctor is a script in its `scripts/` folder named `doctor.py` or `*_doctor.py`. It is run as
`<script> --root <project>`. Exit 0 is ok, 2 is "not applicable here", anything else is FAIL. The first line of
its output is shown. A plugin with no doctor gets the line `no doctor`.

Drift (warnings, never a failure):
  - two installs of one plugin at different versions (for example project scope and user scope);
  - an install older than the marketplace checkout it came from;
  - the project stamp `.claude/plugin-versions.json` names another version than the installed one.

Exit 0 when no doctor failed, 1 otherwise. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def read_json(p: Path):
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return None


def installs(home: Path) -> dict[str, list[dict]]:
    d = read_json(home / "plugins/installed_plugins.json") or {}
    out: dict[str, list[dict]] = {}
    for key, ents in (d.get("plugins") or {}).items():
        if not isinstance(ents, list):
            continue
        name = key.split("@")[0]
        for e in ents:
            if isinstance(e, dict):
                out.setdefault(name, []).append({"key": key, "version": str(e.get("version", "?")),
                                                 "path": e.get("installPath"), "scope": e.get("scope", "?")})
    return out


def marketplace_versions(home: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    known = read_json(home / "plugins/known_marketplaces.json") or {}
    for e in known.values():
        loc = e.get("installLocation") if isinstance(e, dict) else None
        for f in sorted(Path(loc).glob("claude/plugins/*/.claude-plugin/plugin.json")) if loc else []:
            d = read_json(f) or {}
            if d.get("name") and d.get("version"):
                out[d["name"]] = str(d["version"])
    return out


def vkey(v: str):
    return tuple(int(x) if x.isdigit() else 0 for x in v.split("."))


def find_doctor(path: str | None) -> Path | None:
    if not path:
        return None
    sd = Path(path) / "scripts"
    for pat in ("doctor.py", "*_doctor.py"):
        for f in sorted(sd.glob(pat)):
            return f
    return None


def run_doctor(script: Path, root: Path) -> tuple[str, str]:
    args = [sys.executable, str(script)]
    if script.name == "delivery_doctor.py":
        args.append("self-check")
    args += ["--root", str(root)]
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=120, cwd=str(root))
    except (OSError, subprocess.TimeoutExpired) as e:
        return "FAIL", str(e)[:120]
    text = (r.stdout or r.stderr or "").strip().splitlines()
    first = next((ln for ln in text if ln.strip()), "")
    if r.returncode == 2:
        return "n/a", first or "not applicable here"
    if r.returncode == 0:
        return "ok", first
    fails = [ln for ln in text if "FAIL" in ln]
    return "FAIL", (fails[0] if fails else first)[:160]


def drift(inst: dict[str, list[dict]], market: dict[str, str], root: Path) -> list[str]:
    msgs = []
    stamp = (read_json(root / ".claude/plugin-versions.json") or {}).get("applied") or {}
    for name, ents in sorted(inst.items()):
        vers = sorted({e["version"] for e in ents}, key=vkey)
        if len(vers) > 1:
            msgs.append("%s installed at %s; update: claude plugin update %s" % (name, ", ".join(vers), ents[0]["key"]))
        top = vers[-1]
        if name in market and vkey(market[name]) > vkey(top):
            msgs.append("%s %s is behind the marketplace %s; update: claude plugin update %s" % (name, top, market[name], ents[0]["key"]))
        if name in stamp and stamp[name] != top:
            msgs.append("%s: project stamp says %s, installed %s; run /luismc-project-setup:start" % (name, stamp[name], top))
    return msgs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="doctor.py", description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--home")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    home = Path(a.home or os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    inst = installs(home)
    rows = []
    for name, ents in sorted(inst.items()):
        best = max(ents, key=lambda e: vkey(e["version"]))
        script = find_doctor(best["path"])
        if script is None:
            rows.append({"plugin": name, "version": best["version"], "status": "ok", "line": "no doctor"})
            continue
        st, line = run_doctor(script, root)
        rows.append({"plugin": name, "version": best["version"], "status": st, "line": line})
    warns = drift(inst, marketplace_versions(home), root)
    if a.json:
        print(json.dumps({"plugins": rows, "drift": warns}, indent=2))
    else:
        if not rows:
            print("no luismc plugin is installed (looked in %s)" % (home / "plugins/installed_plugins.json"))
        for r in rows:
            print("%-5s %s %s: %s" % (r["status"], r["plugin"], r["version"], r["line"]))
        for w in warns:
            print("DRIFT %s" % w)
    return 1 if any(r["status"] == "FAIL" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
