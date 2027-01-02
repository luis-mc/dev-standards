#!/usr/bin/env python3
"""Optional, opt-in installer for the scanners the audits can use (DL626).

    python3 audit_tools.py list
    python3 audit_tools.py install --tool NAME [--tool NAME] [--yes]
    python3 audit_tools.py pin --tool NAME --version X.Y.Z [--yes]

`list` shows each managed tool: pinned or not, installed or not, and where. It changes nothing.
`install` downloads a tool only when `rules/tool_pins.json` (or the project's `.audit/tool-pins.json`,
which wins) holds a version AND a sha256 for this platform. The download is checked against that
sha256 before anything is written; a mismatch writes nothing. The tool goes into one per-user folder
(`~/.luismc-audits/bin`, or $LUISMC_AUDIT_TOOLS) that the audit scripts already search. Nothing goes on
PATH and no project file changes. Without --yes it prints what it would do and downloads nothing.
`pin` downloads the release file of each platform for one version and writes its sha256 into
`.audit/tool-pins.json`, only with --yes. Read the hashes against the project's release page, then commit.

The network is used only by `install --yes` and `pin --yes`, for the URL in the pin file.
Python 3.11+, standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import re
import stat
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_common as ac  # noqa: E402

PINS_FILE = HERE.parent / "rules" / "tool_pins.json"
MAX_BYTES = 200 * 1024 * 1024


def this_platform(system=None, machine=None):
    s = (system or platform.system()).lower()
    m = (machine or platform.machine()).lower()
    osn = {"linux": "linux", "darwin": "darwin", "windows": "windows"}.get(s)
    arch = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}.get(m)
    return (osn, arch) if osn and arch else (None, None)


def load_pins(root=None):
    """Plugin pins, then the project's `.audit/tool-pins.json` on top (per tool)."""
    data = json.loads(PINS_FILE.read_text(encoding="utf-8"))
    tools = data["tools"]
    if root:
        extra, _ = ac.load_audit_file(Path(root) / ac.AUDIT_DIR / "tool-pins.json")
        for name, t in ((extra or {}).get("tools") or {}).items():
            if name in tools and isinstance(t, dict):
                # a project may pin a version and hashes, never change where a tool comes from
                tools[name] = {**tools[name], **{k: t[k] for k in ("version", "sha256") if k in t}}
    return tools


VERSION_RX = re.compile(r"\d+\.\d+\.\d+(?:[-.][0-9A-Za-z.]+)?")


def asset_url(tool, osn, arch, version=None):
    v = str(version or tool.get("version"))
    if not VERSION_RX.fullmatch(v):
        raise OSError(f"version {v[:20]!r} is not a release number")
    return tool["url"].format(version=v, os=tool["os"][osn], arch=tool["arch"][arch])


def pin_problem(tool, osn, arch):
    """Why this tool cannot be installed here, or None."""
    if not tool.get("version"):
        return "not pinned (no version)"
    if not VERSION_RX.fullmatch(str(tool["version"])):
        return "pinned version is not a release number"
    if not (tool.get("sha256") or {}).get(f"{osn}-{arch}"):
        return f"not pinned for {osn}-{arch} (no sha256)"
    return None


def fetch(url, opener=None):
    """Bytes of an https URL, at most MAX_BYTES. Raises OSError."""
    if not url.startswith("https://"):
        raise OSError("only https URLs are used")
    op = opener or urllib.request.urlopen
    with op(url, timeout=60) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise OSError("download is too large")
    return data


def extract(data, member, name, windows=False):
    """The tool's bytes out of a tar.gz or zip, or the file itself when `member` is empty."""
    if not member:
        return data
    want = member + (".exe" if windows else "")
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                if Path(n).name == want:
                    return z.read(n)
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:*") as t:
            for m in t.getmembers():
                if m.isfile() and Path(m.name).name == want:
                    f = t.extractfile(m)
                    return f.read() if f else b""
    raise OSError(f"{want} is not in the archive")


def install_one(name, tool, osn, arch, dest, *, yes, opener=None, say=print):
    """Returns (ok, message). Writes only when yes, and only after the sha256 matches."""
    why = pin_problem(tool, osn, arch)
    if why:
        return False, f"{name}: {why}. Run `audit_tools.py pin --tool {name} --version X.Y.Z --yes`, read the hashes, commit."
    url = asset_url(tool, osn, arch)
    if not yes:
        return True, f"{name} {tool['version']}: would download {url} and write {dest / (name + ('.exe' if osn == 'windows' else ''))}. Add --yes."
    try:
        data = fetch(url, opener)
    except OSError as e:
        return False, f"{name}: download failed ({str(e)[:80]}). Nothing written."
    got = hashlib.sha256(data).hexdigest()
    want = tool["sha256"][f"{osn}-{arch}"].lower()
    if got != want:
        return False, f"{name}: sha256 mismatch (pinned {want[:12]}..., got {got[:12]}...). Nothing written."
    try:
        blob = extract(data, tool.get("member", ""), name, osn == "windows")
    except (OSError, tarfile.TarError, zipfile.BadZipFile) as e:
        return False, f"{name}: {str(e)[:80]}. Nothing written."
    dest.mkdir(parents=True, exist_ok=True)
    target = dest / (name + (".exe" if osn == "windows" else ""))
    tmp = target.with_suffix(target.suffix + ".part")
    tmp.write_bytes(blob)
    tmp.chmod(tmp.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    os.replace(tmp, target)
    return True, f"{name} {tool['version']}: installed to {target}"


def cmd_list(root, env=None):
    osn, arch = this_platform()
    tools = load_pins(root)
    dest = ac.managed_tools_dir(env)
    print(f"managed tools folder: {dest} (platform {osn}-{arch})")
    for name in sorted(tools):
        found = ac.find_tool(name)
        why = pin_problem(tools[name], osn, arch) if osn else "unsupported platform"
        print(f"- {name}: {'installed at ' + found if found else 'not installed'}; {'can be installed' if not why else why}")
    return 0


def cmd_install(a, opener=None):
    osn, arch = this_platform()
    if not osn:
        print("unsupported platform", file=sys.stderr)
        return 2
    root = Path(a.root).resolve()
    tools = load_pins(root)
    names = a.tool or sorted(tools)
    bad = [n for n in names if n not in tools]
    if bad:
        print("unknown tool: " + ", ".join(bad), file=sys.stderr)
        return 2
    dest = ac.managed_tools_dir()
    rc = 0
    for n in names:
        ok, msg = install_one(n, tools[n], osn, arch, dest, yes=a.yes, opener=opener)
        print(msg)
        rc = rc or (0 if ok else 1)
    return rc


def cmd_pin(a, opener=None):
    if not a.tool or len(a.tool) != 1:
        print("pin needs exactly one --tool", file=sys.stderr)
        return 2
    name = a.tool[0]
    root = Path(a.root).resolve()
    tools = load_pins(root)
    if name not in tools:
        print("unknown tool: " + name, file=sys.stderr)
        return 2
    t = tools[name]
    hashes = {}
    for osn in t["os"]:
        for arch in t["arch"]:
            url = asset_url(t, osn, arch, a.version)
            if not a.yes:
                print(f"would download {url}")
                continue
            try:
                hashes[f"{osn}-{arch}"] = hashlib.sha256(fetch(url, opener)).hexdigest()
                print(f"{osn}-{arch}: {hashes[f'{osn}-{arch}']}")
            except OSError as e:
                print(f"{osn}-{arch}: skipped ({str(e)[:60]})")
    if not a.yes:
        print("dry run: nothing downloaded. Add --yes.")
        return 0
    if not hashes:
        print("no file could be downloaded, so nothing is pinned", file=sys.stderr)
        return 1
    data, prob = ac.load_audit_file(Path(root) / ac.AUDIT_DIR / "tool-pins.json")
    if prob:
        print(prob, file=sys.stderr)
        return 2
    data = data or {"schema": ac.SCHEMA, "tools": {}}
    data.setdefault("tools", {})[name] = {"version": a.version, "sha256": hashes}
    print("wrote", _write_pins(root, data))
    return 0


def _write_pins(root, data):
    p = Path(root) / ac.AUDIT_DIR / "tool-pins.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return p


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    p = argparse.ArgumentParser(description="Opt-in installer for audit scanners (pinned, checksummed)")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("list").add_argument("--root", default=".")
    for n in ("install", "pin"):
        s = sub.add_parser(n)
        s.add_argument("--root", default=".")
        s.add_argument("--tool", action="append")
        s.add_argument("--yes", action="store_true")
        if n == "pin":
            s.add_argument("--version", required=True)
    a = p.parse_args(argv or ["list"])
    if a.cmd == "install":
        return cmd_install(a)
    if a.cmd == "pin":
        return cmd_pin(a)
    return cmd_list(a.root)


if __name__ == "__main__":
    sys.exit(main())
