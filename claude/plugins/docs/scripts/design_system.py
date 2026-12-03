#!/usr/bin/env python3
"""design_system: the design system's folder, versions and approvals (DOCSPEC section 15).

  design_system.py init [--apply]                     create docs/design-system/ from the templates (never overwrites)
  design_system.py status                             versions, the enforced one, approvals, drift
  design_system.py check [--json]                     findings (also run by docs_check.py)
  design_system.py visuals [--version V]              rebuild review-visuals/index.html (offline gallery)
  design_system.py promote --approved-by WHO --approved-on DATE --evidence TEXT [--apply]
                                                      next-version -> the next numbered folder, only with a recorded approval
  design_system.py approve-implementation VERSION --approved-on DATE --evidence TEXT [--apply]
  design_system.py approve-implementation VERSION --as-live --evidence TEXT [--apply]
                                                      one-time: the version is already live as-is; records that with the owner's evidence
  design_system.py verify [--release] [--json]        blocking checks (exit 1): every numbered version has an owner approval record, the
                                                      enforced version has an implementation approval, the gallery carries a fresh source
                                                      stamp (fails on release branches and with --release; warns on task branches)
  design_system.py relink VERSION [--base REF] [--apply]
                                                      accept a link-only edit of an approved version (files moved): every changed
                                                      line differs only in link targets and each new target exists; records the new digest
  design_system.py guards --stack typescript-vitest [--dest DIR] [--apply]
                                                      copy the guard-test templates for a stack
                                                      (--stack typescript-vitest-kit: the enforcement kit: no app CSS scan,
                                                      DOM layout checker, wizard behaviour harness; each with a ratchet list)
  design_system.py components [--only date-picker,time-picker,number-keypad] [--stack react-typescript] [--dest DIR] [--apply]
                                                      opt-in shared component templates: copy the chosen components (code, CSS on
                                                      tokens, tests) to DIR (default src/ui/pickers) and add their sections to
                                                      next-version/components.md, their words to the Component words table
                                                      of content.md (no duplicates), and a CHANGES.md entry; never overwrites
  design_system.py brief [--apply]                    write or refresh the UI brief checklist (a marked block) in AGENTS.md
                                                      and .github/pull_request_template.md; safe to run again
  design_system.py styles [--json]                    read-only: list the project's style files and CSS custom properties

Layout (R15.1): docs/design-system/{README.md, approvals.json, next-version/, v1/, v2/ ...}.
Every command is a dry run until --apply. Standard library only, Python 3.9 or later.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs_lib as D  # noqa: E402
import gallery_draw as G  # noqa: E402
import gallery_tokens as GT  # noqa: E402
import gen_badge as B  # noqa: E402

PLUGIN = Path(__file__).resolve().parent.parent
TEMPLATES = PLUGIN / "templates" / "design-system"
DS_REL = "docs/design-system"
DRAFT = "next-version"
NUMBERED = re.compile(r"^v([1-9]\d*)$")
VERSION_FILES = ("README.md", "ux-rules.md", "components.md", "tokens.md", "content.md", "CHANGES.md", "review-visuals/index.html")
ONE_TIME = ("audit", "visual")  # added once after approval, then frozen too (R15.5); not in the digest
STATUS_RE = re.compile(r"<!-- status:start -->.*?<!-- status:end -->", re.S)
ENTRY_RE = re.compile(r"^- C\d+\b", re.M)
ORDER_RE = re.compile(r"^#{1,6}\s*order of work\b", re.I | re.M)
RULE_ID_RE = re.compile(r"^\|\s*(UX-\d+)\s*\|", re.M)
CORE_IDS = tuple(f"CORE-{n}" for n in range(1, 8))
GUARD_STACKS = {"typescript-vitest": "typescript-vitest", "typescript-vitest-kit": "typescript-vitest-kit"}
# Opt-in shared component templates (R15.10): templates/design-system/components/<stack>/.
COMPONENT_STACKS = {"react-typescript": "react-typescript"}
COMPONENTS = {
    "date-picker": ("Date picker", ("DatePicker.tsx", "date-picker-logic.ts", "date-picker.css", "DatePicker.test.tsx")),
    "time-picker": ("Time picker", ("TimePicker.tsx", "time-picker-logic.ts", "time-picker.css", "TimePicker.test.tsx")),
    "number-keypad": ("Number keypad", ("NumberKeypad.tsx", "number-keypad-logic.ts", "number-keypad.css", "NumberKeypad.test.tsx")),
}
COMPONENT_SHARED = ("PickerIcon.tsx", "picker-base.css", "test-dom.ts")
COMPONENT_DEST = "src/ui/pickers"
COMPONENT_MARK = "<!-- luismc-docs component: {name} -->"
SECTION_NUM_RE = re.compile(r"^## (\d+)\.", re.M)
ADD_HEAD_RE = re.compile(r"^## How to add a component\b", re.M)
CHANGE_NUM_RE = re.compile(r"^- C(\d+)\b", re.M)
WORDS_HEAD = "## Component words"
WORDS_INTRO = ("The words of the shared components (`design_system.py components`). A project changes a word here "
               "and passes it to the component through its `labels` prop. `{min}`, `{max}`, `{n}`, `{unit}` and "
               "`{pattern}` are filled in by the component.\n\n| Word | Component |\n|---|---|\n")
WORDS_PARA_RE = re.compile(r"^### Words \(content\.md\)\s*\n+(.+?)(?:\n\s*\n|\Z)", re.M | re.S)
QUOTED_RE = re.compile(r'"([^"]+)"')
TABLE_WORD_RE = re.compile(r"^\|\s*([^|\n]+?)\s*\|", re.M)
ERR, WARN = "error", "warning"
CHANGES_HEAD = "# Changes from {name}\n\nOne entry per change, `- C<n>: what changed (file; source)`.\n\n<!-- - C1: what changed (file; source) -->\n"


def finding(sev, code, path, msg):
    return {"severity": sev, "code": code, "path": path, "message": msg}


def today() -> str:
    return os.environ.get("DOCS_TODAY") or dt.date.today().isoformat()


# ------------------------------------------------------------------ layout
def ds_dir(root: Path) -> Path:
    return Path(root) / DS_REL


def numbers(root: Path) -> list:
    d = ds_dir(root)
    if not d.is_dir():
        return []
    return sorted(int(m.group(1)) for p in d.iterdir() if p.is_dir() and (m := NUMBERED.match(p.name)))


def retired(root: Path, n: int) -> bool:
    """True when approvals.json marks version vN `retired` (a non-empty date) and its folder is gone (R2.7, R15.1)."""
    if (ds_dir(root) / f"v{n}").is_dir():
        return False
    rec = read_approvals(root).get("versions", {}).get(f"v{n}")
    mark = rec.get("retired") if isinstance(rec, dict) else None
    return isinstance(mark, str) and bool(mark.strip())


def archived(root: Path, n: int) -> bool:
    """True when old version vN is gone on purpose: deleted and marked retired in approvals.json, or moved to
    docs/archive/design-system-vN/ or docs/archive/design-system/vN/ before R2.7 dropped archive/ (R15.1)."""
    a = Path(root) / "docs" / "archive"
    return retired(root, n) or (a / f"design-system-v{n}").is_dir() or (a / "design-system" / f"v{n}").is_dir()


def enforced(root: Path) -> str | None:
    """The version apps follow: the highest numbered folder, else next-version (R15.3)."""
    n = numbers(root)
    if n:
        return f"v{n[-1]}"
    return DRAFT if (ds_dir(root) / DRAFT).is_dir() else None


def _norm(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def tree_digest(folder: Path) -> str:
    """sha256 over `relpath hash` lines of every file but the one-time audit/ and visual/ (R15.5)."""
    rels = {}
    for p in Path(folder).rglob("*"):
        if p.is_file():
            rel = p.relative_to(folder).as_posix()
            if rel.split("/")[0] not in ONE_TIME:
                rels[rel] = p
    # sorted as strings (code points), not as Paths: Windows compares Paths case-insensitively
    lines = [f"{rel} {hashlib.sha256(_norm(rels[rel].read_bytes())).hexdigest()}" for rel in sorted(rels)]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def read_approvals(root: Path) -> dict:
    p = ds_dir(root) / "approvals.json"
    if p.is_file():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            return {"versions": {}}
    return {"versions": {}}


def write_approvals(root: Path, data: dict) -> None:
    (ds_dir(root) / "approvals.json").write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _set_writable(folder: Path, writable: bool) -> None:
    for p in Path(folder).rglob("*"):
        if p.is_file():
            mode = p.stat().st_mode
            p.chmod(mode | stat.S_IWUSR if writable else mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


# ------------------------------------------------------------------ visuals
def _inline(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)


def _cell(c: str) -> str:
    c = c.strip()
    inner = c.strip("`")
    if re.fullmatch(r"#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)|hsla?\([^)]*\)", inner):
        return f'<span class="sw" style="background:{html.escape(inner)}"></span>{_inline(c)}'
    return _inline(c)


def md_to_html(text: str) -> str:
    """A small Markdown renderer for the gallery: headings, lists, tables, code, paragraphs. No network."""
    out, lines, i = [], text.splitlines(), 0
    para: list = []

    def flush():
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()

    while i < len(lines):
        ln = lines[i]
        if ln.startswith("<!--"):
            i += 1
        elif ln.startswith("```"):
            flush()
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre>" + html.escape("\n".join(lines[i + 1:j])) + "</pre>")
            i = j + 1
        elif re.match(r"#{1,6}\s", ln):
            flush()
            lvl = len(ln) - len(ln.lstrip("#"))
            title = ln[lvl:].strip()
            out.append(f'<h{lvl} id="{re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")}">{_inline(title)}</h{lvl}>')
            i += 1
        elif ln.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append([c for c in lines[i].strip().strip("|").split("|")])
                i += 1
            body = [r for r in rows if not all(re.fullmatch(r"\s*:?-+:?\s*", c) for c in r)]
            if body:
                head, rest = body[0], body[1:]
                out.append("<table><thead><tr>" + "".join(f"<th>{_inline(c.strip())}</th>" for c in head) + "</tr></thead><tbody>"
                           + "".join("<tr>" + "".join(f"<td>{_cell(c)}</td>" for c in r) + "</tr>" for r in rest) + "</tbody></table>")
        elif re.match(r"\s*[-*]\s", ln):
            flush()
            items = []
            while i < len(lines) and re.match(r"\s*[-*]\s", lines[i]):
                items.append(re.sub(r"^\s*[-*]\s", "", lines[i]))
                i += 1
            out.append("<ul>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + "</ul>")
        elif not ln.strip():
            flush()
            i += 1
        else:
            para.append(ln.strip())
            i += 1
    flush()
    return "\n".join(out)


GALLERY_SCRIPT_VERSION = 3  # bump whenever the drawing changes (R15.2); an older stamp makes next-version's gallery stale (DS4)
GALLERY_CSS = (
    ":root{--bg:#F5F6F8;--fg:#141A23;--mute:#556070;--line:#D5DAE1;--code:#ECEEF2}"
    "@media(prefers-color-scheme:dark){:root{--bg:#0F141B;--fg:#E7EBF0;--mute:#9AA5B4;--line:#2A3442;--code:#1E2733}}"
    "body{margin:0;font:12.96px/1.5 system-ui,sans-serif;background:var(--bg);color:var(--fg)}"
    "nav{position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);padding:8px 16px;display:flex;gap:16px;flex-wrap:wrap;z-index:10}"
    "nav a{color:var(--fg)}main{max-width:960px;margin:0 auto;padding:0 16px 48px}"
    "table{border-collapse:collapse;width:100%;margin:12px 0;display:block;overflow-x:auto}"
    "th,td{border:1px solid var(--line);padding:4px 8px;text-align:left;vertical-align:top}"
    "code,pre{background:var(--code);border-radius:4px}code{padding:0 4px}pre{padding:8px;overflow-x:auto}"
    ".sw{display:inline-block;width:1.1em;height:1.1em;border:1px solid var(--line);vertical-align:-.2em;margin-right:6px}"
    "section{border-top:1px solid var(--line);margin-top:24px}.meta{color:var(--mute);margin:4px 0}"
    ".pair{display:flex;flex-wrap:wrap;gap:12px;margin:8px 0}.theme{flex:1 1 280px;min-width:0}"
    ".canvas{border:1px solid var(--line);border-radius:6px;overflow-x:auto}.canvas p{margin:8px 0}"
    ".cr{display:inline-block;font:600 10.8px/1.4 system-ui,sans-serif;padding:0 6px;border:1px solid currentColor;border-radius:4px;margin:0 4px 0 2px}"
    ".cr.fail{text-decoration:underline wavy}.gap{color:#8a5300;font-weight:600;margin:2px 0}"
    ".swb{display:inline-block;width:56px;height:28px;border:1px solid var(--line);vertical-align:middle;margin-right:6px}"
    ".demo{display:flex;align-items:flex-end;gap:12px;flex-wrap:wrap}.demo div{background:#7a8590;color:#fff;padding:4px 8px}"
    "nav .gen-badge{margin-left:auto}"
) + B.BADGE_CSS
SECTIONS = (("README.md", "Version"), ("CHANGES.md", "Changes"), ("ux-rules.md", "Rules"), ("components.md", "Components"),
            ("tokens.md", "Tokens"), ("content.md", "Words"))


def sources_digest(folder: Path) -> str:
    h = hashlib.sha256()
    for name, _ in SECTIONS:
        p = Path(folder) / name
        h.update(_norm(p.read_bytes()) if p.is_file() else b"-")
    return h.hexdigest()[:16]


def _read(folder: Path, name: str) -> str:
    p = Path(folder) / name
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def _swatch(v):
    return f'<span class="swb" style="background:{html.escape(v)}"></span><code>{html.escape(v)}</code>' if GT.is_hex(v) else f'<span class="gap">not a plain colour: {html.escape(v or "(empty)")}</span>'


def _token_samples(toks, gaps, failures) -> list:
    """The drawn token sections: colour with contrast, type, spacing, radius, shadows. Returns [(id, label, html)]."""
    out = []
    # colour swatches, one row per colour token
    rows = []
    for name, v in toks.values.items():
        if not name.startswith(toks.prefix + "color-"):
            continue
        light, dark = v["light"], v["dark"]
        if not GT.is_hex(light) or (dark and not GT.is_hex(dark)):
            for bad in (light, dark):
                if bad and not GT.is_hex(bad):
                    gaps.setdefault(name[len(toks.prefix):], []).append("colour swatches")
        cells = f"<td><code>{html.escape(name)}</code></td><td>{_swatch(light)}</td>"
        if toks.has_dark():
            cells += f"<td>{_swatch(dark) if dark else '<span class=meta>same as light</span>'}</td>"
        rows.append(f"<tr>{cells}<td>{html.escape(v['use'])}</td></tr>")
    head = "<th>Token</th><th>Light</th>" + ("<th>Dark</th>" if toks.has_dark() else "") + "<th>Use</th>"
    note = "" if toks.has_dark() else '<p class="meta">No dark values were found in tokens.md, so only the light theme is drawn.</p>'
    # contrast pairs
    prow = []
    for fg, bg, need, what in G.PAIRS:
        cells = []
        for th in G.themes_for(toks):
            d = G.Draw(toks, th)
            m = d.mark(fg, bg, need, what)
            for g in d.missing:
                gaps.setdefault(g, []).append("contrast table")
            for label, r, n, ok in d.checks:
                if not ok:
                    failures.append(f"contrast table ({th}): {what} is {GT.ratio_text(r)}, needs {n:g}:1")
            cells.append(f"<td>{m}</td>")
        prow.append(f"<tr><td>{html.escape(what)}</td><td>{need:g}:1</td>{''.join(cells)}</tr>")
    chead = "".join(f"<th>{t.title()}</th>" for t in G.themes_for(toks))
    out.append(("colour", "Colour", f"<h2>Colour</h2>{note}<table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table>"
                f"<h3>Contrast (WCAG 2.2 AA)</h3><p class='meta'>4.5:1 for normal text, 3:1 for large text and UI parts. Ratios are rounded down.</p>"
                f"<table><thead><tr><th>Pair</th><th>Needs</th>{chead}</tr></thead><tbody>{''.join(prow)}</tbody></table>"))

    def sample(fn, what):
        return G.panels(toks, fn, gaps, failures, what)

    def type_fn(d):
        out = []
        for role, r in toks.roles.items():
            size_tok = r["size"][len(toks.prefix):] if r["size"].startswith(toks.prefix) else ""
            fam_tok = r["family"][len(toks.prefix):] if r["family"].startswith(toks.prefix) else "font-body"
            wt = r["weight"] if r["weight"].isdigit() else "400"
            if not size_tok:
                d._gap(f"role {role}")
            out.append(f'<div style="font:{wt} {d.size(size_tok) if size_tok else "1rem"} {html.escape(d.raw(fam_tok, "system-ui"))};color:{d.col("color-text")}">{html.escape(role)} \u00b7 Sample text {html.escape(r["size"])}</div>')
        return "".join(out) or '<p class="meta">No type roles found.</p>'

    def space_fn(d):
        rows = [f'<div style="display:flex;align-items:center;gap:8px"><code style="min-width:7rem">{html.escape(n[len(toks.prefix):])}</code>'
                f'<div style="height:12px;width:{d.size(n[len(toks.prefix):], "0")};max-width:100%;background:{d.col("color-primary")}"></div>{html.escape(v["light"])}</div>'
                for n, v in toks.values.items() if n.startswith(toks.prefix + "space-") or n == toks.prefix + "target-min"]
        return "".join(rows)

    def radius_fn(d):
        return '<div class="demo">' + "".join(
            f'<div style="background:{d.col("color-surface")};color:{d.col("color-text")};border:1px solid {d.col("color-border")};width:64px;height:48px;'
            f'border-radius:{d.size(n[len(toks.prefix):], "0")}">{html.escape(n[len(toks.prefix) + 7:])}</div>'
            for n in toks.values if n.startswith(toks.prefix + "radius-")) + "</div>"

    def shadow_fn(d):
        return '<div class="demo">' + "".join(
            f'<div style="background:{d.col("color-surface")};color:{d.col("color-text")};width:80px;height:48px;box-shadow:{d.shadow(n[len(toks.prefix):])}">{html.escape(n[len(toks.prefix) + 7:])}</div>'
            for n in toks.values if n.startswith(toks.prefix + "shadow-")) + "</div>"

    out.append(("type", "Type", "<h2>Type</h2>" + sample(type_fn, "type roles")))
    out.append(("spacing", "Spacing and radius", "<h2>Spacing, radius and shadow</h2>" + sample(space_fn, "spacing") + sample(radius_fn, "radius") + sample(shadow_fn, "shadows")))
    out += G.token_kind_samples(toks, gaps, failures)
    return out


def _component_samples(components_text, toks, gaps, failures):
    """One drawn sample per component section. Returns (html, not_drawn_names, drawn_count)."""
    parts, undrawn, n = [], [], 0
    for num, title, body in G.parse_components(components_text):
        fn = G.DRAWINGS.get(title.strip().lower())
        if not fn:
            undrawn.append(f"{num}. {title}")
            continue
        n += 1
        kind = " (rule section: an annotated sample of what the rules govern)" if title.strip().lower() in G.RULE_SECTIONS else ""
        parts.append(f'<h3 id="component-{num}">{num}. {html.escape(title)}</h3><p class="meta">{html.escape(G.used_for(body))}{kind}</p>'
                     + G.panels(toks, fn, gaps, failures, f"{num}. {title}"))
    return "".join(parts), undrawn, n


def build_drawn(folder: Path) -> tuple:
    """The drawn part of the gallery: (nav links, html). Reads tokens.md and components.md as they are."""
    toks = GT.Tokens(_read(folder, "tokens.md"))
    gaps: dict = {}
    failures: list = []
    samples = _token_samples(toks, gaps, failures)
    comp_html, undrawn, n = _component_samples(_read(folder, "components.md"), toks, gaps, failures)
    top = []
    if not toks.values:
        gaps.setdefault("tokens.md has no token tables", [])
    shown = lambda k: k if k.startswith(("tone edge", "role ", "tokens.md")) else toks.name(k)  # noqa: E731
    gl = "".join(f"<li><code>{html.escape(shown(k))}</code> ({html.escape(', '.join(dict.fromkeys(v))) if v else 'none'})</li>" for k, v in sorted(gaps.items()))
    top.append(f'<h2>Token gaps</h2>' + (f"<p>These tokens are missing or not a plain value. Samples use a neutral fallback and carry a 'token missing' label.</p><ul>{gl}</ul>" if gaps else "<p>No gaps: every token the samples need has a plain value.</p>"))
    if failures:
        top.append("<h2>Contrast failures</h2><ul>" + "".join(f"<li>{html.escape(f)}</li>" for f in failures) + "</ul>")
    else:
        top.append("<h2>Contrast failures</h2><p>None: every drawn pair meets WCAG 2.2 AA.</p>")
    top.append(f"<p class='meta'>Themes drawn: {' and '.join(G.themes_for(toks))}." + ("" if toks.has_dark() else " No dark values were found in tokens.md.") + f" Components drawn: {n}.</p>")
    nd = ("<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in undrawn) + "</ul>") if undrawn else "<p>None: every component section has a drawing.</p>"
    sections = [("gaps", "Gaps", "".join(top))]
    sections += [(i, label, h) for i, label, h in samples]
    sections.append(("drawn-components", "Drawn components", f"<h2>Components</h2>{comp_html}<h3>Not drawn</h3>{nd}"))
    nav = "".join(f'<a href="#{i}">{html.escape(label)}</a>' for i, label, _ in sections)
    body = "".join(f'<section id="{i}">{h}</section>' for i, _, h in sections)
    return nav, body


def build_visuals(folder: Path, title: str = "Design system") -> Path:
    folder = Path(folder)
    drawn_nav, drawn = build_drawn(folder)
    parts, nav = [], []
    for name, label in SECTIONS:
        p = folder / name
        if not p.is_file():
            continue
        sid = label.lower()
        nav.append(f'<a href="#{sid}">{label}</a>')
        parts.append(f'<section id="{sid}"><p class="meta">{html.escape(name)}</p>{md_to_html(p.read_text(encoding="utf-8"))}</section>')
    page = (f'<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)} {html.escape(folder.name)}</title><style>{GALLERY_CSS}</style></head><body>"
            f"<!-- source-digest: {sources_digest(folder)} -->\n<!-- gallery-script: {GALLERY_SCRIPT_VERSION} -->\n"
            f"<nav>{drawn_nav}{''.join(nav)}{B.badge_html()}</nav><main>{drawn}{''.join(parts)}</main></body></html>\n")
    out = folder / "review-visuals" / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8")
    return out


def gallery_state(folder: Path) -> str:
    """'missing', 'source' (the files changed), 'script' (built by an older gallery script) or 'fresh'."""
    p = Path(folder) / "review-visuals" / "index.html"
    if not p.is_file():
        return "missing"
    text = p.read_text(encoding="utf-8")
    m = re.search(r"<!-- source-digest: (\w+) -->", text)
    if not m or m.group(1) != sources_digest(folder):
        return "source"
    s = re.search(r"<!-- gallery-script: (\d+) -->", text)
    return "fresh" if s and int(s.group(1)) >= GALLERY_SCRIPT_VERSION else "script"


_REASONS = {"missing": "no gallery yet", "source": "design files changed", "script": "built by an older gallery script"}


def refresh_draft_gallery(root: Path) -> str:
    """Rebuild next-version's gallery when it is stale (R15.7b). Returns one line, or "" when nothing was done.
    Only next-version is ever written; a numbered version is frozen. Fails open: any error returns ""."""
    try:
        root = Path(root)
        if not D.has_config(root):
            return ""
        folder = ds_dir(root) / DRAFT
        if not (folder / "ux-rules.md").is_file():
            return ""
        state = gallery_state(folder)
        if state not in _REASONS:
            return ""
        build_visuals(folder)
        return (f"luismc-docs: rebuilt the design-system gallery ({DRAFT}/review-visuals/index.html): "
                f"{_REASONS[state]}. Commit it with the next change.")
    except Exception:
        return ""


def missing_proofs(root: Path) -> list:
    """DL422: the `Proof:` lines a feature spec still needs. A spec that cites UX-n or CORE-n must name an
    existing test file on the same line or on a `Proof: UX-n `path`` line (guard E, citation-test.mjs).
    Returns [(spec path, rule ID)], read-only."""
    cite = re.compile(r"\b(?:UX|CORE)-\d+[a-z]?\b")
    path = re.compile(r"`([^`\s]+\.(?:py|ts|tsx|mjs|js|rs|go|sh))`")
    out = []
    for spec in sorted((Path(root) / "docs" / "features").glob("*/spec.md")):
        named, cited = set(), []
        for line in spec.read_text(encoding="utf-8").splitlines():
            ids = cite.findall(line)
            ok = any(re.search(r"test|spec", Path(m).name, re.I) and ((Path(root) / m).exists() or (spec.parent / m).exists())
                     for m in path.findall(line))
            for i in ids:
                if i not in cited:
                    cited.append(i)
                if ok:
                    named.add(i)
        out += [(spec.relative_to(root).as_posix(), i) for i in cited if i not in named]
    return out


def proof_hint(root: Path) -> str:
    """The text `visuals` prints for each rule a spec cites with no proof: the line to add."""
    return os.linesep.join(f"{spec}: cites {rid} with no test. Add this line: Proof: {rid} `<path of the test that proves it>`"
                     for spec, rid in missing_proofs(root))


def visuals_fresh(folder: Path) -> bool:
    return gallery_state(folder) == "fresh"


def on_task_branch(root: Path) -> bool:
    """True when HEAD is a branch other than the default branch (docs.json `default_branch`, else main). No git: False."""
    try:
        cur = D.git(root, "rev-parse", "--abbrev-ref", "HEAD")
    except OSError:
        return False
    name = cur.stdout.strip() if cur.returncode == 0 else ""
    return bool(name) and name != "HEAD" and name != D.load_config(Path(root))["default_branch"]


def gallery_info(root: Path) -> list:
    """Information only: numbered versions whose gallery was built by an older script (frozen, nothing to rebuild),
    and next-version's stale gallery on a task branch (the join rebuilds it)."""
    out = []
    d = ds_dir(root) / DRAFT
    if (d / "ux-rules.md").is_file() and on_task_branch(root) and gallery_state(d) != "fresh":
        out.append("next-version: gallery is stale (information only on a task branch; the join rebuilds it, or run design_system.py visuals)")
    for n in numbers(root):
        if gallery_state(ds_dir(root) / f"v{n}") == "script":
            out.append(f"v{n}: gallery built by an older gallery script (frozen, information only; next-version is rebuilt, not v{n})")
    return out


# ------------------------------------------------------------------ relink (R15.5)
LINK_RE = re.compile(r'(\]\()([^)\s]+)|(<a\b[^>]*?\bhref=")([^"]*)|(`)([^`\s]*/[^`\s]*)(?=`)')


def _mask_links(line: str):
    """(line with every link target replaced by a mark, the targets as [(kind, target)]). Kinds: md, href, tick."""
    found = []

    def sub(m):
        if m.group(1):
            found.append(("md", m.group(2)))
            return m.group(1) + "\0"
        if m.group(3):
            found.append(("href", m.group(4)))
            return m.group(3) + "\0"
        found.append(("tick", m.group(6)))
        return m.group(5) + "\0"

    return LINK_RE.sub(sub, line), found


def _target_exists(root: Path, file_rel: str, kind: str, target: str) -> bool:
    from urllib.parse import unquote
    t = target.split("#", 1)[0].split("?", 1)[0]
    if not t or re.match(r"^(?:[a-z][a-z0-9+.-]*:|//)", t, re.I):
        return True  # an anchor or an outside link: not a file in this repo
    t = unquote(t) if kind != "tick" else t
    if kind == "tick" or t.startswith("/"):
        return (Path(root) / t.lstrip("/")).exists()
    return (Path(root) / Path(file_rel).parent / t).exists()


def link_only_change(root: Path, file_rel: str, old: str, new: str):
    """(ok, problems). ok when every changed line differs only in link targets and each new target exists."""
    a, b = _norm(old.encode()).decode().split("\n"), _norm(new.encode()).decode().split("\n")
    if len(a) != len(b):
        return False, ["the number of lines changed"]
    bad = []
    for i, (x, y) in enumerate(zip(a, b), 1):
        if x == y:
            continue
        mx, tx = _mask_links(x)
        my, ty = _mask_links(y)
        if mx != my or len(tx) != len(ty):
            bad.append(f"line {i} changes more than link targets")
            continue
        for (_k, old_t), (kind, new_t) in zip(tx, ty):
            if old_t != new_t and not _target_exists(Path(root), file_rel, kind, new_t):
                bad.append(f"line {i}: the target {new_t} does not exist")
    return not bad, bad


def _git_text(root: Path, ref: str, rel: str):
    r = D.git(root, "show", f"{ref}:{rel}")
    return r.stdout if r.returncode == 0 else None


def cmd_relink(root: Path, a) -> int:
    name = a.version or ""
    folder = ds_dir(root) / name
    appr = read_approvals(root)
    rec = appr.get("versions", {}).get(name)
    if not NUMBERED.match(name) or not folder.is_dir() or not rec or not rec.get("approved"):
        print(f"refused: {name or 'a version'} is not an approved numbered version", file=sys.stderr)
        return 2
    base = a.base or "HEAD"
    r = D.git(root, "diff", "--no-renames", "--name-status", base, "--", f"{DS_REL}/{name}/")
    if r.returncode != 0:
        print("refused: cannot read the change with git", file=sys.stderr)
        return 2
    files, problems = [], []
    for ln in r.stdout.splitlines():
        st, _, path = ln.partition("\t")
        if path.split("/")[3:4] and path.split("/")[3] in ONE_TIME:
            continue
        if st[:1] != "M":
            problems.append(f"{path}: {st[:1]}: only edits of existing files are link-only")
            continue
        old = _git_text(root, base, path)
        ok, why = link_only_change(root, path, old or "", (root / path).read_text(encoding="utf-8"))
        files.append(path)
        problems += [f"{path}: {w}" for w in why]
    if problems:
        for p in problems:
            print("refused:", p, file=sys.stderr)
        return 2
    if not files:
        print("nothing to relink: no file of " + name + " differs from " + base)
        return 0
    print(f"{'relink' if a.apply else 'would relink'}: {name}: {len(files)} file(s) changed only in link targets, every new target exists")
    for f in files:
        print("  ", f)
    if not a.apply:
        print("dry run: add --apply")
        return 0
    rec["digest"] = tree_digest(folder)
    rec.setdefault("relinked", []).append({"date": today(), "files": [f.split("/", 3)[3] for f in files]})
    write_approvals(root, appr)
    print(f"done: new digest of {name} recorded in approvals.json")
    return 0


def _link_only_on_base(root: Path, base: str, rel: str) -> bool:
    old, p = _git_text(root, base, rel), Path(root) / rel
    return old is not None and p.is_file() and link_only_change(root, rel, old, p.read_text(encoding="utf-8"))[0]


# ------------------------------------------------------------------ checks
def check(root: Path, base: str | None = None) -> list:
    """Warnings about the design-system folder (R15.7). Silent in a repo that has none yet."""
    root = Path(root)
    d = ds_dir(root)
    if not d.is_dir():
        return []
    entries = [p for p in d.iterdir() if p.name != ".gitkeep"]
    if not entries:
        return []
    out = []
    rel = lambda *a: "/".join((DS_REL,) + a)  # noqa: E731
    readme = d / "README.md"
    if not readme.is_file():
        out.append(finding(WARN, "DS1", rel("README.md"), "missing: the README holds what lives here, the order of work and the promotion steps (R15.2)"))
    elif not ORDER_RE.search(readme.read_text(encoding="utf-8")):
        out.append(finding(WARN, "DS1", rel("README.md"), "no 'Order of work' section (R15.2)"))
    nums = numbers(root)
    for p in entries:
        if p.name in ("README.md", "approvals.json"):
            continue
        if not p.is_dir() or not (NUMBERED.match(p.name) or p.name == DRAFT):
            out.append(finding(WARN, "DS3", rel(p.name), "a version folder is v1, v2 ... or next-version; nothing else sits here (R15.1)"))
    for k in range(1, (nums[-1] if nums else 0) + 1):
        if k not in nums and not archived(root, k):
            out.append(finding(WARN, "DS3", rel(f"v{k}"), "versions are numbered v1, v2 ... without a gap; delete an old version only with `retired` in approvals.json (R15.1)"))
    if nums and not (d / DRAFT).is_dir():
        out.append(finding(WARN, "DS3", rel(DRAFT), "missing: every change goes into next-version (R15.3)"))
    appr = read_approvals(root).get("versions", {})
    for name in [f"v{n}" for n in nums] + ([DRAFT] if (d / DRAFT).is_dir() else []):
        folder = d / name
        for f in VERSION_FILES:
            if not (folder / f).is_file():
                out.append(finding(WARN, "DS3", rel(name, f), "missing from the version folder (R15.2)"))
        rules = RULE_ID_RE.findall((folder / "ux-rules.md").read_text(encoding="utf-8")) if (folder / "ux-rules.md").is_file() else []
        for rid in sorted({r for r in rules if rules.count(r) > 1}):
            out.append(finding(WARN, "DS5", rel(name, "ux-rules.md"), f"rule ID {rid} appears twice (R15.2)"))
        if name == DRAFT and (folder / "ux-rules.md").is_file():
            ux = (folder / "ux-rules.md").read_text(encoding="utf-8")
            lost = [c for c in CORE_IDS if not re.search(r"\b%s\b" % c, ux)]
            if lost:
                out.append(finding(WARN, "DS6", rel(name, "ux-rules.md"), "no Core UX Principles section: " + ", ".join(lost) + " missing (R15.12)"))
        if (folder / "ux-rules.md").is_file() and name in (DRAFT, f"v{nums[-1]}" if nums else DRAFT):
            state = gallery_state(folder)
            if name == DRAFT and state != "fresh" and on_task_branch(root):
                pass  # D3: information only on a task branch (gallery_info); the join rebuilds it
            elif state == "source" and NUMBERED.match(name) and appr.get(name, {}).get("relinked"):
                pass  # a relinked version is frozen: its gallery cannot be rebuilt, and only link targets changed (R15.5)
            elif state in ("missing", "source"):
                out.append(finding(WARN, "DS4", rel(name, "review-visuals/index.html"), "missing or older than the version's files: run design_system.py visuals"))
            elif state == "script" and name == DRAFT:  # a numbered version is frozen: older script is information only (gallery_info)
                out.append(finding(WARN, "DS4", rel(name, "review-visuals/index.html"), "built by an older gallery script, run design_system.py visuals"))
        if NUMBERED.match(name):
            rec = appr.get(name)
            if not rec or not rec.get("approved"):
                out.append(finding(WARN, "DS2", rel(name), "numbered version without a recorded owner approval in approvals.json (R15.4)"))
            elif rec.get("digest") and rec["digest"] != tree_digest(folder):
                out.append(finding(WARN, "DS2", rel(name), "edited after its approval; a numbered version is read-only, put the change into next-version (R15.5)"))
    if base and nums:
        r = D.git(root, "diff", "--no-renames", "--name-status", base, "--", *[rel(f"v{n}") + "/" for n in nums])
        if r.returncode == 0:
            for ln in r.stdout.splitlines():
                st, _, path = ln.partition("\t")
                parts = path.split("/")
                if len(parts) > 3 and parts[3] in ONE_TIME and st[:1] == "A":
                    continue
                if st[:1] == "D" and len(parts) > 2 and (m := NUMBERED.match(parts[2])) and archived(root, int(m.group(1))):
                    continue  # a retired or archived version: a delete, not an edit (R2.7)
                if st[:1] == "M" and _link_only_on_base(root, base, path):
                    continue  # a link-only edit after files moved is allowed (R15.5)
                if st[:1] != "A":
                    out.append(finding(WARN, "DS2", path, f"{st[:1]}: this branch changes a numbered version; put the change into next-version (R15.5)"))
    return out


# ------------------------------------------------------------------ styles
STYLE_NAMES = re.compile(r"(^|[-_.])(tokens?|theme|themes|variables|colors?)\.(css|scss|less|json|js|ts|mjs|cjs)$|^tailwind\.config\.\w+$|^theme\.\w+$", re.I)
SKIP_DIRS = {".git", "node_modules", "dist", "build", ".next", "coverage", "vendor", "docs", ".venv", "__pycache__"}
CSS_VAR_RE = re.compile(r"(--[\w-]+)\s*:\s*([^;}\n]+)")
MAX_STYLE_BYTES = 200_000


def find_styles(root: Path, limit: int = 40) -> list:
    """Candidate style files and the CSS custom properties in them. Read-only; the design-system folder is skipped."""
    root = Path(root)
    found = []
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            p = Path(dirpath) / f
            is_css = f.endswith((".css", ".scss", ".less"))
            if not (STYLE_NAMES.search(f) or is_css):
                continue
            try:
                if p.stat().st_size > MAX_STYLE_BYTES:
                    continue
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            props = [(n, v.strip()) for n, v in CSS_VAR_RE.findall(text)] if is_css else []
            if STYLE_NAMES.search(f) or props:
                found.append({"path": p.relative_to(root).as_posix(), "properties": [{"name": n, "value": v} for n, v in props[:60]]})
            if len(found) >= limit:
                return found
    return found


def cmd_styles(root: Path, as_json: bool) -> int:
    res = find_styles(root)
    if as_json:
        print(json.dumps(res, indent=2))
        return 0
    if not res:
        print("no style files found: keep the starter token values")
        return 0
    for f in res:
        print(f["path"])
        for p in f["properties"]:
            print(f"    {p['name']}: {p['value']}")
    print(f"styles: {len(res)} file(s); read-only, nothing was changed")
    return 0


# ------------------------------------------------------------------ commands
def cmd_init(root: Path, apply: bool) -> int:
    created, skipped = [], []
    for src in sorted(TEMPLATES.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(TEMPLATES)
        if rel.parts[0] in ("guards", "components", "lifecycle", "parts"):
            continue
        dest = ds_dir(root) / rel
        if dest.exists():
            skipped.append(dest.relative_to(root).as_posix())
            continue
        created.append(dest.relative_to(root).as_posix())
        if apply:
            dest.parent.mkdir(parents=True, exist_ok=True)
            text = src.read_text(encoding="utf-8").replace("{{DATE}}", today())
            dest.write_text(text, encoding="utf-8")
    if apply:
        draft = ds_dir(root) / DRAFT
        if (draft / "ux-rules.md").is_file():
            build_visuals(draft)
        gk = ds_dir(root) / ".gitkeep"
        if gk.exists():
            gk.unlink()
    print(("created" if apply else "would create") + f" {len(created)} file(s), kept {len(skipped)} existing")
    for c in created:
        print("  +", c)
    if not apply:
        print("dry run: add --apply")
    return 0


def cmd_status(root: Path) -> int:
    e = enforced(root)
    print(f"design system: {DS_REL}")
    print(f"apps follow:   {e or '(none yet)'}")
    appr = read_approvals(root).get("versions", {})
    for n in numbers(root):
        rec = appr.get(f"v{n}", {})
        a = rec.get("approved") or {}
        im = rec.get("implementation")
        print(f"  v{n}: approved {a.get('date', 'NOT RECORDED')} by {a.get('by', '?')}; implementation "
              + (f"approved {im['date']}" if im else "not approved yet"))
    print(f"  {DRAFT}: " + ("present" if (ds_dir(root) / DRAFT).is_dir() else "missing"))
    res = check(root)
    for x in res:
        print(f"  {x['severity'].upper()} {x['code']} {x['path']}: {x['message']}")
    for line in gallery_info(root):
        print(f"  INFO {line}")
    return 0


def _replace_status(readme: Path, block: str) -> None:
    text = readme.read_text(encoding="utf-8")
    new = f"<!-- status:start -->\n{block}\n<!-- status:end -->"
    readme.write_text(STATUS_RE.sub(lambda _m: new, text) if STATUS_RE.search(text) else new + "\n\n" + text, encoding="utf-8")


def _move(root: Path, src: Path, dest: Path) -> None:
    r = D.git(root, "mv", str(src), str(dest))
    if r.returncode != 0:
        shutil.move(str(src), str(dest))


def _valid_date(s) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s or ""):
        return False
    try:
        dt.date.fromisoformat(s)
    except ValueError:
        return False
    return True


def cmd_promote(root: Path, a) -> int:
    d = ds_dir(root)
    draft = d / DRAFT
    problems = []
    if not draft.is_dir():
        problems.append("next-version/ does not exist")
    if not (a.approved_by or "").strip() or not (a.evidence or "").strip() or not _valid_date(a.approved_on):
        problems.append("a promotion needs the recorded owner approval: --approved-by, --approved-on YYYY-MM-DD and --evidence (where it was given)")
    if draft.is_dir():
        for f in VERSION_FILES[:-1]:
            if not (draft / f).is_file():
                problems.append(f"next-version/{f} is missing")
        ch = draft / "CHANGES.md"
        if not ch.is_file() or not ENTRY_RE.search(ch.read_text(encoding="utf-8")):
            problems.append("next-version/CHANGES.md has no entry ('- C1: ...'): nothing to promote")
    if problems:
        for p in problems:
            print("refused:", p, file=sys.stderr)
        return 2
    n = (numbers(root) or [0])[-1] + 1
    name = f"v{n}"
    print(f"{'promote' if a.apply else 'would promote'}: next-version -> {name} (approved by {a.approved_by} on {a.approved_on}: {a.evidence}); "
          f"older versions stay read-only; next-version is recreated as a copy of {name}")
    if not a.apply:
        print("dry run: add --apply")
        return 0
    _move(root, draft, d / name)
    folder = d / name
    _replace_status(folder / "README.md", f"**Status:** approved. Approved by {a.approved_by} on {a.approved_on}: {a.evidence}.")
    build_visuals(folder)
    appr = read_approvals(root)
    appr.setdefault("versions", {})[name] = {
        "approved": {"by": a.approved_by, "date": a.approved_on, "evidence": a.evidence},
        "implementation": None,
        "digest": tree_digest(folder),
    }
    write_approvals(root, appr)
    shutil.copytree(folder, draft, ignore=shutil.ignore_patterns(*ONE_TIME))
    _set_writable(draft, True)
    _replace_status(draft / "README.md", f"**Status:** draft. Not approved. Created on {today()} as a full copy of `{name}`; the apps follow `{name}` until the owner approves this draft.")
    (draft / "CHANGES.md").write_text(CHANGES_HEAD.format(name=name), encoding="utf-8")
    build_visuals(draft)
    _set_writable(folder, False)
    print(f"done: {name} approved and read-only; next-version recreated. Next: an audit of what each app must change, then the owner approves the implementation (approve-implementation).")
    return 0


def cmd_approve_impl(root: Path, a) -> int:
    appr = read_approvals(root)
    rec = appr.get("versions", {}).get(a.version)
    if not rec or not rec.get("approved"):
        print(f"refused: {a.version} has no recorded approval", file=sys.stderr)
        return 2
    as_live = bool(getattr(a, "as_live", False))
    on = a.approved_on or (today() if as_live else None)
    if not (a.evidence or "").strip() or not _valid_date(on):
        print("refused: --approved-on YYYY-MM-DD and --evidence are required" + (" (--as-live defaults the date to today)" if as_live else ""), file=sys.stderr)
        return 2
    entry = {"date": on, "evidence": a.evidence}
    if as_live:
        entry["as_live"] = True
    what = "implementation of %s is live as-is, approved by the owner" % a.version if as_live else "implementation of %s approved" % a.version
    print(f"{'recorded' if a.apply else 'would record'}: {what} on {on}: {a.evidence}")
    if a.apply:
        rec["implementation"] = entry
        write_approvals(root, appr)
    else:
        print("dry run: add --apply")
    return 0


# ------------------------------------------------------------------ verify (blocking checks, R15.25)
def release_context(root: Path) -> bool:
    """True on a release branch (release*, or DESIGN_GATE=release), where a stale gallery fails.
    The ready PR to the default branch is told with --release or DESIGN_GATE=release."""
    if os.environ.get("DESIGN_GATE", "").strip().lower() == "release":
        return True
    try:
        cur = D.git(root, "symbolic-ref", "--short", "-q", "HEAD")
    except OSError:
        return False
    name = cur.stdout.strip() if cur.returncode == 0 else ""
    return name == D.load_config(Path(root))["default_branch"] or name.startswith(("release/", "release-", "release"))


def gallery_stamp_problem(root: Path, folder: Path) -> str | None:
    """None when the gallery's `<!-- source-digest: X -->` stamp equals the fresh digest, else why not.
    A project that builds the gallery with its own generator names a command in docs.json
    (`design_gallery_digest_command`) that prints the digest the gallery must carry; it replaces the default one."""
    p = folder / "review-visuals" / "index.html"
    if not p.is_file():
        return "no gallery"
    m = re.search(r"<!-- source-digest: (\w+) -->", p.read_text(encoding="utf-8"))
    if not m:
        return "the gallery carries no source-digest stamp"
    want = sources_digest(folder)
    cmd = D.load_config(Path(root)).get("design_gallery_digest_command")
    if cmd:
        r = subprocess.run(cmd, shell=True, cwd=str(folder), capture_output=True, text=True)
        want = r.stdout.strip().split()[0] if r.returncode == 0 and r.stdout.strip() else None
        if want is None:
            return f"design_gallery_digest_command failed: {cmd}"
    return None if m.group(1) == want else "the gallery is older than the version's files"


def verify(root: Path, release: bool = False) -> list:
    """Blocking problems (errors) and warnings. Silent in a repo with no design system."""
    root = Path(root)
    d = ds_dir(root)
    out = []
    if not d.is_dir():
        return out
    nums = numbers(root)
    appr = read_approvals(root).get("versions", {})
    for n in nums:
        name = f"v{n}"
        rec = appr.get(name) or {}
        ap_ = rec.get("approved") or {}
        missing = [k for k in ("by", "date", "evidence") if not str(ap_.get(k) or "").strip()]
        if not rec.get("digest"):
            missing.append("digest")
        if missing:
            out.append(finding(ERR, "DS7", f"{DS_REL}/approvals.json", f"{name}: no complete owner approval record (missing: {', '.join(missing)}). Fix: design_system.py promote --approved-by WHO --approved-on DATE --evidence TEXT --apply"))
    if nums:
        top = f"v{nums[-1]}"
        imp = (appr.get(top) or {}).get("implementation")
        if not imp or not str(imp.get("evidence") or "").strip() or not str(imp.get("date") or "").strip():
            out.append(finding(ERR, "DS8", f"{DS_REL}/approvals.json", f"{top}: the enforced version has no implementation approval. Fix: design_system.py approve-implementation {top} --approved-on DATE --evidence TEXT --apply (already live as-is: design_system.py approve-implementation {top} --as-live --evidence TEXT --apply)"))
    release = release or release_context(root)
    for name in [DRAFT] + ([f"v{nums[-1]}"] if nums else []):
        folder = d / name
        if not (folder / "ux-rules.md").is_file():
            continue
        why = gallery_stamp_problem(root, folder)
        if why and not (NUMBERED.match(name) and (appr.get(name) or {}).get("relinked")):
            out.append(finding(ERR if release else WARN, "DS9", f"{DS_REL}/{name}/review-visuals/index.html",
                               f"{why}. Fix: design_system.py visuals (or your own generator, which writes the same stamp)" + ("" if release else " (warning on a task branch; the join rebuilds it)")))
    return out


def cmd_verify(root: Path, a) -> int:
    res = verify(root, bool(getattr(a, "release", False)))
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        for x in res:
            print(f"{x['severity'].upper():7} {x['code']} {x['path']}: {x['message']}")
        print(f"design_system verify: {len(res)} finding(s)")
    return 1 if any(x["severity"] == ERR for x in res) else 0


def cmd_guards(root: Path, a) -> int:
    stack = a.stack or "typescript-vitest"
    if stack not in GUARD_STACKS:
        print(f"guards: no guard templates for stack {stack} (choose from {', '.join(GUARD_STACKS)})", file=sys.stderr)
        return 2
    src = TEMPLATES / "guards" / GUARD_STACKS[stack]
    dest = root / (a.dest or "scripts/design")
    n = 0
    for f in sorted(src.rglob("*")):
        if not f.is_file():
            continue
        target = dest / f.relative_to(src)
        if target.exists():
            print("  kept   ", target.relative_to(root).as_posix())
            continue
        n += 1
        print(("  write  " if a.apply else "  would  "), target.relative_to(root).as_posix())
        if a.apply:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, target)
    if not a.apply:
        print("dry run: add --apply")
    return 0


def component_names(only: str | None) -> list:
    """The chosen component names, in the catalogue order; all of them when `only` is empty."""
    if not only:
        return list(COMPONENTS)
    asked = [x.strip() for x in only.split(",") if x.strip()]
    unknown = [x for x in asked if x not in COMPONENTS]
    if unknown:
        raise ValueError(f"unknown component(s): {', '.join(unknown)} (choose from {', '.join(COMPONENTS)})")
    return [n for n in COMPONENTS if n in asked]


def components_insert(text: str, name: str, block: str, source: str):
    """`text` (components.md) with the component's section added under the next number, before
    "How to add a component" when it is there. Returns (text, number), number None when the section
    is already there (marked). Pure."""
    mark = COMPONENT_MARK.format(name=name)
    if mark in text:
        return text, None
    n = max((int(x) for x in SECTION_NUM_RE.findall(text)), default=0) + 1
    section = mark + "\n" + block.replace("{{N}}", str(n)).replace("{{SOURCE}}", source).strip() + "\n"
    m = ADD_HEAD_RE.search(text)
    if m:
        head = text[: m.start()].rstrip("\n")
        return head + "\n\n" + section + "\n" + text[m.start():], n
    return text.rstrip("\n") + "\n\n" + section, n


def component_words(block: str) -> list:
    """The quoted words of a component spec block's "Words (content.md)" paragraph, in order. Pure."""
    m = WORDS_PARA_RE.search(block)
    return QUOTED_RE.findall(m.group(1)) if m else []


def content_words_add(text: str, title: str, words: list):
    """`text` (content.md) with each word not yet in a table of the file added as a row of the
    "Component words" table (made at the end when it is not there). Returns (text, added words). Pure."""
    have = {w.strip() for w in TABLE_WORD_RE.findall(text)}
    new = []
    for w in words:
        if w not in have and w not in new:
            new.append(w)
    if not new:
        return text, []
    rows = "".join(f"| {w} | {title} |\n" for w in new)
    m = re.search(r"^" + re.escape(WORDS_HEAD) + r"\s*$", text, re.M)
    if not m:
        return text.rstrip("\n") + "\n\n" + WORDS_HEAD + "\n\n" + WORDS_INTRO + rows, new
    nxt = re.search(r"^#{1,2}\s", text[m.end():], re.M)
    end = m.end() + nxt.start() if nxt else len(text)
    section = text[:end].rstrip("\n") + "\n" + rows
    rest = text[end:]
    return section + ("\n" + rest if rest else ""), new


def changes_add(text: str, line: str) -> str:
    """CHANGES.md with `- C<next>: line` appended. Pure."""
    n = max((int(x) for x in CHANGE_NUM_RE.findall(text)), default=0) + 1
    return text.rstrip("\n") + f"\n- C{n}: {line}\n"


def cmd_components(root: Path, a) -> int:
    try:
        names = component_names(a.only)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    stack = a.stack or "react-typescript"
    if stack not in COMPONENT_STACKS:
        print(f"components: no templates for stack {stack} (choose from {', '.join(COMPONENT_STACKS)})", file=sys.stderr)
        return 2
    src = TEMPLATES / "components" / COMPONENT_STACKS[stack]
    dest_rel = (a.dest or COMPONENT_DEST).strip("/")
    dest = root / dest_rel
    files = list(COMPONENT_SHARED) + [f for n in names for f in COMPONENTS[n][1]]
    for f in files:
        target = dest / f
        if target.exists():
            print("  kept   ", target.relative_to(root).as_posix())
            continue
        print(("  write  " if a.apply else "  would  "), target.relative_to(root).as_posix())
        if a.apply:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / f, target)
    draft = ds_dir(root) / DRAFT
    spec = draft / "components.md"
    if not spec.is_file():
        print(f"  skip    spec sections: no {DS_REL}/{DRAFT}/components.md (run init first)")
    else:
        text = spec.read_text(encoding="utf-8")
        added = []
        for n in names:
            block = (src / "spec" / f"{n}.md").read_text(encoding="utf-8")
            text, num = components_insert(text, n, block, dest_rel)
            if num is None:
                print(f"  kept    {spec.relative_to(root).as_posix()}: {COMPONENTS[n][0]} section is there")
                continue
            added.append(n)
            print(("  write  " if a.apply else "  would  ") + f" {spec.relative_to(root).as_posix()}: section {num}. {COMPONENTS[n][0]}")
        content = draft / "content.md"
        wtext = content.read_text(encoding="utf-8") if content.is_file() else ""
        new_words = []
        for n in names:
            block = (src / "spec" / f"{n}.md").read_text(encoding="utf-8")
            wtext, got = content_words_add(wtext, COMPONENTS[n][0], component_words(block))
            new_words += got
        rel_content = content.relative_to(root).as_posix()
        if new_words:
            print(("  write  " if a.apply else "  would  ") + f" {rel_content}: {len(new_words)} component words")
            if a.apply:
                content.write_text(wtext, encoding="utf-8", newline="\n")
        else:
            print(f"  kept    {rel_content}: every component word is there")
        if added and a.apply:
            spec.write_text(text, encoding="utf-8", newline="\n")
            changes = draft / "CHANGES.md"
            ctext = changes.read_text(encoding="utf-8") if changes.is_file() else ""
            words = ", ".join(COMPONENTS[n][0] for n in added)
            changes.write_text(changes_add(ctext, f"Added {words} from the luismc-docs component templates "
                                                  f"(components.md, content.md; design_system.py components)."),
                               encoding="utf-8", newline="\n")
            build_visuals(draft)
        elif new_words and a.apply:
            changes = draft / "CHANGES.md"
            ctext = changes.read_text(encoding="utf-8") if changes.is_file() else ""
            changes.write_text(changes_add(ctext, "Added the shared component words to the Component words table "
                                                  "(content.md; design_system.py components)."),
                               encoding="utf-8", newline="\n")
    if not a.apply:
        print("dry run: add --apply")
    else:
        print(f"next: include {dest_rel}/picker-base.css and each component's CSS in the shared UI stylesheet; "
              "the tests need vitest, jsdom, react and react-dom")
    return 0


BRIEF_START = "<!-- design-system-checklist:start -->"
BRIEF_END = "<!-- design-system-checklist:end -->"
BRIEF_FILES = ("AGENTS.md", ".github/pull_request_template.md")
BRIEF_BLOCK_RE = re.compile(re.escape(BRIEF_START) + r".*?" + re.escape(BRIEF_END), re.S)


def brief_block() -> str:
    """The marked checklist block: the template without its leading instruction comment."""
    body = (PLUGIN / "templates" / "ui-brief-checklist.md").read_text(encoding="utf-8")
    body = re.sub(r"\A\s*<!--.*?-->\s*", "", body, count=1, flags=re.S).strip()
    return BRIEF_START + "\n" + body + "\n" + BRIEF_END


def brief_update(text: str, block: str) -> str:
    """`text` with the marked block written (appended when absent) or refreshed (replaced in place). Pure."""
    if BRIEF_BLOCK_RE.search(text):
        return BRIEF_BLOCK_RE.sub(lambda _m: block, text, count=1)
    if not text:
        return block + "\n"
    return text.rstrip("\n") + "\n\n" + block + "\n"


def cmd_brief(root: Path, apply: bool) -> int:
    block = brief_block()
    for rel in BRIEF_FILES:
        path = root / rel
        old = path.read_text(encoding="utf-8") if path.is_file() else ""
        new = brief_update(old, block)
        if new == old:
            print("  ok     ", rel, "(checklist is current)")
            continue
        verb = "refresh" if BRIEF_START in old else "write"
        print(("  " + verb + "  ") if apply else ("  would " + verb + " "), rel)
        if apply:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(new, encoding="utf-8", newline="\n")
    if not apply:
        print("dry run: add --apply")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["init", "status", "check", "visuals", "promote", "approve-implementation", "guards", "styles", "brief", "relink", "components", "verify"])
    ap.add_argument("version", nargs="?")
    ap.add_argument("--root", default=None)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--approved-by")
    ap.add_argument("--approved-on")
    ap.add_argument("--evidence")
    ap.add_argument("--as-live", dest="as_live", action="store_true", help="approve-implementation: the version is already live as-is")
    ap.add_argument("--release", action="store_true", help="verify: treat as a release branch or the ready PR (a stale gallery fails)")
    ap.add_argument("--stack", default=None, choices=sorted(set(GUARD_STACKS) | set(COMPONENT_STACKS)),
                    help="guards: default typescript-vitest; components: default react-typescript")
    ap.add_argument("--dest", default=None, help="guards: default scripts/design; components: default src/ui/pickers")
    ap.add_argument("--only", default=None, help="components: comma-separated date-picker,time-picker,number-keypad (default all)")
    ap.add_argument("--base", default=None)
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" in argv:  # a package-manager script passes a lone -- through: drop it
        argv.remove("--")
    a = ap.parse_args(argv)
    root = D.repo_root(a.root)
    if a.command == "init":
        return cmd_init(root, a.apply)
    if a.command == "status":
        return cmd_status(root)
    if a.command == "brief":
        return cmd_brief(root, a.apply)
    if a.command == "components":
        return cmd_components(root, a)
    if a.command == "verify":
        return cmd_verify(root, a)
    if a.command == "styles":
        return cmd_styles(root, a.json)
    if a.command == "check":
        res = check(root, a.base)
        if a.json:
            print(json.dumps(res, indent=2))
        else:
            for x in res:
                print(f"{x['severity'].upper():7} {x['code']} {x['path']}: {x['message']}")
            print(f"design_system: {len(res)} finding(s)")
        return 1 if any(x["severity"] == ERR for x in res) else 0
    if a.command == "visuals":
        # DL437: the gallery is built for the draft, so with no --version use next-version when it exists
        v = a.version or (DRAFT if (ds_dir(root) / DRAFT).is_dir() else enforced(root))
        if not v or not (ds_dir(root) / v).is_dir():
            print("no such version folder", file=sys.stderr)
            return 2
        if NUMBERED.match(v):
            print("refused: a numbered version is read-only; rebuild next-version", file=sys.stderr)
            return 2
        print(build_visuals(ds_dir(root) / v).relative_to(root).as_posix())
        hint = proof_hint(root)  # DL422
        if hint:
            print(hint)
        return 0
    if a.command == "promote":
        return cmd_promote(root, a)
    if a.command == "relink":
        return cmd_relink(root, a)
    if a.command == "approve-implementation":
        a.version = a.version or ""
        return cmd_approve_impl(root, a)
    return cmd_guards(root, a)


if __name__ == "__main__":
    sys.exit(main())
