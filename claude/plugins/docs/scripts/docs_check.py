#!/usr/bin/env python3
"""docs_check: the docs gate (D6 map plus executable checks, DOCSPEC section 8).

  docs_check.py [check] [--base REF] [--ready] [--strict] [--json] [--no-reference] [--full] [--root R]
  docs_check.py map --base REF       code changed without docs (the Stop-hook and gate check)
  docs_check.py drift                doc versus code freshness report (warnings only)

Checks (each finding has a code):
  L1  layout: docs/docs.json, docs/README.md, AGENTS.md, the five overview pages
  F1  feature spec front matter: required keys, status, type, semver, id = folder name,
      apps and topics from docs.json
  K1  every relative link and #anchor resolves; K2 every image has alt text
  S1  every `Source:` path exists; S2 every test path in a "How it is proven" table exists
  V1  a binding doc's front matter version equals the top row of its Versions table
  G1  generated files are fresh (features/index.md, decisions.md, docs-map.json, llms.txt)
  G2  generated reference (docs.json "generated_reference") equals the committed copy
  M1  code mapped to a doc changed on this branch but no doc, change note or `Docs: none` did
  W1  the branch adds files under docs/work/ (branch-only, D9). It runs only at the ready-PR gate (R10.2):
      with --ready, with DOCS_GATE=ready, or in a GitHub pull_request run whose PR is not a draft
  R1  a project that uses delivery (`.delivery/`) cites a removed delivery rule ID (DL-50, DL-51, DL-77, DL-78,
      DL-79, DL-90, DL-91): an error that names the ID and says to delete the citation; the fix is in
      docs/guides/removed-delivery-ids.md
  U1  rule-like text in a feature's screens section without a design-system citation (D10);
      a WARNING for now, it becomes an error later (owner decision); put <!-- ux-ok --> on the line to allow it
  T1  last_verified missing or older than stale_days (warning); T2 code newer than doc (warning)
  D1  diagram: a feature spec with no Mermaid block and no image (warning)
  DS1-DS6  design system (R15.7, warnings): README without an order of work (DS1); a numbered version edited after
      approval or without a recorded approval (DS2); layout and missing files (DS3); stale gallery (DS4); duplicate rule IDs (DS5); no Core UX Principles CORE-1 to CORE-7 in next-version/ux-rules.md (DS6)

Output (DL623): findings are grouped by severity and code. The text output shows the first 5 of each group and a count;
the full list goes to docs/_site/check-report.txt (git-ignored). --full prints every line. --json is always complete.

  Q1  a requirement (`**R5.1** —`) that no test names: not in a row of "How it is proven" with an existing test path, and
      not written in a test file that the doc's proof table or its `code:` globs name (DL624, warning)
  B1-B4  context budget (DL624, warnings): CLAUDE.md or AGENTS.md lines (B1), SKILL.md lines (B2), the skill descriptions
      of one plugin added up (B3), the text CLAUDE.md and AGENTS.md load with their `@` imports (B4). Limits: docs.json `context_budget`
  A1  a change note with `change: major` and no owner approval record: `approved_by`, `approved_on`, `evidence` (DL624).
      A warning; docs.json `"owner_approval": "error"` makes it an error

Exit 0 when no errors (warnings allowed unless --strict), 1 on errors, 2 on a usage problem.
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
from urllib.parse import unquote
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs_lib as D  # noqa: E402
import docs_index as I  # noqa: E402
import design_system as DS  # noqa: E402
import docs_budget as BG  # noqa: E402
import docs_reqs as RQ  # noqa: E402

ERR, WARN = "error", "warning"
UX_RULE = re.compile(r"\b(must|must not|never|always|should|shall)\b", re.I)
UI_TERM = re.compile(r"\b(button|screen|menu|field|dialog|modal|colou?r|font|icon|tab|toolbar|layout|input|link|label|tooltip|spacing|padding|grid|card)s?\b", re.I)
DS_CITE = re.compile(r"(design[- ]system|\bcomponents?\s+\d+|\brules?\s+\d+|\bDS[-\s]?\d+|\bpatterns?\s+\d+|\btokens?\s+\d+)", re.I)
DOCS_NONE = re.compile(r"^\s*Docs:\s*none\b", re.I | re.M)


class Finding(dict):
    pass


def f(sev, code, path, msg):
    return Finding(severity=sev, code=code, path=path, message=msg)


# -------------------------------------------------------------- the checks
def check_layout(root: Path, cfg: dict) -> list[Finding]:
    out = []
    if not D.has_config(root):
        out.append(f(ERR, "L1", D.CONFIG_REL, "missing: run docs_setup.py init --apply"))
    if not (root / "docs/README.md").is_file():
        out.append(f(ERR, "L1", "docs/README.md", "missing"))
    if not (root / "AGENTS.md").is_file():
        out.append(f(ERR, "L1", "AGENTS.md", "missing (standing agent rules)"))
    for n in ("README.md", "apps.md", "system.md", "glossary.md", "quality.md"):
        if not (root / "docs/overview" / n).is_file():
            out.append(f(ERR, "L1", f"docs/overview/{n}", "missing overview page (D3)"))
    out += check_apps_page(root, cfg)
    out += check_docspec_version(root, cfg)
    return out


def check_apps_page(root: Path, cfg: dict) -> list[Finding]:
    """R3.2: each value of `apps` in docs/docs.json is a heading in docs/overview/apps.md (a warning)."""
    page = root / "docs/overview/apps.md"
    apps = cfg.get("apps") if isinstance(cfg, dict) else None
    if not page.is_file() or not isinstance(apps, list):
        return []
    heads = {ln.lstrip("#").strip().strip("`") for ln in D.read(page).splitlines() if ln.startswith("#")}
    return [f(WARN, "L1", "docs/overview/apps.md", f"app `{a}` of docs/docs.json has no heading here (R3.2)")
            for a in apps if isinstance(a, str) and a not in heads]


def _major_minor(v):
    m = re.match(r"\s*(\d+)\.(\d+)", str(v or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


def check_docspec_version(root: Path, cfg: dict, shipped: Path | None = None) -> list[Finding]:
    """R14.2: warn when `docspec` in docs/docs.json is missing, or older in major.minor than the shipped DOCSPEC."""
    if not D.has_config(root):
        return []
    version = D.shipped_docspec_version(shipped or D.SHIPPED_DOCSPEC)
    have = _major_minor(version)
    if not have:
        return []
    try:
        raw = json.loads(D.read(root / D.CONFIG_REL))
    except ValueError:
        return []
    want = raw.get("docspec") if isinstance(raw, dict) else None
    if not want:
        return [f(WARN, "L1", D.CONFIG_REL, f"no `docspec` key: record the DOCSPEC version this project follows (R14.2, {version})")]
    got = _major_minor(want)
    if got is None or got < have:
        return [f(WARN, "L1", D.CONFIG_REL, f"`docspec` is {want}, older than the shipped DOCSPEC {version} (R14.2)")]
    return []


def check_requirement_tests(root: Path) -> list[Finding]:
    """Q1: a requirement no test names (a warning)."""
    out = []
    cov = RQ.Coverage(root)
    for p in D.lasting_docs(root):
        rel = D.posix(p.relative_to(root))
        if D.is_generated(rel) or D.is_history(rel) or rel.endswith("/README.md") or "/design-system/" in rel:
            continue
        text = D.read(p)
        if "**R" not in text:
            continue
        for d in cov.unnamed(rel, text):
            out.append(f(WARN, "Q1", f"{rel}:{d['line']}", f"{d['id']} has no test that names it (add it to a test, or to a row of \"How it is proven\")"))
    return out


def check_design_system(root: Path, base: str | None) -> list[Finding]:
    return [Finding(x) for x in DS.check(root, base)]


def check_features(root: Path, cfg: dict) -> list[Finding]:
    out = []
    for fd in D.feature_dirs(root):
        rel = D.posix((fd / "spec.md").relative_to(root))
        if not (fd / "spec.md").is_file():
            out.append(f(ERR, "F1", D.posix(fd.relative_to(root)), "feature folder has no spec.md"))
            continue
        text = D.read(fd / "spec.md")
        fm, body, ok = D.parse_front_matter(text)
        if not ok:
            out.append(f(ERR, "F1", rel, "no front matter"))
            continue
        for k in D.FRONT_REQUIRED:
            if k not in fm:
                out.append(f(ERR, "F1", rel, f"front matter lacks `{k}`"))
        if fm.get("id") and fm.get("id") != fd.name:
            out.append(f(ERR, "F1", rel, f"id `{fm.get('id')}` must equal the folder name `{fd.name}`"))
        if fm.get("status") and fm["status"] not in D.STATUSES:
            out.append(f(ERR, "F1", rel, f"status `{fm['status']}` is not one of {', '.join(D.STATUSES)}"))
        if fm.get("type") and fm["type"] not in D.TYPES:
            out.append(f(ERR, "F1", rel, f"type `{fm['type']}` is not one of {', '.join(D.TYPES)}"))
        if fm.get("version") and not D.SEMVER.match(str(fm["version"])):
            out.append(f(ERR, "F1", rel, f"version `{fm['version']}` is not x.y.z"))
        for key, allowed in (("apps", cfg.get("apps")), ("topics", cfg.get("topics"))):
            vals = fm.get(key)
            if vals is not None and not isinstance(vals, list):
                out.append(f(ERR, "F1", rel, f"`{key}` must be a list"))
            elif allowed and isinstance(vals, list):
                for v in vals:
                    if v not in allowed:
                        out.append(f(ERR, "F1", rel, f"{key[:-1]} `{v}` is not in docs.json {key}"))
        if "```mermaid" not in body and not D.IMG_RE.search(body):
            out.append(f(WARN, "D1", rel, "no diagram (Mermaid) and no image"))
        out += check_ux(rel, body)
    return out


def check_ux(rel: str, body: str) -> list[Finding]:
    out = []
    for lvl, title, text in D.sections(body):
        if not re.search(r"\b(screens?|states|ux)\b", title, re.I):
            continue
        in_code = False
        for line in text.split("\n"):
            if line.lstrip().startswith("```"):
                in_code = not in_code
            if in_code or "ux-ok" in line or line.lstrip().startswith(("|", "!", "#")):
                continue
            if UX_RULE.search(line) and UI_TERM.search(line) and not DS_CITE.search(line):
                out.append(f(WARN, "U1", rel, f"rule-like UX text without a design-system citation: {line.strip()[:90]!r}"))
    return out


def check_links(root: Path) -> list[Finding]:
    out = []
    cache: dict[str, set[str]] = {}
    for p in D.lasting_docs(root):
        rel = D.posix(p.relative_to(root))
        text = D.read(p)
        clean = D.strip_code(D.parse_front_matter(text)[1] if text.startswith("---") else text)
        src_dir = os.path.dirname(rel)
        for m in D.IMG_RE.finditer(clean):
            if not m.group(1).strip():
                out.append(f(ERR, "K2", rel, f"image {m.group(2)} has no alt text"))
        targets = [m.group(1) for m in D.LINK_RE.finditer(clean)] + [m.group(2) for m in D.IMG_RE.finditer(clean)]
        for t in targets:
            if D.is_external(t) and not t.startswith("#"):
                continue
            path, frag = D.split_target(t)
            path, frag = unquote(path), unquote(frag)
            if not path:
                target_rel = rel
            else:
                target_rel = os.path.normpath(os.path.join(src_dir, path)).replace("\\", "/")
            tf = root / target_rel
            if not tf.exists():
                out.append(f(ERR, "K1", rel, f"broken link: {t}"))
                continue
            if frag.startswith("#") and len(frag) > 1 and target_rel.endswith(".md") and tf.is_file():
                if target_rel not in cache:
                    cache[target_rel] = D.anchors(D.read(tf))
                if frag[1:].lower() not in cache[target_rel]:
                    out.append(f(ERR, "K1", rel, f"broken anchor: {t}"))
    return out


def check_sources(root: Path) -> list[Finding]:
    out = []
    for p in D.lasting_docs(root):
        rel = D.posix(p.relative_to(root))
        text = D.read(p)
        fence = False
        for line in text.split("\n"):
            if line.lstrip().startswith(("```", "~~~")):
                fence = not fence
                continue
            if fence:
                continue
            m = re.match(r"^\s*(?:[-*]\s+)?Source:\s*(.+?)\s*$", line)
            if m:
                for tok in re.split(r"[,;]\s*", m.group(1)):
                    tok = tok.strip().strip("`").split(" ")[0].strip("`")
                    if not tok or tok.startswith("<") or "path/to" in tok:
                        continue
                    if ("/" in tok or "." in tok) and not (root / tok).exists():
                        out.append(f(ERR, "S1", rel, f"Source: path does not exist: {tok}"))
        # section "How it is proven": table rows R-ID | test path
        for lvl, title, sec in D.sections(text):
            if re.search(r"how it is proven", title, re.I):
                for line in sec.split("\n"):
                    cells = [c.strip() for c in line.strip().strip("|").split("|")]
                    if len(cells) >= 2 and re.match(r"^R\d+\.\d+", cells[0]):
                        for tok in re.findall(r"`([^`]+)`", cells[1]):
                            tpath = tok.split("::")[0].split(" ")[0]
                            if "path/to" in tpath or not ("/" in tpath or "." in tpath):
                                continue
                            if not (root / tpath).exists():
                                out.append(f(ERR, "S2", rel, f"{cells[0]}: test path does not exist: {tpath}"))
    return out


def check_versions(root: Path, cfg: dict) -> list[Finding]:
    out = []
    for p in D.lasting_docs(root):
        rel = D.posix(p.relative_to(root))
        if not D.is_binding(rel, cfg):
            continue
        fm, body, ok = D.parse_front_matter(D.read(p))
        if not ok or not fm.get("version"):
            continue
        rows = []
        for lvl, title, sec in D.sections(body):
            if title.strip() == "Versions":
                for line in sec.split("\n"):
                    cells = [c.strip() for c in line.strip().strip("|").split("|")]
                    if len(cells) >= 4 and D.SEMVER.match(cells[0]):
                        rows.append(cells[0])
        if rows and rows[0] != str(fm["version"]):
            out.append(f(ERR, "V1", rel, f"front matter version {fm['version']} differs from the top Versions row {rows[0]}: only the release fold writes either"))
    return out


def check_generated(root: Path, cfg: dict, reference: bool) -> list[Finding]:
    out = []
    for rel in I.stale_generated(root):
        out.append(f(ERR, "G1", rel, "generated file is stale: run docs_index.py build"))
    if reference:
        for g in cfg.get("generated_reference", []):
            out += check_reference(root, g)
    return out


def check_reference(root: Path, g: dict) -> list[Finding]:
    name, cmd, outp = g.get("name", "?"), g.get("command"), g.get("output")
    if not cmd or not outp:
        return [f(ERR, "G2", "docs/docs.json", f"generated_reference `{name}` needs command and output")]
    committed = root / outp
    # docs/docs.json is code: say which command runs before it runs (stderr keeps --json clean).
    print(f"docs_check: running generated_reference `{name}` from docs/docs.json: {cmd}", file=sys.stderr)
    try:
        r = subprocess.run(cmd, shell=True, cwd=str(root), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    except subprocess.TimeoutExpired:
        return [f(ERR, "G2", outp, f"`{cmd}` timed out")]
    if r.returncode != 0:
        return [f(ERR, "G2", outp, f"`{cmd}` failed: {r.stderr.strip()[:200]}")]
    if not committed.is_file():
        return [f(ERR, "G2", outp, "committed copy missing")]
    if r.stdout != D.read(committed) and r.stdout.rstrip("\n") != D.read(committed).rstrip("\n"):
        return [f(ERR, "G2", outp, f"generated reference `{name}` is stale: rerun `{cmd}` and commit the output")]
    return []


def check_map(root: Path, cfg: dict, base: str | None) -> list[Finding]:
    """M1: mapped code changed, no doc, note or `Docs: none`."""
    out = []
    mp = root / "docs/docs-map.json"
    if not mp.is_file() or not base:
        return out
    try:
        mapping = json.loads(D.read(mp)).get("map", {})
    except ValueError:
        return [f(ERR, "M1", "docs/docs-map.json", "not valid JSON")]
    changed = D.changed_files(root, base)
    if DOCS_NONE.search(D.commit_messages(root, base)):
        return out
    docs_changed = [c for c in changed if c.startswith("docs/") and not c.startswith("docs/work/") and c not in D.GENERATED]
    hit: dict[str, list[str]] = {}
    for path in changed:
        if path.startswith("docs/"):
            continue
        for g, docs in mapping.items():
            if D.glob_to_regex(g).match(path):
                for d in docs:
                    hit.setdefault(d, []).append(path)
    for doc, paths in sorted(hit.items()):
        base_dir = os.path.dirname(doc)
        # a feature spec owns <dir>/changes/; any other doc owns <area>/changes/<stem>/
        if doc.startswith("docs/features/") and doc.endswith("/spec.md"):
            notes = base_dir + "/changes/"
        else:
            notes = base_dir + "/changes/" + Path(doc).stem + "/"
        touched = any(c == doc or c.startswith(notes) for c in docs_changed)
        if not touched:
            out.append(f(ERR, "M1", doc, f"mapped code changed ({paths[0]}{' and ' + str(len(paths) - 1) + ' more' if len(paths) > 1 else ''}) but the doc, a change note or `Docs: none, <reason>` in a commit message did not"))
    roots = cfg.get("code_roots") or []
    if roots:
        mapped = [g for g in mapping]
        for path in changed:
            if any(path.startswith(r.rstrip("/") + "/") for r in roots) and not any(D.glob_to_regex(g).match(path) for g in mapped):
                out.append(f(WARN, "M1", path, "code under a code root that no doc maps (add it to a spec's `code:`)"))
                break
    return out


# R1: delivery rule IDs that were removed. The text says what to do about each one.
REMOVED_DELIVERY_IDS = {
    "DL-50": "removed, delete the citation",
    "DL-51": "removed, delete the citation",
    "DL-77": "removed, delete the citation",
    "DL-78": "removed, delete the citation",
    "DL-79": "removed, delete the citation",
    "DL-90": "removed, delete the citation",
    "DL-91": "removed, delete the citation",
}
REMOVED_ID_RE = re.compile(r"\b(" + "|".join(REMOVED_DELIVERY_IDS) + r")(?!\d)")
R1_SUFFIXES = {".md", ".py", ".ts", ".tsx", ".js", ".mjs", ".json", ".yml", ".yaml", ".sh", ".ps1", ".toml"}
R1_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "dist", "build", ".dev-standards-tools", ".delivery"}
# Records of the past or generated files: they may name a removed ID.
R1_SKIP_PREFIXES = (".claude/worktrees/", "docs/archive/", "docs/work/", "docs/project/", "docs/reference/", "docs/architecture/changes/",
                    "docs/features/index.md", "docs/architecture/decisions.md", "docs/index.html", "docs/llms.txt",
                    "docs/docs-map.json", "claude/plugins/delivery/references/deliveryspec.md", "docs/guides/removed-delivery-ids.md",
                    "claude/plugins/docs/scripts/docs_check.py", "claude/plugins/docs/tests/test_ds246_removed_ids.py")


def check_removed_ids(root: Path) -> list[Finding]:
    """R1: a delivery project must not cite a removed delivery rule ID. Version table rows, the change notes,
    history files (R7.7) and the spec that lists the removed IDs are history and are skipped."""
    if not (root / ".delivery").is_dir():
        return []
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in R1_SKIP_DIRS]
        for fn in fns:
            if Path(fn).suffix not in R1_SUFFIXES:
                continue
            path = Path(dp) / fn
            if D.posix(path.relative_to(root)).startswith(R1_SKIP_PREFIXES) or Path(dp).name == "changes" \
                    or D.is_history(D.posix(path.relative_to(root))):  # DOCSPEC R7.7: moved change-log rows are history
                continue
            try:
                lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            rel = D.posix(path.relative_to(root))
            for n, line in enumerate(lines, 1):
                if re.match(r"\|\s*\d+\.\d+\.\d+\s*\|", line):
                    continue
                for m in sorted(set(REMOVED_ID_RE.findall(line))):
                    out.append(f(ERR, "R1", f"{rel}:{n}", f"cites {m}: {REMOVED_DELIVERY_IDS[m]}. See docs/guides/removed-delivery-ids.md"))
    return out


def check_work_guard(root: Path, base: str | None) -> list[Finding]:
    if not base:
        return []
    bad = [p for p in D.added_files(root, base) if p.startswith("docs/work/")]
    if not bad:
        return []
    return [f(ERR, "W1", bad[0], f"{len(bad)} file(s) under docs/work/ are added on this branch; briefs and reports never reach the default branch (D9). Run docs_work.py strip before the join.")]


def ready_gate(flag: bool = False, env=None) -> bool:
    """True at the ready-PR gate, where W1 runs (DOCSPEC R10.2): --ready, DOCS_GATE=ready, or a GitHub
    pull_request run whose pull request is not a draft. An agent branch with a report passes without it."""
    env = os.environ if env is None else env
    if flag or env.get("DOCS_GATE", "").strip().lower() == "ready":
        return True
    if env.get("GITHUB_EVENT_NAME") not in ("pull_request", "pull_request_target"):
        return False
    try:
        with open(env.get("GITHUB_EVENT_PATH") or "", encoding="utf-8") as fh:
            event = json.load(fh)
    except (OSError, ValueError):
        return True
    pr = event.get("pull_request") if isinstance(event, dict) else None
    return not (isinstance(pr, dict) and pr.get("draft") is True)


def is_shallow(root: Path) -> bool:
    r = D.git(root, "rev-parse", "--is-shallow-repository")
    return r.stdout.strip() == "true"


def check_freshness(root: Path, cfg: dict) -> list[Finding]:
    out = []
    shallow_noted = False
    for fd in D.feature_dirs(root):
        spec = fd / "spec.md"
        if not spec.is_file():
            continue
        rel = D.posix(spec.relative_to(root))
        fm, _b, ok = D.parse_front_matter(D.read(spec))
        if not ok or fm.get("status") in ("retired", "proposed"):
            continue
        lv = str(fm.get("last_verified") or "")
        if I.is_stale(lv, cfg["stale_days"]):
            out.append(f(WARN, "T1", rel, "last_verified is " + (f"{lv}, older than {cfg['stale_days']} days" if lv else "missing")))
        codes = fm.get("code") if isinstance(fm.get("code"), list) else []
        if codes and D.is_git(root):
            if is_shallow(root):
                if not shallow_noted:
                    print("docs_check: info: shallow git clone, so the code-versus-doc date check (T2) was skipped. Fetch full history (fetch-depth: 0) to run it.", file=sys.stderr)
                    shallow_noted = True
                continue
            cdate = last_commit_date(root, codes)
            ddate = max(filter(None, [D.parse_date(lv), D.parse_date(last_commit_date(root, [rel]) or "")]), default=None)
            cd = D.parse_date(cdate or "")
            if cd and ddate and cd > ddate:
                out.append(f(WARN, "T2", rel, f"code changed {cd.isoformat()} after the doc was last touched or verified ({ddate.isoformat()})"))
    return out


def last_commit_date(root: Path, paths: list[str]) -> str | None:
    specs = [p if "*" not in p and "?" not in p else f":(glob){p}" for p in paths]
    # Merge commits are skipped (a CI merge ref adds one dated "now"), and the
    # commit time becomes a UTC date, so a commit's own time zone cannot move
    # it across midnight.
    r = D.git(root, "log", "--no-merges", "-1", "--format=%ct", "--", *specs)
    s = r.stdout.strip()
    if not s.isdigit():
        return None
    return datetime.datetime.fromtimestamp(int(s), datetime.timezone.utc).date().isoformat()


def run_checks(root: Path, base: str | None, reference: bool = True, ready: bool = False) -> list[Finding]:
    cfg = D.load_config(root)
    res = check_layout(root, cfg)
    res += check_features(root, cfg)
    res += check_links(root)
    res += check_sources(root)
    res += check_versions(root, cfg)
    res += check_generated(root, cfg, reference)
    if not base:
        res.append(f(WARN, "M1", "docs/docs.json", f"no base ref found (tried origin/{cfg['default_branch']} and {cfg['default_branch']}): the map check (M1) and the work guard (W1, ready PR only) were skipped. Set default_branch in docs/docs.json or pass --base"))
    res += check_map(root, cfg, base)
    if ready:
        res += check_work_guard(root, base)
    res += check_removed_ids(root)
    res += check_freshness(root, cfg)
    res += check_design_system(root, base)
    res += check_requirement_tests(root)
    res += [Finding(x) for x in BG.check_context(root, cfg, f)]
    res += [Finding(x) for x in BG.check_approval(root, cfg, f)]
    return res


PER_GROUP = 5
REPORT_REL = "docs/_site/check-report.txt"


def _line(x) -> str:
    return f"{x['severity'].upper():7} {x['code']} {x['path']}: {x['message']}"


def render_text(res, cap: int = PER_GROUP) -> tuple[list[str], list[str], bool]:
    """(shown lines, all lines, capped). Groups are ordered errors first, then by code; a group over `cap` shows `cap` lines and a count."""
    groups: dict[tuple, list] = {}
    for x in sorted(res, key=lambda x: (x["severity"] != ERR, x["code"], x["path"])):
        groups.setdefault((x["severity"], x["code"]), []).append(x)
    shown, full, capped = [], [], False
    for items in groups.values():
        lines = [_line(x) for x in items]
        full += lines
        shown += lines[:cap]
        if len(lines) > cap:
            capped = True
            shown.append(f"        ... {len(lines) - cap} more {items[0]['severity']}(s) {items[0]['code']}")
    return shown, full, capped


def write_report(root: Path, lines: list[str]) -> str | None:
    """The full list, LF, in the git-ignored _site folder. None when it cannot be written."""
    dest = root / REPORT_REL
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    except OSError:
        return None
    return REPORT_REL


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", default="check", choices=["check", "map", "drift"])
    ap.add_argument("--root", default=None)
    ap.add_argument("--base", default=None, help="git ref of the default branch (default: origin/<default_branch> if it exists)")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--ready", action="store_true", help="the ready-PR gate: also run W1 (docs/work/ added on this branch, R10.2)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--full", action="store_true", help="print every finding (default: the first 5 of each code, the rest in a file)")
    ap.add_argument("--no-reference", action="store_true", help="skip generated_reference commands (they run shell commands from docs/docs.json; review it first)")
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" in argv:  # a package-manager script passes a lone -- through: drop it
        argv.remove("--")
    a = ap.parse_args(argv)
    root = D.repo_root(a.root)
    if not (root / "docs").is_dir():
        print("no docs/ folder: run docs_setup.py init --apply", file=sys.stderr)
        return 2
    cfg = D.load_config(root)
    base = a.base or D.default_base(root, cfg)
    if a.command == "map":
        res = check_map(root, cfg, base)
    elif a.command == "drift":
        res = check_freshness(root, cfg)
    else:
        res = run_checks(root, base, reference=not a.no_reference, ready=ready_gate(a.ready))
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        shown, full, capped = render_text(res, cap=len(res) + 1 if a.full else PER_GROUP)
        for line in shown:
            print(line)
        if capped:
            where = write_report(root, full)
            print(f"docs_check: output capped at {PER_GROUP} per code. " + (f"Full list: {where}" if where else "Run with --full for the full list."))
        errs = sum(1 for x in res if x["severity"] == ERR)
        print(f"docs_check: {errs} error(s), {len(res) - errs} warning(s)")
    errs = sum(1 for x in res if x["severity"] == ERR)
    if errs or (a.strict and res):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
