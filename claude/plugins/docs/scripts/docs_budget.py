"""docs_budget: context budget and owner approval checks for docs_check.py (DL624). Every finding is a warning by default.

  B1  CLAUDE.md or AGENTS.md has more lines than `context_budget.agent_file_lines`
  B2  a SKILL.md has more lines than `context_budget.skill_lines`
  B3  the skill descriptions of one plugin or project add up to more than `context_budget.skill_description_chars`
  B4  the text a session loads from CLAUDE.md, AGENTS.md and the files they import with `@path` is longer than
      `context_budget.injected_chars`
  A1  a change note with `change: major` has no owner approval record (`approved_by`, `approved_on`, `evidence`).
      A warning; `owner_approval: "error"` in docs/docs.json makes it an error.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import docs_lib as D

DEFAULT_BUDGET = {"agent_file_lines": 200, "skill_lines": 500, "skill_description_chars": 4000, "injected_chars": 24000}
SKIP = {".git", "node_modules", "_site", "__pycache__", ".venv", "worktrees", "work", "templates", "fixtures"}
IMPORT_RE = re.compile(r"(?:^|\s)@([\w./~-][\w./-]*)")
APPROVAL_KEYS = ("approved_by", "approved_on", "evidence")


def budget(cfg: dict) -> dict:
    b = dict(DEFAULT_BUDGET)
    user = cfg.get("context_budget")
    if isinstance(user, dict):
        b.update({k: v for k, v in user.items() if k in b and isinstance(v, int) and v > 0})
    return b


def _lines(text: str) -> int:
    return len(text.splitlines())


def skill_description(text: str) -> str:
    """The `description` of a SKILL.md front matter, with a folded or literal block joined."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return ""
    for i, raw in enumerate(lines[1:], 1):
        if raw.strip() == "---":
            break
        m = re.match(r"description:\s*(.*)$", raw)
        if m:
            v = m.group(1).strip()
            if v in (">", "|", ">-", "|-", ">+", "|+"):
                parts = []
                for nxt in lines[i + 1:]:
                    if nxt.strip() == "---" or (nxt.strip() and not nxt.startswith((" ", "\t"))):
                        break
                    parts.append(nxt.strip())
                return " ".join(p for p in parts if p)
            return v.strip("'\"")
    return ""


def find_skills(root: Path) -> list[Path]:
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in SKIP)
        if "SKILL.md" in fns:
            out.append(Path(dp) / "SKILL.md")
    return out


def _skills_home(root: Path, p: Path) -> str:
    """The folder that holds the `skills` folder: a plugin or a project. Its skills are listed together."""
    for parent in p.parents:
        if parent.name == "skills":
            return D.posix(parent.parent.relative_to(root)) or "."
    return D.posix(p.parent.relative_to(root))


def injected_files(root: Path) -> list[str]:
    """CLAUDE.md and AGENTS.md at the root and the files they import with `@path`, followed to depth 5."""
    seen: list[str] = []

    def visit(rel: str, depth: int):
        if rel in seen or depth > 5:
            return
        p = root / rel
        if not p.is_file():
            return
        seen.append(rel)
        for m in IMPORT_RE.finditer(D.read(p)):
            t = m.group(1).rstrip(".,;:")
            if t.startswith("~") or "/" not in t and "." not in t:
                continue
            nxt = os.path.normpath(os.path.join(os.path.dirname(rel), t)).replace("\\", "/")
            if not nxt.startswith(".."):
                visit(nxt, depth + 1)

    for start in ("CLAUDE.md", "AGENTS.md"):
        visit(start, 0)
    return seen


def check_context(root: Path, cfg: dict, mk) -> list:
    b = budget(cfg)
    out = []
    for name in ("CLAUDE.md", "AGENTS.md"):
        p = root / name
        if p.is_file():
            n = _lines(D.read(p))
            if n > b["agent_file_lines"]:
                out.append(mk("warning", "B1", name, f"{n} lines, over the budget of {b['agent_file_lines']} (context_budget.agent_file_lines): every session loads it. Move detail into docs/ and link it"))
    homes: dict[str, list[tuple[str, int]]] = {}
    for p in find_skills(root):
        rel = D.posix(p.relative_to(root))
        text = D.read(p)
        n = _lines(text)
        if n > b["skill_lines"]:
            out.append(mk("warning", "B2", rel, f"{n} lines, over the budget of {b['skill_lines']} (context_budget.skill_lines): move reference text to a file the skill links"))
        homes.setdefault(_skills_home(root, p), []).append((rel, len(skill_description(text))))
    for home, items in sorted(homes.items()):
        total = sum(c for _r, c in items)
        if total > b["skill_description_chars"]:
            out.append(mk("warning", "B3", home, f"{len(items)} skill description(s) add up to {total} characters, over the budget of {b['skill_description_chars']} (context_budget.skill_description_chars): every session lists them"))
    files = injected_files(root)
    total = sum(len(D.read(root / f)) for f in files)
    if total > b["injected_chars"]:
        out.append(mk("warning", "B4", files[0], f"{total} characters load into every session from {', '.join(files)}, over the budget of {b['injected_chars']} (context_budget.injected_chars)"))
    return out


# ----------------------------------------------------------- owner approval
def note_files(root: Path) -> list[Path]:
    found = []
    for pat_dir in (root / "docs/architecture/changes",):
        if pat_dir.is_dir():
            found += sorted(pat_dir.glob("*.md"))
    for d in sorted((root / "docs/features").glob("*/changes")) if (root / "docs/features").is_dir() else []:
        found += sorted(d.glob("*.md"))
    return [p for p in found if p.name != "README.md"]


def check_approval(root: Path, cfg: dict, mk) -> list:
    """A1: a major change note needs `approved_by`, `approved_on` (YYYY-MM-DD) and `evidence` (where the owner said yes)."""
    sev = "error" if str(cfg.get("owner_approval", "warn")).lower() == "error" else "warning"
    out = []
    for p in note_files(root):
        fm, _b, ok = D.parse_front_matter(D.read(p))
        if not ok or str(fm.get("change", "")).strip() != "major":
            continue
        rel = D.posix(p.relative_to(root))
        missing = [k for k in APPROVAL_KEYS if not str(fm.get(k) or "").strip()]
        date = str(fm.get("approved_on") or "").strip()
        if not missing and not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            missing = ["approved_on (YYYY-MM-DD)"]
        if missing:
            out.append(mk(sev, "A1", rel, f"major change with no owner approval record: add {', '.join(missing)} to the front matter (DOCSPEC R7.10)"))
    return out
