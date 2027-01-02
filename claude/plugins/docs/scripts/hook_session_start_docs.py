#!/usr/bin/env python3
"""SessionStart hook (D7): hand the agent the docs rule in a repository that opted in with
docs/docs.json. Prints hookSpecificOutput.additionalContext. Fails open."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

RULE = """luismc-docs (DOCSPEC): docs live in docs/ by reader question; start at docs/README.md.
- A behaviour change updates its feature spec in the same branch and adds a change note (docs_fold.py note). Never edit a version table. No doc needed: `Docs: none, <reason>` in the commit.
- UX rules live only in docs/design-system/; check every UI change against CORE-1 to CORE-7 (top of ux-rules.md).
- Agent briefs and reports go in docs/work/ on your branch only, never in a PR for the default branch.
- Never hand-edit generated files (docs/index.html, llms.txt, features/index.md, architecture/decisions.md, docs-map.json, reference/): run docs_index.py build.
- Before finishing run docs_check.py. Scripts: ${CLAUDE_PLUGIN_ROOT}/scripts/."""


SHORT = ("luismc-docs (DOCSPEC): start at docs/README.md. The docs rules are in AGENTS.md. "
         "Scripts: ${CLAUDE_PLUGIN_ROOT}/scripts/.")
UX = " UI change: check docs/design-system/ux-rules.md CORE-1 to CORE-7."
MARKERS = ("docs_check.py", "(DOCSPEC)")


def agents_has_docs_rules(root) -> bool:
    """DL619: True when the project's AGENTS.md or CLAUDE.md already holds the docs section (templates/AGENTS.md),
    so the session needs no second copy of it."""
    for name in ("AGENTS.md", "CLAUDE.md"):
        try:
            text = (Path(root) / name).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if all(m in text for m in MARKERS):
            return True
    return False


def rule_for(root) -> str:
    if not agents_has_docs_rules(root):
        return RULE
    return SHORT + (UX if (Path(root) / "docs" / "design-system").is_dir() else "")


def main() -> int:
    try:
        try:
            sys.stdin.read()
        except Exception:
            pass
        import docs_lib as D
        root = D.repo_root()
        if not D.has_config(root):
            return 0
        text = rule_for(root).replace("${CLAUDE_PLUGIN_ROOT}", str(Path(__file__).resolve().parent.parent))
        try:
            import design_system as DS
            line = DS.refresh_draft_gallery(root)
            if line:
                text += "\n\n" + line
        except Exception:
            pass
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
