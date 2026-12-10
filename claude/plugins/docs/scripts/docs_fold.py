#!/usr/bin/env python3
"""docs_fold: change notes and the release fold (D5, DOCSPEC section 7).

A branch never edits a binding doc's version or version table. It adds a one-line change
note; the release fold writes ONE version row per doc per release.

  docs_fold.py note --doc features/import --task IW21 --change minor --text "Step 3 shows ..." [--section 3] [--breaking]
  docs_fold.py pending                    list notes waiting to be folded (exit 1 if any)
  docs_fold.py fold --release RELEASE-131 [--date YYYY-MM-DD] [--dry-run] [--all]

Where notes live:
  features:  docs/features/<feature>/changes/<task>.md
  others:    docs/<area>/changes/<doc>/<task>.md   (for docs/<area>/<doc>.md)

Release scope (DS274): fold takes the notes whose task belongs to the named release in the project record
(docs/project/registry.json: the task has `release` N or rides a task that has it). A note whose task the record
does not know, or no readable record, is folded as before. --all folds every note.

Version rule: per release the highest note wins. major when a note is breaking (or says
change: major), minor when a note adds or changes behaviour, patch for wording and fixes to
the doc only. The fold writes version and date into the front matter and one row at the top
of the doc's `## Versions` table, newest first, then deletes the folded notes.
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs_lib as D  # noqa: E402

RANK = {"patch": 0, "minor": 1, "major": 2}
HEADER = "| Version | Date | Release | What changed | Tasks |"
SEP = "|---|---|---|---|---|"


def doc_for_notes_dir(rel_dir: str) -> str | None:
    """docs/features/x/changes -> docs/features/x/spec.md; docs/a/changes/d -> docs/a/d.md"""
    parts = rel_dir.split("/")
    if parts[:2] == ["docs", "features"] and len(parts) == 4 and parts[3] == "changes":
        return f"docs/features/{parts[2]}/spec.md"
    if len(parts) == 4 and parts[0] == "docs" and parts[2] == "changes":
        return f"docs/{parts[1]}/{parts[3]}.md"
    return None


def notes_dir_for_doc(doc_arg: str) -> tuple[str, str]:
    """('docs/..../changes', doc path) from `features/x` or `architecture/security`."""
    a = doc_arg.strip().strip("/")
    a = re.sub(r"^docs/", "", a)
    a = re.sub(r"\.md$", "", a)
    parts = a.split("/")
    if parts[0] == "features" and len(parts) == 2:
        return f"docs/features/{parts[1]}/changes", f"docs/features/{parts[1]}/spec.md"
    if parts[0] == "features" and len(parts) == 3 and parts[2] == "spec":
        return f"docs/features/{parts[1]}/changes", f"docs/features/{parts[1]}/spec.md"
    if len(parts) == 2:
        return f"docs/{parts[0]}/changes/{parts[1]}", f"docs/{parts[0]}/{parts[1]}.md"
    raise SystemExit(f"cannot place a change note for {doc_arg!r}: use features/<feature> or <area>/<doc>")


def find_notes(root: Path) -> dict[str, list[Path]]:
    """doc path -> note files (sorted)."""
    out: dict[str, list[Path]] = {}
    docs = root / "docs"
    if not docs.is_dir():
        return out
    for d, dirs, files in os.walk(docs):
        dirs[:] = [x for x in dirs if x not in D.SKIP_DIRS and x != "work"]
        rd = D.posix(Path(d).relative_to(root))
        if os.path.basename(rd) == "changes":
            owner_doc = doc_for_notes_dir(rd)
            if owner_doc:
                notes = sorted(Path(d) / f for f in files if f.endswith(".md") and f.lower() != "readme.md")
                if notes:
                    out.setdefault(owner_doc, []).extend(notes)
        else:
            # docs/<area>/changes/<doc>/
            parent = os.path.basename(os.path.dirname(rd))
            if parent == "changes":
                owner_doc = doc_for_notes_dir(rd)
                if owner_doc:
                    notes = sorted(Path(d) / f for f in files if f.endswith(".md") and f.lower() != "readme.md")
                    if notes:
                        out.setdefault(owner_doc, []).extend(notes)
    return out


def read_note(p: Path) -> dict:
    fm, body, ok = D.parse_front_matter(D.read(p))
    kind = str(fm.get("change", "patch")).strip().lower()
    if kind not in RANK:
        kind = "patch"
    breaking = fm.get("breaking") is True or str(fm.get("breaking", "")).lower() == "true"
    if breaking:
        kind = "major"
    text = " ".join(x.strip() for x in body.strip().split("\n") if x.strip())
    sec = str(fm.get("section", "")).strip()
    if sec and f"section {sec}" not in text.lower() and f"sections {sec}" not in text.lower():
        text = f"{text} (section {sec})" if text else f"section {sec}"
    return {"kind": kind, "text": text, "task": str(fm.get("task") or p.stem), "file": p, "ok": ok}


def bump(version: str, kind: str) -> str:
    m = re.match(r"^(\d+)\.(\d+)\.(\d+)$", str(version or "").strip())
    a, b, c = (int(x) for x in m.groups()) if m else (0, 0, 0)
    if kind == "major":
        return f"{a + 1}.0.0"
    if kind == "minor":
        return f"{a}.{b + 1}.0"
    return f"{a}.{b}.{c + 1}"


def add_row(text: str, row: str) -> str:
    """Insert `row` as the first body row of the Versions table, creating the section."""
    lines = text.rstrip("\n").split("\n")
    idx = next((i for i, l in enumerate(lines) if re.match(r"^##\s+Versions\s*$", l)), None)
    if idx is None:
        return "\n".join(lines + ["", "## Versions", "", "Written by the release fold. Do not edit by hand.", "", HEADER, SEP, row]) + "\n"
    # find the table separator after the heading
    for j in range(idx + 1, len(lines)):
        if re.match(r"^\|?\s*:?-{2,}", lines[j]):
            lines.insert(j + 1, row)
            return "\n".join(lines) + "\n"
        if lines[j].startswith("## "):
            break
    insert_at = idx + 1
    lines[insert_at:insert_at] = ["", "Written by the release fold. Do not edit by hand.", "", HEADER, SEP, row]
    return "\n".join(lines) + "\n"


VLINE = re.compile(r"^\*\*Version:\*\*[ \t]*(\d+\.\d+\.\d+)[ \t]*$", re.M)
HIST = re.compile(r"^##\s+(Versions|Change log|Changelog)\s*$", re.I)


def body_version_line(text: str):
    """The `**Version:** X.Y.Z` match in the doc body (outside front matter), or None."""
    _fm, body, _ok = D.parse_front_matter(text)
    return VLINE.search(body)


def add_row_if_table(text: str, row: str) -> str:
    """Insert `row` under an existing history table. Without one, change nothing."""
    lines = text.rstrip("\n").split("\n")
    idx = next((i for i, l in enumerate(lines) if HIST.match(l)), None)
    if idx is None:
        return text
    for j in range(idx + 1, len(lines)):
        if re.match(r"^\|?\s*:?-{2,}", lines[j]):
            lines.insert(j + 1, row)
            return "\n".join(lines) + "\n"
        if lines[j].startswith("## "):
            break
    return text


KEEP_ROWS = 20  # D360, DOCSPEC R7.7: a change log or Versions table keeps its newest 20 rows
LINK_LINE_RE = re.compile(r"^Older (?:rows|entries) are in \[[^\]]+\]\([^)]+\)\.\s*$")
ENTRY_RE = re.compile(r"^\*\*\d+\.\d+\.\d+\b")


def history_rel(doc_rel: str) -> str:
    """The history file beside a doc: history.md in a feature folder, else <name>.history.md."""
    parts = doc_rel.split("/")
    if parts[:2] == ["docs", "features"] and len(parts) == 4 and parts[3] == "spec.md":
        return "/".join(parts[:3] + ["history.md"])
    return doc_rel[:-3] + ".history.md" if doc_rel.endswith(".md") else doc_rel + ".history.md"


def link_line(kind: str, doc_rel: str) -> str:
    name = history_rel(doc_rel).rsplit("/", 1)[-1]
    return "Older %s are in [%s](%s)." % (kind, name, name)


def _history_head(doc_rel: str, what: str) -> list[str]:
    name = doc_rel.rsplit("/", 1)[-1]
    title = "/".join(doc_rel.split("/")[-2:]) if name == "spec.md" else name
    return ["# History of %s" % title, "",
            "The oldest %s of [%s](%s), newest first. The release fold moves them here when the doc holds more "
            "than %d (DOCSPEC R7.7). Do not edit by hand." % (what, name, name, KEEP_ROWS), ""]


def trim_table(text: str, doc_rel: str, old_history: str | None) -> tuple[str, str | None]:
    """Keep the newest KEEP_ROWS rows of the Versions (or Change log) table; move the rest to the history file.
    Returns (new doc text, new history text or None when nothing moves)."""
    lines = text.rstrip("\n").split("\n")
    idx = next((i for i, l in enumerate(lines) if HIST.match(l)), None)
    if idx is None:
        return text, None
    sep = None
    for j in range(idx + 1, len(lines)):
        if lines[j].startswith("## "):
            break
        if re.match(r"^\|?\s*:?-{2,}", lines[j]) and j > 0 and lines[j - 1].lstrip().startswith("|"):
            sep = j
            break
    if sep is None:
        return text, None
    end = sep + 1
    while end < len(lines) and lines[end].lstrip().startswith("|"):
        end += 1
    rows = lines[sep + 1:end]
    if len(rows) <= KEEP_ROWS:
        return text, None
    moved = rows[KEEP_ROWS:]
    after = lines[end:]
    k = 0
    while k < len(after) and not after[k].strip():
        k += 1
    if k < len(after) and LINK_LINE_RE.match(after[k]):
        after = after[k + 1:]
    new = lines[:sep + 1] + rows[:KEEP_ROWS] + ["", link_line("rows", doc_rel)] + (after if after and not after[0].strip() else [""] + after if after else [])
    header = [lines[sep - 1], lines[sep]]
    if old_history:
        h = old_history.rstrip("\n").split("\n")
        at = next((i + 1 for i, l in enumerate(h) if re.match(r"^\|?\s*:?-{2,}", l) and i > 0 and h[i - 1].lstrip().startswith("|")), None)
        if at is None:
            h += [""] + header + moved
        else:
            h[at:at] = moved
    else:
        h = _history_head(doc_rel, "rows of the Versions table") + header + moved
    return "\n".join(new).rstrip("\n") + "\n", "\n".join(h) + "\n"


def trim_entries(lines: list[str], rng: tuple[int, int], doc_rel: str, old_history: str | None) -> tuple[list[str], str | None]:
    """Keep the newest KEEP_ROWS entries (`**X.Y.Z ...` blocks) of a shipped spec's change log. The older entries,
    with any text below them in the section, move to the history file unchanged. `rng` is changelog_range()."""
    start, stop = rng[0], rng[1]  # the section body is lines[start:stop]
    body = lines[start:stop]
    tail = len(body)
    while tail > 0 and (not body[tail - 1].strip() or body[tail - 1].strip() == "---" or LINK_LINE_RE.match(body[tail - 1])):
        tail -= 1
    starts = [i for i in range(tail) if ENTRY_RE.match(body[i])]
    if len(starts) <= KEEP_ROWS:
        return lines, None
    cut = starts[KEEP_ROWS]
    moved = body[cut:tail]
    keep = body[:cut]
    while keep and not keep[-1].strip():
        keep.pop()
    rest = [l for l in body[tail:] if not LINK_LINE_RE.match(l)]
    while rest and not rest[0].strip():
        rest.pop(0)
    new_body = keep + ["", link_line("entries", doc_rel), ""] + rest
    if rest and rest[-1].strip():
        new_body.append("")
    if old_history:
        h = old_history.rstrip("\n").split("\n")
        at = next((i for i, l in enumerate(h) if ENTRY_RE.match(l)), None)
        if at is None:
            h += [""] + moved
        else:
            h[at:at] = moved + [""]
    else:
        h = _history_head(doc_rel, "change-log entries") + moved
    return lines[:start] + new_body + lines[stop:], "\n".join(h) + "\n"


def _read_or_none(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return None


def release_number(release: str):
    m = re.search(r"(\d+)\s*$", str(release or ""))
    return int(m.group(1)) if m else None


def notes_for_release(root: Path, release: str, found: dict[str, list[Path]]) -> dict[str, list[Path]]:
    """DS274: keep a note unless the record puts its task in another release."""
    want = release_number(release)
    known = D.task_releases(root)
    if want is None or not known:
        return found
    out: dict[str, list[Path]] = {}
    for doc, files in found.items():
        keep = [p for p in files if known.get(read_note(p)["task"], want) == want]
        if keep:
            out[doc] = keep
    return out


def plan_fold(root: Path, release: str, date: str, all_notes: bool = False) -> list[dict]:
    plan = []
    found = find_notes(root)
    if not all_notes:
        found = notes_for_release(root, release, found)
    for doc, files in sorted(found.items()):
        f = root / doc
        if not f.is_file():
            plan.append({"doc": doc, "error": "note(s) name a doc that does not exist", "files": files})
            continue
        notes = [read_note(p) for p in files]
        kind = max((n["kind"] for n in notes), key=lambda k: RANK[k])
        fm, _b, _ok = D.parse_front_matter(D.read(f))
        text = D.read(f)
        vm = body_version_line(text)
        if vm and fm.get("version"):
            plan.append({"doc": doc, "error": "has both a `version:` front matter key and a `**Version:**` line; keep one", "files": files})
            continue
        old = vm.group(1) if vm else str(fm.get("version") or "0.0.0")
        new = bump(old, kind)
        what = "<br>".join(n["text"].replace("|", "\\|") for n in notes if n["text"])
        tasks = ", ".join(sorted({n["task"] for n in notes}))
        plan.append({"doc": doc, "kind": kind, "old": old, "new": new, "inline": bool(vm), "row": f"| {new} | {date} | {release} | {what} | {tasks} |", "files": files})
    return plan


def fold(root: Path, release: str, date: str, dry: bool, all_notes: bool = False) -> list[dict]:
    plan = plan_fold(root, release, date, all_notes)
    if dry:
        return plan
    for p in plan:
        if "error" in p:
            continue
        f = root / p["doc"]
        text = D.read(f)
        if p.get("inline"):
            fm, body, ok = D.parse_front_matter(text)
            head = text[: len(text) - len(body)] if ok else ""
            body = VLINE.sub(f"**Version:** {p['new']}", body, count=1)
            text = add_row_if_table(head + body, p["row"])
        else:
            text = D.set_front_matter(text, {"version": p["new"]})
            text = add_row(text, p["row"])
        hist = root / history_rel(p["doc"])
        text, htext = trim_table(text, p["doc"], _read_or_none(hist))
        f.write_text(text, encoding="utf-8")
        if htext is not None:
            hist.write_text(htext, encoding="utf-8")
            p["history"] = history_rel(p["doc"])
        for n in p["files"]:
            rel = D.posix(n.relative_to(root))
            if D.is_git(root) and D.tracked(root, rel):
                if D.git(root, "rm", "-q", "-f", "--", rel).returncode == 0:
                    continue
            n.unlink()
        # drop emptied changes folders
        for n in p["files"]:
            try:
                n.parent.rmdir()
            except OSError:
                pass
    return plan


# --------------------------------------------------------------------------
# Shipped specs and plugins (D357): the commands change_notes.py had
# --------------------------------------------------------------------------
# A shipped spec note or plugin note is one file in the notes folder of the settings file
# (this repository: tools/change-notes.json -> docs/architecture/changes/). Without --config the
# settings come from scripts/delivery/gate.json. change_notes.py calls these commands.

CHANGE_NOTES_API = 1  # change_notes.py delegates only to a docs_fold.py that carries this marker
GATE_JSON_PATH = "scripts/delivery/gate.json"
GATE_SCHEMA = 1
NOTES_DIR = "docs/specs/changes"
KINDS = ("patch", "minor", "major")
PLUGIN_VERSION_RE = re.compile(r'^(\s*"version"\s*:\s*")(\d+)\.(\d+)\.(\d+)(".*)$')
VERSION_RE = re.compile(r"^(\*\*Version:\*\*\s*)(\d+)\.(\d+)\.(\d+)(.*)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
KNOWN_LISTS = ("scripts/design/*.known.json",)
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


class NoteError(Exception):
    """A usage or configuration problem: exit 2."""

    def __init__(self, message: str, code: int = 2):
        super().__init__(message)
        self.code = code


def _run_git(args: list[str], cwd=None, check: bool = True) -> subprocess.CompletedProcess:
    try:
        proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, check=False)
    except FileNotFoundError:
        raise NoteError("git is not installed or not on PATH") from None
    out = proc.stdout.decode("utf-8", "replace")
    err = proc.stderr.decode("utf-8", "replace")
    if check and proc.returncode != 0:
        raise NoteError("git %s failed: %s" % (" ".join(args[:3]), (err or out).strip()))
    return subprocess.CompletedProcess(proc.args, proc.returncode, out, err)


def _git(args: list[str], cwd=None, **kw) -> str:
    return _run_git(args, cwd=cwd, **kw).stdout.strip()


def _rev(ref: str, cwd=None) -> str | None:
    p = _run_git(["rev-parse", "--verify", "--quiet", ref + "^{commit}"], cwd=cwd, check=False)
    return p.stdout.strip() or None if p.returncode == 0 else None


def _current_branch(cwd=None) -> str:
    return _git(["symbolic-ref", "--quiet", "--short", "HEAD"], cwd=cwd, check=False)


def _changed_files(base: str, cwd: Path) -> list[str]:
    out = _run_git(["diff", "--name-only", "--no-renames", "-z", base, "HEAD"], cwd=cwd).stdout
    return sorted(f for f in out.split("\0") if f)


def _git_root(args) -> Path:
    if getattr(args, "root", None):
        return Path(args.root).resolve()
    p = _run_git(["rev-parse", "--show-toplevel"], check=False)
    if p.returncode != 0:
        raise NoteError("not inside a git repository")
    return Path(p.stdout.strip())


def _read_json(path: Path) -> object:
    import json
    return json.loads(path.read_text(encoding="utf-8"))


def _str_list(cfg: dict, key: str, where: str) -> list[str]:
    value = cfg.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise NoteError("%s: '%s' must be a list of strings" % (where, key))
    return value


def _load_gate(root: Path) -> dict:
    """The change-notes keys of scripts/delivery/gate.json. The delivery gate checks the other keys."""
    path = root / GATE_JSON_PATH
    if not path.is_file():
        raise NoteError("%s not found" % GATE_JSON_PATH)
    try:
        cfg = _read_json(path)
    except (OSError, ValueError) as exc:
        raise NoteError("%s is not valid JSON: %s" % (GATE_JSON_PATH, exc)) from None
    where = GATE_JSON_PATH
    if not isinstance(cfg, dict) or cfg.get("schema") != GATE_SCHEMA:
        raise NoteError("%s: expected an object with \"schema\": %d" % (where, GATE_SCHEMA))
    cfg.setdefault("default_branch", "main")
    if not isinstance(cfg["default_branch"], str) or not cfg["default_branch"]:
        raise NoteError("%s: 'default_branch' must be a non-empty string" % where)
    cfg.setdefault("specs", ["docs/specs/*.md"])
    cfg.setdefault("release_branches", ["*-integration", "release/*"])
    for key in ("specs", "release_branches"):
        cfg[key] = _str_list(cfg, key, where)
    cfg.setdefault("changelog_heading", "What changed")
    if not isinstance(cfg["changelog_heading"], str) or not cfg["changelog_heading"].strip():
        raise NoteError("%s: 'changelog_heading' must be a non-empty string" % where)
    return cfg


def glob_to_re(pattern: str) -> re.Pattern:
    """A path glob: * and ? stay inside one directory, ** crosses them."""
    out, i = [], 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
            continue
        if c == "*":
            out.append(".*" if pattern.startswith("**", i) else "[^/]*")
            i += 2 if pattern.startswith("**", i) else 1
            continue
        out.append("[^/]" if c == "?" else re.escape(c))
        i += 1
    return re.compile("^" + "".join(out) + "$")


def notes_config(root: Path, config: str | None) -> dict:
    """gate.json (default), or the small JSON file --config names. Fills defaults."""
    if config:
        path = root / config
        if not path.is_file():
            raise NoteError("%s not found" % config)
        try:
            cfg = _read_json(path)
        except (OSError, ValueError) as exc:
            raise NoteError("%s is not valid JSON: %s" % (config, exc)) from None
        if not isinstance(cfg, dict):
            raise NoteError("%s: expected a JSON object" % config)
        where = config
        cfg.setdefault("default_branch", "main")
        if not isinstance(cfg["default_branch"], str) or not cfg["default_branch"]:
            raise NoteError("%s: 'default_branch' must be a non-empty string" % where)
        cfg.setdefault("specs", ["docs/specs/*.md"])
        cfg.setdefault("release_branches", ["*-integration", "release/*"])
        cfg.setdefault("changelog_heading", "What changed")
        if not isinstance(cfg["changelog_heading"], str) or not cfg["changelog_heading"].strip():
            raise NoteError("%s: 'changelog_heading' must be a non-empty string" % where)
        for key in ("specs", "release_branches"):
            cfg[key] = _str_list(cfg, key, where)
    else:
        cfg = _load_gate(root)
        where = GATE_JSON_PATH
    cfg["plugins"] = _str_list(cfg, "plugins", where)
    cfg.setdefault("known_lists", list(KNOWN_LISTS))
    cfg["known_lists"] = _str_list(cfg, "known_lists", where)
    notes_dir = cfg.setdefault("notes_dir", NOTES_DIR)
    if not isinstance(notes_dir, str) or not notes_dir.strip("/") or notes_dir.startswith("/") or ".." in notes_dir.split("/"):
        raise NoteError("%s: 'notes_dir' must be a relative folder inside the repository" % where)
    cfg["notes_dir"] = D.posix(notes_dir).strip("/")
    heads = cfg.setdefault("changelog_headings", {})
    if not isinstance(heads, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in heads.items()):
        raise NoteError("%s: 'changelog_headings' must be an object of spec path to heading" % where)
    cfg["changelog_headings"] = {D.posix(k): v for k, v in heads.items()}
    return cfg


def heading_for(cfg: dict, spec: str) -> str:
    """The change-log heading of one spec ('' when it has none)."""
    return cfg["changelog_headings"].get(spec, cfg["changelog_heading"])


def is_plugin(path: str, cfg: dict) -> bool:
    return any(glob_to_re(g).match(path) for g in cfg["plugins"])


def is_spec(path: str, cfg: dict) -> bool:
    if path.startswith(cfg["notes_dir"] + "/"):
        return False
    return any(glob_to_re(g).match(path) for g in cfg["specs"])


def is_known_list(path: str, cfg: dict) -> bool:
    return any(glob_to_re(g).match(path) for g in cfg["known_lists"])


def known_weights(text: str | None) -> dict[str, int] | None:
    """entry (JSON without its count) -> count, for the text of a known list; None when it cannot be read."""
    if text is None:
        return {}
    try:
        data = json.loads(text)
        entries = data["entries"]
        weights: dict[str, int] = {}
        for e in entries:
            count = e.get("count", 1)
            key = json.dumps({k: v for k, v in e.items() if k != "count"}, sort_keys=True, ensure_ascii=False)
            weights[key] = weights.get(key, 0) + (count if isinstance(count, (int, float)) and not isinstance(count, bool) else 1)
        return weights
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def known_list_offences(root: Path, base: str, path: str, new: str = "HEAD") -> list[str]:
    """Entries a branch adds to, or counts it raises in, a known list that exists at the base (it only shrinks)."""
    old_lines = show(root, base, path)
    if old_lines is None:  # new at the base: the install change
        return []
    if new:
        new_lines = show(root, new, path)
    else:
        p = _run_git(["show", ":" + path], cwd=root, check=False)
        new_lines = p.stdout.splitlines() if p.returncode == 0 else None
    if new_lines is None:  # deleted
        return []
    before = known_weights(chr(10).join(old_lines))
    after = known_weights(chr(10).join(new_lines))
    if after is None:
        return ["%s: the known list is not valid JSON with an \"entries\" array" % path]
    found = []
    for key, n in sorted(after.items()):
        was = (before or {}).get(key, 0)
        if n > was:
            found.append("%s: known-list entry %s %s (count %s -> %s): a known list only shrinks. Fix the code, or make this the kit's install change"
                         % (path, key, "added" if was == 0 else "raised", was, n))
    return found


def plugin_dir(manifest: str) -> str:
    """The folder a plugin manifest belongs to, with a trailing slash: the parent of .claude-plugin/."""
    parts = manifest.split("/")[:-1]
    if parts and parts[-1] == ".claude-plugin":
        parts = parts[:-1]
    return "/".join(parts) + "/" if parts else ""


def missing_plugin_notes(root: Path, cfg: dict, paths: list[str], notes: list["Note"]) -> list[str]:
    """One offence per plugin whose files the change touches with no note naming its manifest."""
    if not cfg.get("plugin_notes_required"):
        return []
    exempt = [glob_to_re(g) for g in cfg.get("plugin_note_exempt") or []]
    noted = {n.plugin for n in notes}
    manifests = sorted({p.relative_to(root).as_posix() for g in cfg["plugins"] for p in root.glob(g) if p.is_file()})
    found = []
    for manifest in manifests:
        folder = plugin_dir(manifest)
        touched = [p for p in paths if p.startswith(folder) and not any(e.match(p) for e in exempt)]
        if touched and manifest not in noted:
            found.append("%s: %d file%s changed (%s) and no change note names %s" % (
                folder.rstrip("/"), len(touched), "" if len(touched) == 1 else "s", touched[0], manifest))
    return found


def deletes_a_note(root: Path, cfg: dict, base: str | None) -> bool:
    """True when the change deletes a change note: the mark of the fold commit.
    base None: the staged change (index against HEAD)."""
    args = ["diff", "--name-only", "--no-renames", "--diff-filter=D", "-z"]
    args += ["--cached"] if base is None else [base, "HEAD"]
    out = _run_git(args, cwd=root, check=False).stdout
    folder = cfg["notes_dir"] + "/"
    return any(f.startswith(folder) and f.endswith(".md") and not f.endswith("/README.md")
               for f in out.split(chr(0)) if f)


def is_fold(root: Path, cfg: dict, names: list[str], base: str | None) -> bool:
    """DS320: only the fold commit on the default branch may change a version. Every other branch,
    a release or integration branch too, is checked in full."""
    return cfg["default_branch"] in names and deletes_a_note(root, cfg, base)


def merge_from_default(root: Path, cfg: dict) -> str | None:
    """DL543: the MERGE_HEAD commit while a merge of the default branch (or of an ancestor of it) is being
    committed, else None. The staged check then compares the index with MERGE_HEAD: only the paths where the
    result differs from what the merge brings in are the branch's own."""
    head = _run_git(["rev-parse", "-q", "--verify", "MERGE_HEAD^{commit}"], cwd=root, check=False)
    sha = head.stdout.strip() if head.returncode == 0 else ""
    if not sha:
        return None
    for ref in ("origin/" + cfg["default_branch"], cfg["default_branch"]):
        if _rev(ref, root) is None:
            continue
        if _run_git(["merge-base", "--is-ancestor", sha, ref], cwd=root, check=False).returncode == 0:
            return sha
    return None


def branch_names(root: Path, forced: str | None) -> list[str]:
    """The branch the check runs for. Detached (fast_guards checks a pushed commit
    in a detached worktree): the local branches that point at HEAD."""
    if forced:
        return [forced]
    name = _current_branch(root)
    if name:
        return [name]
    out = _git(["for-each-ref", "--points-at", "HEAD", "--format=%(refname:short)", "refs/heads"],
                 cwd=root, check=False)
    return out.split()


# --------------------------------------------------------------------------
# spec text
# --------------------------------------------------------------------------

def changelog_range(lines: list[str], heading: str) -> tuple[int, int] | None:
    """1-based inclusive line range of the change-log section: its heading up to
    the line before the next heading of the same or a higher level."""
    for i, line in enumerate(lines):
        m = HEADING_RE.match(line)
        if not (m and m.group(2).startswith(heading)):
            continue
        level = len(m.group(1))
        end = len(lines)
        for j in range(i + 1, len(lines)):
            n = HEADING_RE.match(lines[j])
            if n and len(n.group(1)) <= level:
                end = j
                break
        return i + 1, end
    return None


def show(root: Path, ref: str, path: str) -> list[str] | None:
    p = _run_git(["show", "%s:%s" % (ref, path)], cwd=root, check=False)
    return p.stdout.splitlines() if p.returncode == 0 else None


def changed_lines(root: Path, base: str, path: str, new: str = "HEAD") -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """(removed, added) lines of one file between base and `new` (a ref, or "" for the index): (line number, text)."""
    ends = [base, new] if new else ["--cached", base]
    diff = _run_git(["diff", "-U0", "--no-renames", "--no-color", *ends, "--", path], cwd=root).stdout
    removed: list[tuple[int, str]] = []
    added: list[tuple[int, str]] = []
    old = new = 0
    in_hunk = False  # '--- ' and '+++ ' are file headers only before the first @@
    for line in diff.splitlines():
        m = HUNK_RE.match(line)
        if m:
            old, new = int(m.group(1)), int(m.group(3))
            in_hunk = True
            continue
        if not in_hunk:
            continue
        if line.startswith("-"):
            removed.append((old, line[1:]))
            old += 1
        elif line.startswith("+"):
            added.append((new, line[1:]))
            new += 1
    return removed, added


def spec_offences(root: Path, base: str, path: str, heading: str, new: str = "HEAD") -> list[str]:
    old_lines = show(root, base, path)
    new_lines = show(root, new, path)
    if old_lines is None or new_lines is None:  # a spec added or deleted has no version to protect
        return []
    removed, added = changed_lines(root, base, path, new)
    old_rng = changelog_range(old_lines, heading) if heading else None
    new_rng = changelog_range(new_lines, heading) if heading else None
    found: dict[int, str] = {}
    for side, rng, rows in (("old", old_rng, removed), ("new", new_rng, added)):
        for no, text in rows:
            if VERSION_RE.match(text) or text.startswith("**Version:**"):
                found.setdefault(no, "%s:%d: the **Version:** line is changed" % (path, no))
            elif rng and rng[0] <= no <= rng[1]:
                found.setdefault(no, "%s:%d: the change log (\"%s\") is changed" % (path, no, heading))
    return [found[k] for k in sorted(found)]


def plugin_offences(root: Path, base: str, path: str, new: str = "HEAD") -> list[str]:
    """A plugin manifest's "version" line changed (a file added or deleted has none to protect)."""
    if show(root, base, path) is None or show(root, new, path) is None:
        return []
    removed, added = changed_lines(root, base, path, new)
    found = {no: "%s:%d: the plugin \"version\" line is changed" % (path, no)
             for no, text in removed + added if PLUGIN_VERSION_RE.match(text)}
    return [found[k] for k in sorted(found)]


# --------------------------------------------------------------------------
# notes
# --------------------------------------------------------------------------

class Note:
    def __init__(self, path: str, spec: str, plugin: str, kind: str, text: str):
        self.path, self.spec, self.plugin, self.kind, self.text = path, spec, plugin, kind, text


def parse_note(path: str, text: str) -> Note | str:
    """A Note, or the reason it is malformed (prefixed with file:line)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return "%s:1: a change note starts with a '---' front matter line" % path
    meta: dict[str, str] = {}
    end = None
    for i, raw in enumerate(lines[1:], start=2):
        if raw.strip() == "---":
            end = i
            break
        line = re.sub(r"\s+#.*$", "", raw).strip()
        if not line:
            continue
        key, sep, value = line.partition(":")
        if not sep:
            return "%s:%d: expected 'key: value' in the front matter" % (path, i)
        meta[key.strip()] = value.strip().strip("'\"")
    if end is None:
        return "%s:%d: the front matter is not closed with '---'" % (path, len(lines))
    spec = meta.get("spec", "")
    plugin = meta.get("plugin", "")
    if not spec and not plugin:
        return "%s:1: front matter needs 'spec: <path of the spec file>' or 'plugin: <path of plugin.json>'" % path
    kind = meta.get("change", "")
    if kind not in KINDS:
        return "%s:1: 'change' must be one of %s (found '%s')" % (path, ", ".join(KINDS), kind)
    body = " ".join(" ".join(lines[end:]).split())
    if not body:
        return "%s:%d: the note has no text for the change log" % (path, end)
    return Note(path, D.posix(spec) if spec else "", D.posix(plugin) if plugin else "", kind, body)


def read_notes(root: Path, cfg: dict) -> tuple[list[Note], list[str]]:
    notes: list[Note] = []
    problems: list[str] = []
    folder = root / cfg["notes_dir"]
    if not folder.is_dir():
        return notes, problems
    for f in sorted(folder.glob("*.md")):
        if f.name.lower() == "readme.md":
            continue
        rel = "%s/%s" % (cfg["notes_dir"], f.name)
        got = parse_note(rel, f.read_text(encoding="utf-8-sig"))
        (problems if isinstance(got, str) else notes).append(got)
    return notes, problems


# --------------------------------------------------------------------------
# check
# --------------------------------------------------------------------------

def path_offences(root: Path, cfg: dict, base: str, new: str, path: str) -> list[str]:
    """What one changed path breaks: a CHANGELOG file, a spec's version or change log, a plugin's version, a known list that grew.
    `new` is the ref the change ends at, or "" for the index (the staged changes)."""
    if re.match(r"(?i)^changelog", path.rsplit("/", 1)[-1]):
        return ["%s: a changelog file is changed" % path]
    if is_spec(path, cfg):
        return spec_offences(root, base, path, heading_for(cfg, path), new)
    if is_plugin(path, cfg):
        return plugin_offences(root, base, path, new)
    if is_known_list(path, cfg):
        return known_list_offences(root, base, path, new)
    return []


def cmd_check(args: argparse.Namespace) -> int:
    root = _git_root(args)
    cfg = notes_config(root, args.config)
    notes, problems = read_notes(root, cfg)
    names = branch_names(root, args.branch)
    fold = False
    if args.staged:
        # The index against HEAD: what the commit about to be made changes. No base ref, no fetch.
        if _rev("HEAD", root) is not None:  # a repository with no commit yet has nothing to protect
            fold = is_fold(root, cfg, names, None)
        if _rev("HEAD", root) is not None and not fold:
            # DL543: a merge of the default branch is judged against what it brings in (MERGE_HEAD), so the
            # default branch's own fold edits are not the branch's.
            base = merge_from_default(root, cfg) or "HEAD"
            out = _run_git(["diff", "--cached", "--name-only", "--no-renames", "-z", base], cwd=root).stdout
            for path in sorted(f for f in out.split(chr(0)) if f):
                problems += path_offences(root, cfg, base, "", path)
    else:
        base_ref = args.base_ref or "origin/" + cfg["default_branch"]
        if _rev(base_ref, root) is None:
            raise NoteError("base ref '%s' not found. Run 'git fetch' or pass --base-ref." % base_ref)
        mb = _run_git(["merge-base", "HEAD", base_ref], cwd=root, check=False)
        if mb.returncode != 0 or not mb.stdout.strip():
            raise NoteError("HEAD and '%s' have no common ancestor" % base_ref)
        base = mb.stdout.strip()
        fold = is_fold(root, cfg, names, base)
        if not fold:
            paths = list(_changed_files(base, root))
            for path in paths:
                problems += path_offences(root, cfg, base, "HEAD", path)
            problems += missing_plugin_notes(root, cfg, paths, notes)
    if problems:
        print("change-notes: FAIL")
        for p in problems:
            print("  " + p)
        if not fold:
            print("Do not edit a spec's or plugin's version, a spec's change log, or a CHANGELOG file, on any branch.")
            print("Add a change note instead (and one for each changed plugin): %s/<task-id>-<slug>.md with 'spec:' (or 'plugin:') and 'change: patch|minor|major'." % cfg["notes_dir"])
            print("It is folded on the default branch after the release merges (DL-24).")
        return 1
    print("change-notes: ok (%s)" % ("fold commit on the default branch" if fold else "no version, change-log or CHANGELOG edits"))
    return 0


# --------------------------------------------------------------------------
# fold
# --------------------------------------------------------------------------

def bump_tuple(version: tuple[int, int, int], kind: str) -> tuple[int, int, int]:
    major, minor, patch = version
    if kind == "major":
        return major + 1, 0, 0
    if kind == "minor":
        return major, minor + 1, 0
    return major, minor, patch + 1


def plan_spec(root: Path, cfg: dict, spec: str, notes: list[Note], date: str, extra: list | None = None) -> tuple[str, str, str, str]:
    """(new text, old version, new version, highest kind) for one spec. History files to write (D360) go in `extra`."""
    extra = [] if extra is None else extra
    path = root / spec
    if not path.is_file():
        raise NoteError("%s: note spec '%s' does not exist" % (notes[0].path, spec))
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    idx = next((i for i, l in enumerate(lines) if VERSION_RE.match(l)), None)
    if idx is None:
        raise NoteError("%s: no '**Version:** X.Y.Z' line to bump" % spec)
    m = VERSION_RE.match(lines[idx])
    old = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
    kind = max((n.kind for n in notes), key=KINDS.index)
    new = bump_tuple(old, kind)
    new_s = "%d.%d.%d" % new
    lines[idx] = "%s%s%s" % (m.group(1), new_s, m.group(5))
    heading = heading_for(cfg, spec)
    if heading:  # a spec that names no change-log heading has only its version bumped
        rng = changelog_range(lines, heading)
        if rng is None:
            raise NoteError("%s: no change-log heading starting '%s'" % (spec, heading))
        entry = ["", "**%s — %s.**" % (new_s, date), ""] + ["- " + n.text for n in notes]
        at = rng[0]  # right under the heading (rng[0] is its 1-based line)
        if at < len(lines) and lines[at].strip():
            entry.append("")
        lines[at:at] = entry
        hrel = history_rel(spec)
        old_h = None
        if (root / hrel).is_file():
            with open(root / hrel, encoding="utf-8", newline="") as hf:
                old_h = hf.read().replace("\r\n", "\n")
        lines, htext = trim_entries(lines, changelog_range(lines, heading), spec, old_h)
        if htext is not None:
            extra.append((hrel, htext.replace("\n", eol)))
    return eol.join(lines), "%d.%d.%d" % old, new_s, kind


def plan_plugin(root: Path, plugin: str, notes: list[Note]) -> tuple[str, str, str, str]:
    """(new text, old version, new version, highest kind) for one plugin manifest."""
    path = root / plugin
    if not path.is_file():
        raise NoteError("%s: note plugin '%s' does not exist" % (notes[0].path, plugin))
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    idx = next((i for i, l in enumerate(lines) if PLUGIN_VERSION_RE.match(l)), None)
    if idx is None:
        raise NoteError("%s: no '\"version\": \"X.Y.Z\"' line to bump" % plugin)
    m = PLUGIN_VERSION_RE.match(lines[idx])
    old = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
    kind = max((n.kind for n in notes), key=KINDS.index)
    new_s = "%d.%d.%d" % bump_tuple(old, kind)
    lines[idx] = "%s%s%s" % (m.group(1), new_s, m.group(5))
    return eol.join(lines), "%d.%d.%d" % old, new_s, kind


def notes_of_release(root: Path, notes: list[Note], release: str) -> list[Note]:
    """DS274: drop the notes the record puts in another release. Unknown task or no record: keep."""
    m = re.search(r"(\d+)\s*$", release or "")
    known = D.task_releases(root)
    if not m or not known:
        return notes
    want = int(m.group(1))
    kept = []
    for n in notes:
        t = re.match(r"[A-Za-z]+\d+", n.path.rsplit("/", 1)[-1])
        if known.get(t.group(0) if t else "", want) == want:
            kept.append(n)
    return kept


def cmd_fold(args: argparse.Namespace) -> int:
    root = _git_root(args)
    cfg = notes_config(root, args.config)
    notes, problems = read_notes(root, cfg)
    if problems:
        print("change-notes: cannot fold")
        for p in problems:
            print("  " + p)
        return 1
    if args.release and not args.all:
        notes = notes_of_release(root, notes, args.release)
    if not notes:
        print("change-notes: no notes in %s/ for this fold; nothing to fold" % cfg["notes_dir"])
        return 0
    date = args.date or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    by_spec: dict[str, list[Note]] = {}
    by_plugin: dict[str, list[Note]] = {}
    for n in notes:
        if n.spec:
            by_spec.setdefault(n.spec, []).append(n)
        if n.plugin:
            by_plugin.setdefault(n.plugin, []).append(n)
    extra: list[tuple[str, str]] = []
    plans = {spec: plan_spec(root, cfg, spec, group, date, extra) for spec, group in sorted(by_spec.items())}
    plans.update({plugin: plan_plugin(root, plugin, group) for plugin, group in sorted(by_plugin.items())})
    verb = "would fold" if args.dry_run else "folded"
    for spec, (text, old, new, kind) in plans.items():
        group = by_spec.get(spec) or by_plugin[spec]
        print("%s %d note%s into %s: %s -> %s (%s), entry dated %s" % (
            verb, len(group), "" if len(group) == 1 else "s", spec, old, new, kind, date))
        for n in group:
            print("  - %s: %s" % (n.path, n.text))
        if not args.dry_run:
            with open(root / spec, "w", encoding="utf-8", newline="") as f:
                f.write(text)
    for hrel, htext in extra:
        print("%s the oldest change-log entries to %s (DOCSPEC R7.7)" % ("would move" if args.dry_run else "moved", hrel))
        if not args.dry_run:
            with open(root / hrel, "w", encoding="utf-8", newline="") as f:
                f.write(htext)
    if not args.dry_run:
        for n in notes:
            (root / n.path).unlink()
    return 0


def cmd_pending(args: argparse.Namespace) -> int:
    root = _git_root(args)
    cfg = notes_config(root, args.config)  # a broken config is a usage error here too
    notes, problems = read_notes(root, cfg)
    waiting = [n.path for n in notes] + problems
    if waiting:
        print("change-notes: %d note%s wait to be folded; the versions they name are not raised yet" % (
            len(waiting), "" if len(waiting) == 1 else "s"))
        for w in waiting:
            print("  " + w)
        print("Fold them: docs_fold.py fold --shipped (on the default branch, after the merge), then push.")
        return 1
    print("change-notes: nothing waits to be folded")
    return 0



def full_progress_stale(root: Path) -> bool:
    """True when `project_artifacts.py pending` lists Full Progress as changed since its last publish.
    Any failure (no record, no script) answers False: the notice is advice, never a reason to fail a fold."""
    import json
    import subprocess
    script = Path(__file__).resolve().parent / "project_artifacts.py"
    if not script.is_file() or not (root / "docs" / "project").exists():
        return False
    try:
        out = subprocess.run([sys.executable, str(script), "pending", "--json"], cwd=str(root),
                             capture_output=True, text=True, timeout=60)
        data = json.loads(out.stdout or "{}")
    except (OSError, ValueError, subprocess.SubprocessError):
        return False
    return any(a.get("key") == "full-progress" for a in data.get("artifacts", []))


STALE_NOTICE = ("Full Progress is stale: this release changed the record. Wait 60 s after the last record change, "
                "then run `project_artifacts.py pending --json --refresh`, publish the path it prints, run "
                "`mark-published full-progress --url <URL>`, and commit the record.")


def verify_doc(path: Path) -> None:
    """DL421: a change note says the author checked the doc, so `last_verified` becomes today. That clears the
    code-newer-than-doc warning (T2). The line is rewritten in place; a doc with no front matter is left alone."""
    raw = path.read_bytes().decode("utf-8")
    fm, _body, ok = D.parse_front_matter(raw.replace("\r\n", "\n"))
    if not ok:
        return
    crlf = "\r\n" in raw
    text = D.set_front_matter(raw.replace("\r\n", "\n"), {"last_verified": D.today()})
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print(f"last_verified set to {D.today()}")


INDEX_HINT = "run docs_index.py build"


def refresh_index(root: Path, only_if_stale: bool = False) -> tuple[int, str]:
    """DL452: run the docs index build in this working tree, so a writer never leaves a generated file stale.

    Returns (0, line) when the index was rebuilt or is already fresh, (1, error) when the build failed,
    and (2, note) when no rebuild is possible here: the project has no docs/docs.json, or docs_index.py
    cannot be loaded beside this script. With only_if_stale it builds only when a generated file would
    change. It never commits or pushes."""
    if not D.has_config(root):
        return 2, f"docs index not rebuilt: this project has no {D.CONFIG_REL}"
    try:
        import docs_index as I
    except Exception as exc:  # a broken install: the writer keeps its change
        return 2, f"docs index not rebuilt: docs_index.py cannot be loaded ({type(exc).__name__}: {exc}); {INDEX_HINT}"
    try:
        stale = I.stale_generated(root)
        if only_if_stale and not stale:
            return 0, "docs index: generated files are fresh"
        I.build(root)
        left = I.stale_generated(root)
    except Exception as exc:
        return 1, f"docs index build failed: {type(exc).__name__}: {exc}"
    if left:
        return 1, "docs index build failed: still stale: " + ", ".join(left)
    return 0, "docs index rebuilt (docs_index.py build)" + (": " + ", ".join(stale) if stale else "")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("note")
    n.add_argument("--doc", required=True)
    n.add_argument("--task", required=True)
    n.add_argument("--change", choices=list(RANK), default="minor")
    n.add_argument("--text", required=True)
    n.add_argument("--section", default="")
    n.add_argument("--breaking", action="store_true")
    n.add_argument("--root", default=None)
    shipped = argparse.ArgumentParser(add_help=False)
    shipped.add_argument("--config", help="settings JSON (relative to the repository root), e.g. tools/change-notes.json; "
                         "implies --shipped. Without it --shipped reads scripts/delivery/gate.json")
    shipped.add_argument("--shipped", action="store_true", help="shipped spec and plugin notes (the notes folder of the settings)")
    pd = sub.add_parser("pending", parents=[shipped])
    pd.add_argument("--root", default=None)
    f = sub.add_parser("fold", parents=[shipped])
    f.add_argument("--release", default=None, help="RELEASE-n (required for doc notes)")
    f.add_argument("--date", default=None)
    f.add_argument("--dry-run", action="store_true")
    f.add_argument("--all", action="store_true", help="fold every note, whatever release its task belongs to")
    f.add_argument("--root", default=None)
    c = sub.add_parser("check", parents=[shipped], help="fail on a version or change-log edit (only the fold commit on the default branch may make one)")
    c.add_argument("--base-ref", help="base to diff against (default origin/<default_branch>); the merge base is used")
    c.add_argument("--staged", action="store_true", help="judge the staged changes (index against HEAD); no base ref")
    c.add_argument("--branch", help="branch name to judge (default: the checked-out branch)")
    c.add_argument("--root", default=None)
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" in argv:  # a package-manager script passes a lone -- through: drop it
        argv.remove("--")
    a = ap.parse_args(argv)
    if a.cmd == "check" or getattr(a, "config", None) or getattr(a, "shipped", False):
        try:
            return {"check": cmd_check, "fold": cmd_fold, "pending": cmd_pending}[a.cmd](a)
        except NoteError as exc:
            print("error: %s" % exc, file=sys.stderr, flush=True)
            return exc.code
    if a.cmd == "fold" and not a.release:
        ap.error("fold: --release RELEASE-n is required for doc notes (or pass --shipped / --config)")
    root = D.repo_root(a.root)

    if a.cmd == "note":
        ndir, doc = notes_dir_for_doc(a.doc)
        if not (root / doc).is_file():
            print(f"no such doc: {doc}", file=sys.stderr)
            return 2
        if "\n" in a.text:
            print("a change note is one line", file=sys.stderr)
            return 2
        slug = re.sub(r"[^A-Za-z0-9._-]+", "-", a.task).strip("-")
        dest = root / ndir / f"{slug}.md"
        if dest.exists():
            print(f"note exists: {D.posix(dest.relative_to(root))} (edit it, one note per task per doc)", file=sys.stderr)
            return 2
        dest.parent.mkdir(parents=True, exist_ok=True)
        fm = ["---", f"change: {a.change}"]
        if a.breaking:
            fm.append("breaking: true")
        if a.section:
            fm.append(f'section: "{a.section}"')
        fm += [f"task: {a.task}", "---", a.text, ""]
        dest.write_text("\n".join(fm), encoding="utf-8")
        print("wrote", D.posix(dest.relative_to(root)))
        verify_doc(root / doc)
        code, line = refresh_index(root)  # DL452: a note never leaves a generated file stale
        print(line, file=sys.stderr if code == 1 else sys.stdout)
        return 1 if code == 1 else 0

    if a.cmd == "pending":
        found = find_notes(root)
        for doc, files in found.items():
            print(f"{doc}: {len(files)} note(s) waiting for the release fold")
        return 1 if found else 0

    date = a.date or D.today()
    plan = fold(root, a.release, date, a.dry_run, a.all)
    if not plan:
        print("no change notes: nothing to fold")
        return 0
    bad = 0
    for p in plan:
        if "error" in p:
            bad += 1
            print(f"ERROR {p['doc']}: {p['error']}")
            continue
        print(f"{'would fold' if a.dry_run else 'folded'} {p['doc']}: {p['old']} -> {p['new']} ({p['kind']}, {len(p['files'])} note(s))")
        if p.get("history"):
            print(f"moved the oldest Versions rows to {p['history']} (DOCSPEC R7.7)")
    if not bad and not a.dry_run and full_progress_stale(root):
        print(STALE_NOTICE)
    return 2 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
