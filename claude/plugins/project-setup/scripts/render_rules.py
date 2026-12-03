#!/usr/bin/env python3
"""Write the claude-setup rule file with its placeholder filled in (DL438).

The template `assets/.claude/rules/agents-and-integration.md` holds `{{SUBAGENT_EFFORT}}`.
A model that copies the file by hand can leave the placeholder in the target. This script
fills it and refuses to write a file that still holds a `{{...}}` marker.

Usage:
    python3 render_rules.py --effort medium --out <target>/.claude/rules/agents-and-integration.md
    python3 render_rules.py --effort high --check <existing file>   # exit 1 when a marker is left

Exit codes: 0 done, 1 a marker is left, 2 bad arguments.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "skills/claude-setup/assets/.claude/rules/agents-and-integration.md"
EFFORTS = ("medium", "high")
MARKER = re.compile(r"\{\{[A-Z_]+\}\}")


def render(text: str, effort: str) -> str:
    if effort not in EFFORTS:
        raise ValueError("effort must be one of %s" % ", ".join(EFFORTS))
    out = text.replace("{{SUBAGENT_EFFORT}}", effort)
    left = MARKER.findall(out)
    if left:
        raise ValueError("placeholder left: %s" % ", ".join(sorted(set(left))))
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--effort", required=True)
    ap.add_argument("--out")
    ap.add_argument("--check")
    a = ap.parse_args(argv)
    if bool(a.out) == bool(a.check):
        print("give exactly one of --out or --check", file=sys.stderr)
        return 2
    try:
        if a.check:
            left = MARKER.findall(Path(a.check).read_text(encoding="utf-8"))
            if left:
                print("%s still holds %s" % (a.check, ", ".join(sorted(set(left)))), file=sys.stderr)
                return 1
            return 0
        text = render(TEMPLATE.read_text(encoding="utf-8"), a.effort)
    except ValueError as exc:
        print("render_rules: %s" % exc, file=sys.stderr)
        return 2 if "effort" in str(exc) else 1
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    print("wrote %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
