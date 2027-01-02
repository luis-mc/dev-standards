#!/usr/bin/env python3
"""Offline check of the eval suite in evals/ (the `claude plugin eval` case format).

It calls no model. For every evals/<group>/<case>/case.yaml it checks:
  - the file parses and has schema_version "1.1", a unique name and a plugin that exists;
  - every grader is script-graded (regex, tool_used, tool_order, file_exists): no llm or baseline grader;
  - every regex compiles, the scaffold script exists and passes `bash -n`;
  - a tool_used grader for Skill names a skill that the plugin ships.
Then, for each case listed in evals/proof.json, it runs the fixture and the skill's own script and checks
that the listed regex graders match the script's real output. That proves a grader can pass.
It also fails when a workflow in .github/workflows/ runs `plugin eval`: evals are run by hand only.
Standard library only.

Usage: python tools/eval_check.py [REPO_ROOT]
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

GRADER_TYPES = {"regex", "tool_used", "tool_order", "file_exists"}
RUN_TIMEOUT = 120


def _scalar(text: str):
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        return [_scalar(p) for p in inner.split(",")] if inner else []
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "'\"":
        body = text[1:-1]
        return body.replace("''", "'") if text[0] == "'" else body.replace('\\"', '"').replace("\\\\", "\\")
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"-?\d+", text):
        return int(text)
    return text


def parse_yaml(text: str):
    """The small YAML subset the cases use: maps, lists, lists of maps, inline lists, quoted scalars."""
    lines = []
    for raw in text.splitlines():
        if raw.strip() and not raw.lstrip().startswith("#"):
            lines.append((len(raw) - len(raw.lstrip(" ")), raw.strip()))
    pos = 0

    def block(indent: int):
        nonlocal pos
        if lines[pos][1].startswith("- "):
            out = []
            while pos < len(lines) and lines[pos][0] == indent and lines[pos][1].startswith("- "):
                body = lines[pos][1][2:]
                lines[pos] = (indent + 2, body)  # the item's first key now sits at the item's key column
                out.append(block(indent + 2) if ":" in body and not body.startswith(("'", '"')) else _scalar(body))
            return out
        out = {}
        while pos < len(lines) and lines[pos][0] == indent and not lines[pos][1].startswith("- "):
            key, _, rest = lines[pos][1].partition(":")
            pos += 1
            if rest.strip():
                out[key.strip()] = _scalar(rest)
            elif pos < len(lines) and lines[pos][0] > indent:
                out[key.strip()] = block(lines[pos][0])
            elif pos < len(lines) and lines[pos][0] == indent and lines[pos][1].startswith("- "):
                out[key.strip()] = block(indent)
            else:
                out[key.strip()] = None
        return out

    if not lines:
        return {}
    value = block(lines[0][0])
    if pos != len(lines):
        raise ValueError("cannot parse line: %s" % lines[pos][1])
    return value


def find_cases(root: Path) -> list[Path]:
    return sorted((root / "evals").glob("*/*/case.yaml"))


def check_case(root: Path, path: Path, names: set[str]) -> tuple[dict | None, list[str]]:
    rel = path.relative_to(root).as_posix()
    try:
        case = parse_yaml(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, IndexError) as e:
        return None, ["%s: does not parse (%s)" % (rel, e)]
    out: list[str] = []
    if not isinstance(case, dict):
        return None, ["%s: not a mapping" % rel]
    if case.get("schema_version") != "1.1":
        out.append('%s: schema_version must be "1.1"' % rel)
    name = case.get("name")
    if not name:
        out.append("%s: no name" % rel)
    elif name in names:
        out.append("%s: duplicate name %s" % (rel, name))
    names.add(str(name))
    plugin = None
    for p in case.get("plugins") or []:
        plugin = (path.parent / p).resolve()
        if not (plugin / ".claude-plugin" / "plugin.json").is_file():
            out.append("%s: plugin %s has no .claude-plugin/plugin.json" % (rel, p))
            plugin = None
    if plugin is None and not any(rel in o for o in out):
        out.append("%s: names no plugin" % rel)
    execution = case.get("execution") or {}
    if not execution.get("prompt"):
        out.append("%s: no execution.prompt" % rel)
    script = (case.get("context") or {}).get("scaffold_script")
    if script:
        sp = path.parent / script
        if not sp.is_file():
            out.append("%s: scaffold script %s is missing" % (rel, script))
        else:
            r = subprocess.run(["bash", "-n", str(sp)], capture_output=True, text=True)
            if r.returncode != 0:
                out.append("%s: %s does not pass bash -n" % (rel, script))
    graders = case.get("graders") or []
    if not graders:
        out.append("%s: no graders" % rel)
    seen: set[str] = set()
    for g in graders:
        gname = str(g.get("name"))
        where = "%s grader %s" % (rel, gname)
        if gname in seen:
            out.append("%s: duplicate grader name" % where)
        seen.add(gname)
        if g.get("type") not in GRADER_TYPES:
            out.append("%s: type %r is not script-graded (allowed: %s)" % (where, g.get("type"), ", ".join(sorted(GRADER_TYPES))))
        if g.get("type") == "regex":
            try:
                re.compile(str(g.get("pattern", "")))
            except re.error as e:
                out.append("%s: bad regex (%s)" % (where, e))
            if not g.get("pattern"):
                out.append("%s: regex without pattern" % where)
        if g.get("type") == "tool_used":
            if not g.get("tool"):
                out.append("%s: tool_used without tool" % where)
            m = re.search(r"\(\?:\[\\w-\]\+:\)\?([\w-]+)", str(g.get("input_match", "")))
            if g.get("tool") == "Skill" and plugin is not None:
                if not m:
                    out.append("%s: Skill grader names no skill" % where)
                elif not (plugin / "skills" / m.group(1) / "SKILL.md").is_file():
                    out.append("%s: plugin ships no skill %s" % (where, m.group(1)))
    return case, out


def proof(root: Path, cases: dict[str, tuple[Path, dict]]) -> list[str]:
    spec_path = root / "evals" / "proof.json"
    if not spec_path.is_file():
        return ["evals/proof.json is missing"]
    spec = json.loads(spec_path.read_text(encoding="utf-8"))["cases"]
    out = []
    for name, entry in spec.items():
        if name not in cases:
            out.append("proof.json names unknown case %s" % name)
            continue
        path, case = cases[name]
        plugin = (path.parent / case["plugins"][0]).resolve()
        with tempfile.TemporaryDirectory() as tmp:
            script = case["context"]["scaffold_script"]
            env = dict(os.environ, GIT_AUTHOR_NAME="fx", GIT_AUTHOR_EMAIL="fx@example.invalid",
                       GIT_COMMITTER_NAME="fx", GIT_COMMITTER_EMAIL="fx@example.invalid")
            r = subprocess.run(["bash", str((path.parent / script).resolve())], cwd=tmp, env=env,
                               capture_output=True, text=True)
            if r.returncode != 0:
                out.append("%s: fixture failed (%s)" % (name, r.stderr.strip()[-120:]))
                continue
            argv = [sys.executable if a == "python3" else a.replace("{plugin}", plugin.as_posix()) for a in entry["run"]]
            try:
                r = subprocess.run(argv, cwd=tmp, env=dict(env, CLAUDE_PLUGIN_ROOT=str(plugin), PYTHONIOENCODING="utf-8"),
                                   capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   timeout=RUN_TIMEOUT)
            except subprocess.TimeoutExpired:
                out.append("%s: script timed out" % name)
                continue
        want = entry.get("exit", 0)
        if r.returncode != want:
            out.append("%s: script exit %d, proof.json expects %d" % (name, r.returncode, want))
        by_name = {g["name"]: g for g in case["graders"]}
        for gname in entry["graders"]:
            g = by_name.get(gname)
            if not g or g.get("type") != "regex":
                out.append("%s: proof grader %s is not a regex grader of the case" % (name, gname))
                continue
            found = re.search(g["pattern"], r.stdout) is not None
            if found == (g.get("match") == "not_contains"):
                out.append("%s: grader %s does not hold on the script output" % (name, gname))
    return out


def check_workflows(root: Path) -> list[str]:
    out = []
    for wf in sorted((root / ".github" / "workflows").glob("*.y*ml")):
        for n, line in enumerate(wf.read_text(encoding="utf-8").splitlines(), 1):
            if not line.lstrip().startswith("#") and re.search(r"plugin\s+eval", line):
                out.append("%s:%d: a workflow runs `plugin eval`; evals call a model and run by hand only" % (wf.name, n))
    return out


def check(root: Path) -> list[str]:
    problems: list[str] = []
    names: set[str] = set()
    cases: dict[str, tuple[Path, dict]] = {}
    paths = find_cases(root)
    if not paths:
        problems.append("no evals/*/*/case.yaml found")
    for path in paths:
        case, out = check_case(root, path, names)
        problems += out
        if case and not out:
            cases[str(case["name"])] = (path, case)
    problems += proof(root, cases)
    problems += check_workflows(root)
    return problems


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    root = Path(args[0]) if args else Path(__file__).resolve().parent.parent
    problems = check(root)
    for p in problems:
        print("FAIL " + p)
    print("eval check: %d case(s), %d problem(s)" % (len(find_cases(root)), len(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
