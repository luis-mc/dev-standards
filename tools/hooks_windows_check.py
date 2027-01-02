#!/usr/bin/env python3
"""Hook check for Windows: run every hooks.json command through bash with a fixture event.

For each command in claude/plugins/*/hooks/hooks.json the tool:
  - runs it with `bash -c` (Git Bash on Windows) in an empty temp project, with
    CLAUDE_PLUGIN_ROOT set to the plugin and a fixture event for the hook's
    event name on standard input;
  - checks the exit code is 0 (an empty project has no opt-in, so no hook may
    block or fail there);
  - checks the output shape: standard output is empty or one JSON object, and
    standard error holds no Python traceback.
It calls no model and installs nothing. Standard library only.

Usage: python tools/hooks_windows_check.py [PLUGINS_DIR] [--bash PATH] [--timeout SECONDS]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_TIMEOUT = 120

TOOL_EVENTS = {
    "PreToolUse": {"tool_name": "Bash", "tool_input": {"command": "echo fixture"}},
    "PostToolUse": {"tool_name": "Bash", "tool_input": {"command": "echo fixture"},
                    "tool_response": {"stdout": "fixture", "stderr": "", "interrupted": False}},
    "PostToolUseFailure": {"tool_name": "Bash", "tool_input": {"command": "false"},
                           "error": "fixture failure"},
    "UserPromptSubmit": {"prompt": "fixture prompt"},
    "Stop": {"stop_hook_active": False},
    "SessionStart": {"source": "startup"},
}


def fixture_event(event: str, cwd: str) -> dict:
    base = {"session_id": "fixture-session", "transcript_path": os.path.join(cwd, "transcript.jsonl"),
            "cwd": cwd, "hook_event_name": event}
    base.update(TOOL_EVENTS.get(event, {}))
    return base


def commands(plugin: Path) -> list[tuple[str, str]]:
    """(event name, command) for every command in the plugin's hooks.json."""
    path = plugin / "hooks" / "hooks.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    out: list[tuple[str, str]] = []
    for event, groups in (data.get("hooks") or {}).items():
        for group in groups:
            for hook in group.get("hooks", []):
                cmd = hook.get("command")
                if isinstance(cmd, str) and hook.get("type", "command") == "command":
                    out.append((event, cmd))
    return out


def find_bash(explicit: str | None) -> str | None:
    if explicit:
        return explicit
    if os.name == "nt":
        for cand in (r"C:\Program Files\Git\bin\bash.exe", r"C:\Program Files (x86)\Git\bin\bash.exe"):
            if os.path.isfile(cand):
                return cand
    return shutil.which("bash")


def check_output(stdout: str, stderr: str) -> list[str]:
    """Output shape: stdout empty or one JSON object; no traceback on stderr."""
    problems = []
    text = stdout.strip()
    if text:
        try:
            value = json.loads(text)
        except ValueError:
            problems.append("stdout is not JSON: %r" % text[:120])
        else:
            if not isinstance(value, dict):
                problems.append("stdout JSON is not an object")
    if "Traceback (most recent call last)" in stderr:
        problems.append("traceback on stderr: %s" % (stderr.strip().splitlines() or [""])[-1][:160])
    return problems


def run_one(bash: str, plugin: Path, event: str, cmd: str, timeout: int) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, CLAUDE_PLUGIN_ROOT=str(plugin.resolve()), CLAUDE_PROJECT_DIR=tmp)
        if os.name == "nt":
            env["PYTHONIOENCODING"] = "cp1252"  # what a piped stdout uses on Windows
        event_json = json.dumps(fixture_event(event, tmp))
        try:
            p = subprocess.run([bash, "-c", cmd], input=event_json, cwd=tmp, env=env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return ["timed out after %d s" % timeout]
        except OSError as e:
            return ["could not start bash (%s)" % e]
    problems = []
    if p.returncode != 0:
        tail = (p.stderr.strip().splitlines() or ["no output"])[-1][:160]
        problems.append("exit %d (%s)" % (p.returncode, tail))
    return problems + check_output(p.stdout, p.stderr)


def check(plugins_dir: Path, bash: str, timeout: int = DEFAULT_TIMEOUT) -> dict[str, list[str]]:
    """Map '<plugin> <event> <script>' to its problems. Empty list means pass."""
    result: dict[str, list[str]] = {}
    for plugin in sorted(p for p in plugins_dir.iterdir() if p.is_dir()):
        try:
            cmds = commands(plugin)
        except (OSError, ValueError) as e:
            result["%s hooks.json" % plugin.name] = ["unreadable (%s)" % e]
            continue
        for event, cmd in cmds:
            script = cmd.split("/scripts/")[-1].split('"')[0].split(" ")[0] if "/scripts/" in cmd else cmd[:40]
            result["%s %s %s" % (plugin.name, event, script)] = run_one(bash, plugin, event, cmd, timeout)
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plugins_dir", nargs="?", default="claude/plugins")
    ap.add_argument("--bash", help="path of bash (default: Git Bash on Windows, else bash on PATH)")
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT)
    args = ap.parse_args(argv)
    bash = find_bash(args.bash)
    if not bash:
        print("FAIL: no bash found", file=sys.stderr)
        return 1
    result = check(Path(args.plugins_dir), bash, args.timeout)
    bad = 0
    for name, problems in result.items():
        print("%s %s" % ("FAIL" if problems else "ok  ", name))
        for pr in problems:
            print("       " + pr)
        bad += bool(problems)
    print("%d hook command(s), %d failed" % (len(result), bad))
    return 1 if bad or not result else 0


if __name__ == "__main__":
    sys.exit(main())
