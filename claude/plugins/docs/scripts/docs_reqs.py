"""docs_reqs: find requirements in a spec by ID, and find which have a test that names them (DL624).

Shared by spec_get.py (print one requirement) and docs_check.py (Q1, a requirement with no test that names it).
Standard library only.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import docs_lib as D

ID = r"(?:R\d+\.\d+[a-z]?|DL-\d+[a-z]?)"
# A definition: a bold ID then a dash, as a bullet or a bare paragraph.
DEF_RE = re.compile(r"^(\s*)(?:[-*]\s+)?\*\*(" + ID + r")\*\*\s*[—–-]")
# A table row whose first cell is one ID (the delivery spec lists its rules so).
ROW_RE = re.compile(r"^\|\s*(DL-\d+[a-z]?)\s*\|")
HEAD_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
RETIRED_RE = re.compile(r"\bretired\b|\(removed\)", re.I)
TEST_SUFFIXES = (".py", ".ts", ".tsx", ".js", ".mjs", ".rs", ".sh", ".ps1")


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def definitions(text: str) -> list[dict]:
    """Every requirement definition: id, line (1-based), end line, retired flag, text lines. Code fences and proof tables are skipped."""
    lines = text.split("\n")
    out, fence, section = [], False, ""
    for i, raw in enumerate(lines):
        if raw.lstrip().startswith(("```", "~~~")):
            fence = not fence
            continue
        if fence:
            continue
        h = HEAD_RE.match(raw)
        if h:
            section = h.group(2)
            continue
        m = DEF_RE.match(raw)
        kind = "bold"
        if not m and not re.search(r"how it is proven", section, re.I):
            r = ROW_RE.match(raw)
            if r:
                m, kind = r, "row"
        if m:
            out.append({"id": m.group(2) if kind == "bold" else m.group(1), "start": i, "kind": kind,
                        "indent": _indent(raw) if kind == "bold" else 0, "retired": bool(RETIRED_RE.search(raw))})
    for n, d in enumerate(out):
        d["end"] = _block_end(lines, d, out[n + 1]["start"] if n + 1 < len(out) else len(lines))
        d["line"] = d["start"] + 1
        d["text"] = "\n".join(lines[d["start"]:d["end"]])
    return out


def _block_end(lines: list[str], d: dict, limit: int) -> int:
    if d["kind"] == "row":
        return d["start"] + 1
    end, fence, i = d["start"] + 1, False, d["start"] + 1
    while i < limit:
        raw = lines[i]
        if raw.lstrip().startswith(("```", "~~~")):
            fence = not fence
        if not fence and HEAD_RE.match(raw):
            break
        if raw.strip():
            gap = i > end
            if gap and not fence and _indent(raw) <= d["indent"] and not raw.lstrip().startswith(("|", "```", "~~~")):
                break
            end = i + 1
        i += 1
    return end


def sections_text(text: str, number: str) -> str | None:
    """The section whose heading starts with this number (`9`, `9.1`), up to the next heading of the same or a higher level."""
    lines = text.split("\n")
    fence, start, depth = False, None, 0
    for i, raw in enumerate(lines):
        if raw.lstrip().startswith(("```", "~~~")):
            fence = not fence
        if fence:
            continue
        h = HEAD_RE.match(raw)
        if not h:
            continue
        if start is None:
            if re.match(r"(?:\d+\.\s*)?" + re.escape(number) + r"\.?(\s|$)", h.group(2)) or re.match(re.escape(number) + r"[.\s]", h.group(2) + " "):
                start, depth = i, len(h.group(1))
        elif len(h.group(1)) <= depth:
            return "\n".join(lines[start:i]).rstrip()
    return "\n".join(lines[start:]).rstrip() if start is not None else None


# ------------------------------------------------------------ test naming
ANY_ID = re.compile(r"(?<![\w.])(" + ID + r")(?![\w]|\.\d)")


def ids_in(text: str) -> set[str]:
    """Every requirement ID written in a text. `R5.1` does not match inside `R5.10` or `R5.1.2`."""
    return set(ANY_ID.findall(text))


def _expand(cell: str) -> set[str]:
    """IDs named in a proof-table cell: `R5.1, R5.2`, `R8.1 to R8.7` (a range inside one section)."""
    ids = set(re.findall(r"\b" + ID + r"\b", cell))
    for m in re.finditer(r"\b(R\d+)\.(\d+)\s+(?:to|-|–)\s+(?:R\d+\.)?(\d+)\b", cell):
        a, b = int(m.group(2)), int(m.group(3))
        if a <= b <= a + 200:
            ids |= {f"{m.group(1)}.{n}" for n in range(a, b + 1)}
    return ids


def proof_rows(text: str) -> list[tuple[set[str], list[str]]]:
    """(IDs, test paths) for each row of a "How it is proven" table."""
    out = []
    for _lvl, title, sec in D.sections(text):
        if not re.search(r"how it is proven", title, re.I):
            continue
        for line in sec.split("\n"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 2:
                continue
            ids = _expand(cells[0])
            paths = [t.split("::")[0].split(" ")[0] for t in re.findall(r"`([^`]+)`", cells[1])]
            paths = [p for p in paths if "path/to" not in p and ("/" in p or "." in p)]
            if ids:
                out.append((ids, paths))
    return out


def repo_test_files(root: Path) -> list[str]:
    """Tracked (or, without git, found) files that look like tests."""
    r = D.git(root, "ls-files") if D.is_git(root) else None
    if r is not None and r.returncode == 0 and r.stdout.strip():
        names = r.stdout.split("\n")
    else:
        names = []
        for dp, dns, fns in os.walk(root):
            dns[:] = [d for d in dns if d not in (".git", "node_modules", "_site", "__pycache__")]
            names += [D.posix(Path(dp, f).relative_to(root)) for f in fns]
    return [n for n in names if n and n.endswith(TEST_SUFFIXES) and re.search(r"(^|/)(tests?|__tests__)/|(^|/)test_[^/]*$|\.test\.|_test\.|\.spec\.", n)]


class Coverage:
    """Which requirements of a doc have a test that names them. The texts of test files are read once."""

    def __init__(self, root: Path):
        self.root = root
        self._tests: list[str] | None = None
        self._ids: dict[str, set[str]] = {}

    def tests(self) -> list[str]:
        if self._tests is None:
            self._tests = repo_test_files(self.root)
        return self._tests

    def ids(self, rel: str) -> set[str]:
        if rel not in self._ids:
            p = self.root / rel
            try:
                self._ids[rel] = ids_in(D.read(p)) if p.is_file() else set()
            except OSError:
                self._ids[rel] = set()
        return self._ids[rel]

    def corpus(self, doc_text: str, fm: dict) -> list[str]:
        """Test files that count for a doc: those its proof table names (a folder means every test under it), and
        the test files under the doc's `code:` globs."""
        files: set[str] = set()
        for _ids, paths in proof_rows(doc_text):
            for p in paths:
                if (self.root / p).is_dir():
                    files |= {t for t in self.tests() if t.startswith(p.rstrip("/") + "/")}
                elif (self.root / p).is_file():
                    files.add(p)
        codes = fm.get("code") if isinstance(fm.get("code"), list) else []
        regs = [D.glob_to_regex(g) for g in codes if isinstance(g, str)]
        if regs:
            files |= {t for t in self.tests() if any(r.match(t) for r in regs)}
        return sorted(files)

    def unnamed(self, rel: str, text: str) -> list[dict]:
        """Definitions in this doc with no test that names them. A proof-table row that lists an existing test path
        for the ID counts as naming it."""
        defs = [d for d in definitions(text) if d["kind"] == "bold" and not d["retired"]]
        if not defs:
            return []
        fm, _body, _ok = D.parse_front_matter(text)
        rows = proof_rows(text)
        proven = set()
        for ids, paths in rows:
            if any((self.root / p).exists() for p in paths):
                proven |= ids
        files = self.corpus(text, fm)
        bad = []
        for d in defs:
            if d["id"] in proven:
                continue
            if any(d["id"] in self.ids(f) for f in files):
                continue
            bad.append(d)
        return bad
