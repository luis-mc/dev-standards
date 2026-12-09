#!/usr/bin/env python3
"""PostToolUse write-time test cost hook for Write, Edit and MultiEdit (DL498).

After the agent writes a test file, run test_cost_lint.py on that file only. When there are findings and
`test_cost.lint` in .delivery/config.json is warn or strict (default strict), the findings come back as
additional context, so the agent fixes them in the same turn. Silent when the file is clean, is not a test
file, the lint is off, there is no .delivery/ folder, or anything fails. No model call, standard library only.
Disable: CLAUDE_DELIVERY_HOOKS=off.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # importing the lint must not leave __pycache__ in the project

LINT_RELS = ("scripts/delivery/test_cost_lint.py", "templates/shared/scripts/delivery/test_cost_lint.py")


def find_lint(root: Path) -> Path | None:
    plugin = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)
    for p in (root / LINT_RELS[0], plugin / LINT_RELS[1]):
        if p.is_file():
            return p
    return None


def project_root(path: Path) -> Path | None:
    for d in [path.parent, *path.parent.parents]:
        if (d / ".delivery").is_dir():
            return d
    return None


def findings_for(file_path: str) -> list[str]:
    path = Path(file_path).resolve()
    root = project_root(path)
    if root is None or not path.is_file():
        return []
    lint = find_lint(root)
    if lint is None:
        return []
    spec = importlib.util.spec_from_file_location("test_cost_lint_hook", lint)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mod.main(["--root", str(root), "--file", str(path)])  # off prints nothing
    return [l for l in out.getvalue().splitlines() if l.strip() and not l.startswith("NOTE")]


def respond(data: dict) -> dict | None:
    if data.get("tool_name") not in ("Write", "Edit", "MultiEdit"):
        return None
    inp = data.get("tool_input") or {}
    file_path = inp.get("file_path")
    if not isinstance(file_path, str) or not file_path:
        return None
    found = findings_for(file_path)
    if not found:
        return None
    msg = ("Test cost lint found %d problem(s) in the file you just wrote. Fix them now, or add "
           "`test-cost: allow <reason>` on that line (a comment) when the cost is justified:\n%s"
           % (len(found), "\n".join(found)))
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": msg}}


def main() -> int:
    if os.environ.get("CLAUDE_DELIVERY_HOOKS", "").lower() == "off":
        return 0
    try:
        out = respond(json.loads(sys.stdin.read() or "{}"))
        if out:
            print(json.dumps(out))
    except Exception:  # noqa: BLE001 - a hook never blocks the edit
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
