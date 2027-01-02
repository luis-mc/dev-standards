#!/usr/bin/env python3
"""Security audit collector (DL593). Step 1 (collect), the scope for step 3 (discover),
and the two writes of steps 4 and 5 (ratchet, baseline).

    python3 security_audit.py [scan] [--root DIR] [--offline] [--no-scanners] [--history]
                              [--discover] [--limit N] [--json FILE|-] [--timeout S]
    python3 security_audit.py baseline --id ID[,ID] --status confirmed|dismissed --reason TEXT --yes
    python3 security_audit.py add-rule --id proj-NAME --re REGEX --sev P1 --msg TEXT
                              --file PATH --sample LINE [--ext js,ts] --yes

`scan` runs the scanners that are installed, then the rules in rules/security.json and
the project's own rules in .audit/security-rules.json. It prints one compact text report:
what ran and what did not, the new findings with their snippets, and with `--discover`
the files a model should read for what rules cannot express. The order is fixed and the
output is bounded. Finding IDs hold no line numbers.

Secrets: values are cut out of every snippet. Nothing leaves the machine except what the
scanners below send themselves (see NETWORK). This script opens no connection.
Writes: `baseline` and `add-rule` write .audit/security-baseline.json and
.audit/security-rules.json, and only with --yes. `scan` writes only the --json file
(default: one file in the temp folder, which `baseline` reads).
It installs nothing and changes no application code.
Python 3.11+, standard library only.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_common as ac  # noqa: E402

AUDIT = "security"
RULES_FILE = HERE.parent / "rules" / "security.json"
LIMIT = 40
MIN_SCOPE_SCORE = 3  # a content hit of a weight-2 tag needs its path to match too (DL625)
MAX_HITS_NEW_RULE = 25

# ---------- scanner adapters ----------

SEV_MAP = {"critical": "P0", "high": "P1", "moderate": "P2", "medium": "P2", "low": "P3",
           "info": "P3", "error": "P1", "warning": "P2"}


def sev_of(s, default="P2"):
    return SEV_MAP.get(str(s).strip().lower(), default)


def _dep(src, lockfile, pkg, ver, adv, title, sev, ref=""):
    snip = f"{pkg}@{ver} {adv}".strip() if ver else f"{pkg} {adv}".strip()
    return ac.make_finding(f"dep-{src}", src, sev, lockfile, snip, ac.norm(title)[:120], ref)


def parse_gitleaks(out, root):
    data = ac.jloads(out) if out.strip() else []
    if not isinstance(data, list):
        raise ValueError("expected a list")
    res = []
    for d in data:
        f = str(d.get("File", "")).replace("\\", "/")
        f = f[len(str(root)) + 1:] if f.startswith(str(root) + "/") else f
        line = int(d.get("StartLine") or 0)
        text = ac.read_text(root, f) or ""
        lines = text.splitlines()
        raw = lines[line - 1] if 0 < line <= len(lines) else ""
        snip = ac.snippet_of(raw, sweep=True) if raw else f"{d.get('RuleID', 'secret')} match"
        res.append(ac.make_finding("secret-" + str(d.get("RuleID", "match")), "gitleaks", "P0", f,
                                   snip, str(d.get("Description", ""))[:100], "NIST SP 800-53 IA-5(7)", line))
    return res


def parse_npm_audit(out, root, lock="package-lock.json", src="npm"):
    d = ac.jloads(out)
    res = []
    if isinstance(d.get("vulnerabilities"), dict):
        for name, v in d["vulnerabilities"].items():
            via = [x for x in v.get("via", []) if isinstance(x, dict)]
            title = via[0].get("title", "") if via else "indirect"
            url = via[0].get("url", "") if via else ""
            adv = str(via[0].get("source", "")) if via else "indirect"
            res.append(_dep(src, lock, name, v.get("range", ""), adv, title, sev_of(v.get("severity")), url))
    elif isinstance(d.get("advisories"), dict):
        for k, a in d["advisories"].items():
            res.append(_dep(src, lock, a.get("module_name", "?"), a.get("vulnerable_versions", ""),
                            str(a.get("github_advisory_id") or k), a.get("title", ""),
                            sev_of(a.get("severity")), a.get("url", "")))
    elif "error" in d:
        raise ValueError(str(d["error"])[:100])
    else:
        raise ValueError("no vulnerabilities key")
    return res


def parse_pnpm_audit(out, root):
    return parse_npm_audit(out, root, "pnpm-lock.yaml", "pnpm")


def parse_cargo_audit(out, root):
    d = ac.jloads(out)
    res = []
    for v in d["vulnerabilities"]["list"]:
        a, p = v["advisory"], v["package"]
        res.append(_dep("cargo", "Cargo.lock", p["name"], p["version"], a["id"], a.get("title", ""),
                        sev_of(a.get("severity"), "P1"), a.get("url", "")))
    for w in (d.get("warnings") or {}).get("unmaintained", []) if isinstance(d.get("warnings"), dict) else []:
        a, p = w.get("advisory", {}), w.get("package", {})
        res.append(_dep("cargo", "Cargo.lock", p.get("name", "?"), p.get("version", ""), a.get("id", ""),
                        "unmaintained: " + a.get("title", ""), "P3"))
    return res


def parse_cargo_deny(out, root):
    res = []
    for o in ac.jlines(out):
        f = o.get("fields") if isinstance(o, dict) else None
        if not f or o.get("type") != "diagnostic" or "advisory" not in f:
            continue
        a = f["advisory"]
        krate = (f.get("graphs") or [{}])[0].get("Krate", {})
        res.append(_dep("cargo", "Cargo.lock", krate.get("name", "?"), krate.get("version", ""),
                        a.get("id", ""), a.get("title", f.get("message", "")),
                        "P1" if f.get("code") == "vulnerability" else "P3", a.get("url", "")))
    return res


def parse_govulncheck(out, root):
    objs = ac.jlines(out)
    osv = {o["osv"]["id"]: o["osv"] for o in objs if isinstance(o, dict) and "osv" in o}
    res = []
    for o in objs:
        f = o.get("finding") if isinstance(o, dict) else None
        if not f:
            continue
        tr = (f.get("trace") or [{}])[0]
        called = bool(tr.get("function"))
        o_id = f.get("osv", "?")
        res.append(_dep("go", "go.mod", tr.get("module", "?"), tr.get("version", ""), o_id,
                        ("called: " if called else "imported, not called: ") + osv.get(o_id, {}).get("summary", ""),
                        "P1" if called else "P3", f"https://pkg.go.dev/vuln/{o_id}"))
    return res


def parse_dotnet(out, root):
    d = ac.jloads(out)
    res = []
    for p in d.get("projects", []):
        path = str(p.get("path", "")).replace("\\", "/")
        path = path[len(str(root)) + 1:] if path.startswith(str(root) + "/") else path
        for fw in p.get("frameworks", []):
            for pk in fw.get("topLevelPackages", []) + fw.get("transitivePackages", []):
                for v in pk.get("vulnerabilities", []):
                    res.append(_dep("nuget", path, pk.get("id", "?"), pk.get("resolvedVersion", ""),
                                    str(v.get("advisoryurl", "")).rsplit("/", 1)[-1], "",
                                    sev_of(v.get("severity")), v.get("advisoryurl", "")))
    return res


def parse_semgrep(out, root):
    d = ac.jloads(out)
    res = []
    for r in d["results"]:
        ex = r.get("extra", {})
        rid = "sg-" + str(r["check_id"]).rsplit(".", 1)[-1]
        res.append(ac.make_finding(rid, "semgrep", sev_of(ex.get("severity")), str(r["path"]).replace("\\", "/"),
                                   ac.snippet_of(str(ex.get("lines", "")).strip() or str(r["check_id"])),
                                   ac.norm(str(ex.get("message", "")))[:100], "", int(r.get("start", {}).get("line", 0))))
    return res


def _rel(path, root):
    path = str(path).replace("\\", "/")
    r = str(root).replace("\\", "/")
    return path[len(r) + 1:] if path.startswith(r + "/") else path


def parse_zizmor(out, root):
    """zizmor --format json: a list of findings with determinations and locations."""
    data = ac.jloads(out)
    if not isinstance(data, list):
        raise ValueError("expected a list")
    res = []
    for d in data:
        if d.get("ignored"):
            continue
        locs = d.get("locations") or [{}]
        loc = next((x for x in locs if (x.get("symbolic") or {}).get("kind") == "Primary"), locs[0])
        key = ((loc.get("symbolic") or {}).get("key") or {}).get("Local") or {}
        file = _rel(key.get("given_path") or key.get("prefix") or ".github/workflows", root)
        pt = ((loc.get("concrete") or {}).get("location") or {}).get("start_point") or {}
        line = int(pt.get("row", -1)) + 1 if pt else 0
        feature = str((loc.get("concrete") or {}).get("feature", "")).strip() or str(d.get("desc", ""))
        det = d.get("determinations") or {}
        sev = {"high": "P1", "medium": "P2", "low": "P3", "informational": "P3"}.get(str(det.get("severity", "")).lower(), "P2")
        res.append(ac.make_finding("zz-" + str(d.get("ident", "finding")), "zizmor", sev, file,
                                   ac.snippet_of(feature.splitlines()[0] if feature else "workflow finding", sweep=True),
                                   ac.norm(str(d.get("desc", "")))[:100], str(d.get("url", "")), max(line, 0)))
    return res


def parse_actionlint(out, root):
    """actionlint -format '{{json .}}': a list of {message, filepath, line, kind, snippet}."""
    data = ac.jloads(out)
    if data is None:
        return []
    if not isinstance(data, list):
        raise ValueError("expected a list")
    res = []
    for d in data:
        kind, msg = str(d.get("kind", "")), str(d.get("message", ""))
        sev = "P1" if "untrusted" in msg or kind in ("syntax-check", "credentials") else \
            "P3" if kind in ("shellcheck", "pyflakes") else "P2"
        snip = str(d.get("snippet", "")).strip().splitlines()[0] if str(d.get("snippet", "")).strip() else msg
        res.append(ac.make_finding("al-" + (kind or "check"), "actionlint", sev, _rel(d.get("filepath", ""), root),
                                   ac.snippet_of(snip, sweep=True), ac.norm(msg)[:100], "", int(d.get("line") or 0)))
    return res


def _cvss_sev(score, default="P2"):
    try:
        x = float(score)
    except (TypeError, ValueError):
        return default
    return "P0" if x >= 9.0 else "P1" if x >= 7.0 else "P2" if x >= 4.0 else "P3"


def parse_osv_scanner(out, root):
    """osv-scanner --format json: results[].packages[].vulnerabilities[]."""
    d = ac.jloads(out)
    if not isinstance(d, dict) or "results" not in d:
        raise ValueError("no results key")
    res = []
    for r in d["results"] or []:
        lock = _rel((r.get("source") or {}).get("path", "lockfile"), root)
        for p in r.get("packages") or []:
            pk = p.get("package") or {}
            score = {i: g.get("max_severity") for g in p.get("groups") or [] for i in g.get("ids", [])}
            for v in p.get("vulnerabilities") or []:
                sev = _cvss_sev(score.get(v.get("id")), sev_of((v.get("database_specific") or {}).get("severity")))
                res.append(_dep("osv", lock, pk.get("name", "?"), pk.get("version", ""), v.get("id", ""),
                                v.get("summary") or v.get("details", "")[:100], sev,
                                "https://osv.dev/" + str(v.get("id", ""))))
    return res


def _has(*names):
    def applies(root):
        for n in names:
            if "*" in n:
                if next(Path(root).glob(n), None):
                    return None
            elif (Path(root) / n).exists():
                return None
        return "no " + " or ".join(names)
    return applies


# Lock files no native audit command above reads (DL626).
OSV_LOCKFILES = ("yarn.lock", "poetry.lock", "uv.lock", "Pipfile.lock", "requirements.txt", "composer.lock",
                 "Gemfile.lock", "pom.xml", "gradle.lockfile", "packages.lock.json", "pubspec.lock", "bun.lock")


def _workflows(root):
    root = Path(root)
    return any((root / ".github" / d).is_dir() for d in ("workflows", "actions"))


def _dotnet_target(root):
    root = Path(root)
    for pat in ("*.sln", "*.slnx", "*.csproj", "*/*.csproj"):
        m = sorted(root.glob(pat))
        if m:
            return m[0].relative_to(root).as_posix()
    return "."


def _semgrep_rules(root):
    return None if (Path(root) / ac.AUDIT_DIR / "semgrep").is_dir() else \
        "no local rules in .audit/semgrep (registry rules are not used)"


def build_scanners(history=False, which=None):
    which = which or ac.find_tool
    gl = ["gitleaks", "detect", "--source", ".", "--redact", "--no-banner", "--report-format", "json",
          "--report-path", "-"] + ([] if history else ["--no-git"])
    sg = "opengrep" if which("opengrep") else "semgrep"
    sg_extra = [] if sg == "opengrep" else ["--metrics=off", "--disable-version-check"]
    audit_tool = "cargo-audit" if which("cargo-audit") or not which("cargo-deny") else "cargo-deny"
    S = ac.Scanner
    return [
        S("gitleaks", "gitleaks", lambda r: None, lambda r: gl, parse_gitleaks, "", empty_ok=True),
        S("cargo audit", "cargo-audit", lambda r: _has("Cargo.lock")(r) or (None if audit_tool == "cargo-audit" else "cargo deny is used"),
          lambda r: ["cargo", "audit", "--json"], parse_cargo_audit,
          "downloads the RustSec advisory database from GitHub; sends no code"),
        S("cargo deny", "cargo-deny", lambda r: _has("Cargo.lock")(r) or (None if audit_tool == "cargo-deny" else "cargo audit is used"),
          lambda r: ["cargo", "deny", "--format", "json", "check", "advisories"], parse_cargo_deny,
          "downloads the RustSec advisory database from GitHub; sends no code"),
        S("govulncheck", "govulncheck", _has("go.mod"), lambda r: ["govulncheck", "-json", "./..."],
          parse_govulncheck, "fetches advisory data from vuln.go.dev; sends no code"),
        S("pnpm audit", "pnpm", _has("pnpm-lock.yaml"), lambda r: ["pnpm", "audit", "--json"],
          parse_pnpm_audit, "sends package names and versions to the registry"),
        S("npm audit", "npm", lambda r: _has("package-lock.json")(r) if not (Path(r) / "pnpm-lock.yaml").exists() else "pnpm is used",
          lambda r: ["npm", "audit", "--json"], parse_npm_audit, "sends package names and versions to the registry"),
        S("dotnet vulnerable", "dotnet", _has("*.sln", "*.slnx", "*.csproj", "*/*.csproj"),
          lambda r: ["dotnet", "list", _dotnet_target(r), "package", "--vulnerable", "--include-transitive", "--format", "json"],
          parse_dotnet, "queries the NuGet vulnerability feed; sends package ids and versions"),
        S("zizmor", "zizmor", lambda r: None if _workflows(r) else "no GitHub workflow or action file",
          lambda r: ["zizmor", "--format", "json", "."], parse_zizmor,
          "some audits query the GitHub API when a token is set; sends no code", empty_ok=True),
        S("actionlint", "actionlint", lambda r: None if _workflows(r) else "no GitHub workflow file",
          lambda r: ["actionlint", "-format", "{{json .}}"], parse_actionlint, "", empty_ok=True),
        S("osv-scanner", "osv-scanner", _has(*OSV_LOCKFILES),
          lambda r: ["osv-scanner", "scan", "source", "--format", "json", "--recursive", "."], parse_osv_scanner,
          "queries api.osv.dev; sends package names and versions, no code"),
        S(sg, sg, _semgrep_rules,
          lambda r: [sg, "scan", "--config", str(Path(r) / ac.AUDIT_DIR / "semgrep"), "--json", "--quiet"] + sg_extra + [str(r)],
          parse_semgrep, ""),
    ]


# ---------- stack and scope ----------

STACK_HINTS = {
    "package.json": ["drizzle-orm", "prisma", "express", "fastify", "next", "react", "vue", "redis", "ioredis",
                     "koa", "@nestjs/core", "sequelize", "typeorm", "knex", "mongoose"],
    "pyproject.toml": ["django", "flask", "fastapi", "sqlalchemy", "celery", "redis"],
    "requirements.txt": ["django", "flask", "fastapi", "sqlalchemy", "celery", "redis"],
    "go.mod": ["gin-gonic", "echo", "gorm", "chi"],
    "Cargo.toml": ["axum", "actix-web", "rocket", "sqlx", "diesel"],
}
LANGS = ac.LANGS


def detect_stack(root, files):
    return ac.detect_stack(root, files, STACK_HINTS, LANGS)


_P = re.compile
DISCOVER_PROFILE = [
    ("route", _P(r"(?i)(?:^|/)(?:routes?|controllers?|handlers?|api|endpoints?|views|pages/api|app/api)(?:/|\.)"),
     _P(r"(?:\b(?:app|router|server)\.(?:get|post|put|patch|delete|use|all)\(|@(?:app|router|bp)\.route|@(?:Get|Post|Put|Delete|Patch|Request)Mapping|\[Http(?:Get|Post|Put|Delete|Patch)|\bhttp\.HandleFunc|#\[(?:get|post|put|delete)\()"), 3),
    ("auth", _P(r"(?i)(?:^|/)(?:auth[a-z]*|sessions?|login|permissions?|polic(?:y|ies)|guards?|acl|rbac|middleware|jwt)(?:[._-][\w.-]*)?(?:/|$)"),
     _P(r"(?i)\b(?:isAdmin|hasRole|hasPermission|checkPermission|authorize|authenticate|requireAuth|login_required|@PreAuthorize|\[Authorize)\b"), 3),
    ("data", _P(r"(?i)(?:^|/)(?:repositor(?:y|ies)|dao|models?|db|data|store|queries)(?:/|\.)|\.sql$|schema\.\w+$"),
     _P(r"(?i)\b(?:db\.(?:select|insert|update|delete|query)|\.findMany\(|\.findUnique\(|session\.query\(|objects\.(?:filter|get|all)\(|sqlx::query|SELECT\s.+\sFROM)"), 2),
]


# ---------- scan ----------

def load_rules(root):
    data = json.loads(RULES_FILE.read_text(encoding="utf-8"))
    rules, errs = ac.compile_rules(data["rules"], "built-in")
    pdata, prob = ac.load_audit_file(ac.audit_path(root, AUDIT, "rules"))
    prules, perrs = ac.compile_rules((pdata or {}).get("rules", []), "project")
    return rules + prules, errs + perrs + ([prob] if prob else []), len(rules), len(prules)


AGENT_PARTS = (
    ("settings", re.compile(r"(?:^|/)\.claude/settings[\w.-]*\.json$")),
    ("hook file", re.compile(r"(?:^|/)hooks/hooks\.json$|(?:^|/)\.claude/hooks/")),
    ("MCP server file", re.compile(r"(?:^|/)\.mcp\.json$|(?:^|/)\.claude-plugin/plugin\.json$")),
    ("skill", re.compile(r"(?:^|/)skills/[^/]+/SKILL\.md$")),
    ("agent", re.compile(r"(?:^|/)(?:\.claude/)?agents/[^/]+\.md$")),
    ("workflow", re.compile(r"(?:^|/)\.github/workflows/[^/]+\.ya?ml$")),
)


def agent_surface(root, files):
    """DL626: what of the agent's own setup was in the file list, so a clean run is not read as a
    check of files that were not there. Counts settings, hook files, MCP server files, skills, agents,
    and the workflows that start a CI agent job."""
    out = {name: sum(1 for f in files if rx.search(f)) for name, rx in AGENT_PARTS}
    jobs = 0
    for f in files:
        if AGENT_PARTS[5][1].search(f):
            t = ac.read_text(root, f) or ""
            if re.search(r"anthropics/claude-code|\bclaude\s+(?:-p|--print)\b", t):
                jobs += 1
    out["CI agent workflow"] = jobs
    return out


NOT_CHECKED = [
    "Not checked by any rule: authorization, tenant isolation and business logic (the discover pass); a request value that "
    "reaches a sink across functions or files (only the same line is read); what a skill's prose tells the model to do; "
    "what an MCP server does after it starts; a hook script's own code beyond the plain rules.",
]


def collect(root, *, offline=False, no_scanners=False, history=False, timeout=120,
            runner=ac.run_cmd, which=None, discover=False, limit=LIMIT, max_files=None):
    which = which or ac.find_tool
    t0 = time.time()
    files, skipped = ac.walk_files(root, max_files)
    rules, rule_errs, n_builtin, n_project = load_rules(root)
    rule_f, in_tests = ac.scan_rules(root, files, rules)
    scan_f, statuses = ac.run_scanners(root, build_scanners(history, which), offline=offline,
                                       disabled=no_scanners, timeout=timeout, runner=runner, which=which)
    # gitleaks reads every file on disk. Keep only what is in the git-visible list (DL625).
    scan_f, outside, moved = ac.keep_scanned_files(scan_f, files)
    in_tests += moved
    # A scanner hit and an own-rule hit on the same secret line: keep the scanner's.
    scanned = {(f["file"], f["line"]) for f in scan_f if f["rule"].startswith("secret-") and f["line"]}
    rule_f = [f for f in rule_f if not (f["rule"].startswith("secret-") and (f["file"], f["line"]) in scanned)]
    findings = ac.dedupe(rule_f + scan_f)
    entries, base_problems = ac.load_baseline(root, AUDIT)
    shown, known, stale = ac.apply_baseline(findings, entries)
    shown = ac.fold_repeats(shown)
    res = {"schema": ac.SCHEMA, "audit": AUDIT, "root": root.name, "files": len(files), "skipped": skipped,
           "stack": detect_stack(root, files), "scanners": statuses, "rules": {"built_in": n_builtin, "project": n_project},
           "rule_errors": rule_errs, "baseline": {"known": known, "stale": stale, "problems": base_problems},
           "in_tests_skipped": in_tests, "scanner_outside_skipped": outside, "agent_surface": agent_surface(root, files),
           "findings_total": len(findings), "findings": shown}
    if discover:
        picked, info = ac.pick_scope(root, files, DISCOVER_PROFILE, require_content=True, min_score=MIN_SCOPE_SCORE)
        res["discover"] = {"files": picked, **info}
    res["seconds"] = round(time.time() - t0, 1)
    return res


def render(res, limit=LIMIT):
    mid = []
    if res.get("agent_surface") is not None:
        mid.append("## agent setup read (agent-* and gha-agent-* rules): "
                   + ", ".join(f"{v} {k}" for k, v in res["agent_surface"].items()))
    mid += [f"## {res['scanner_outside_skipped']} scanner hit(s) in ignored or skipped files not listed (not in git's file list)"] \
        if res.get("scanner_outside_skipped") else []
    return ac.render_report("security audit collect", res, limit, middle=mid, footer=["## not checked", *NOT_CHECKED], tests_word="hit(s)")


def rule_text(root):
    """Rule ID to its message, for the SARIF rule list."""
    try:
        return {r["id"]: r["msg"] for r in load_rules(root)[0]}
    except (OSError, ValueError, KeyError):
        return {}


def default_json(root):
    return ac.last_scan_path(AUDIT, root)


# ---------- writes (only with --yes) ----------

def cmd_baseline(a):
    return ac.baseline_cmd(AUDIT, Path(a.root).resolve(), ids=a.id, status=a.status, reason=a.reason,
                           yes=a.yes, json_path=a.json)


def cmd_add_rule(a):
    return ac.add_rule_cmd(AUDIT, Path(a.root).resolve(), rid=a.id, rx=a.re, sev=a.sev, msg=a.msg, file=a.file,
                           sample=a.sample, ext=a.ext, yes=a.yes, max_hits=MAX_HITS_NEW_RULE)


def main(argv=None, runner=ac.run_cmd, which=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("scan", "baseline", "add-rule", "-h", "--help"):
        argv.insert(0, "scan")
    p = argparse.ArgumentParser(description="Security audit collector")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("scan")
    s.add_argument("--root", default=".")
    s.add_argument("--offline", action="store_true", help="run no scanner that contacts a network")
    s.add_argument("--no-scanners", action="store_true", help="rules only")
    s.add_argument("--history", action="store_true", help="gitleaks also reads git history")
    s.add_argument("--discover", action="store_true", help="list the files for the model pass")
    s.add_argument("--limit", type=int, default=LIMIT)
    s.add_argument("--max-files", type=int, default=None, help=f"most files to read (default {ac.MAX_FILES}); files over it are counted and the report says so")
    s.add_argument("--json", help="write the full result here; '-' prints it instead of the text")
    s.add_argument("--timeout", type=int, default=120)
    ac.add_gate_args(s)
    b = sub.add_parser("baseline")
    b.add_argument("--root", default=".")
    b.add_argument("--id", required=True)
    b.add_argument("--status", required=True, choices=ac.STATUSES)
    b.add_argument("--reason", required=True)
    b.add_argument("--json")
    b.add_argument("--yes", action="store_true")
    r = sub.add_parser("add-rule")
    r.add_argument("--root", default=".")
    r.add_argument("--id", required=True)
    r.add_argument("--re", required=True)
    r.add_argument("--sev", required=True, choices=ac.SEVS)
    r.add_argument("--msg", required=True)
    r.add_argument("--file", required=True)
    r.add_argument("--sample", required=True)
    r.add_argument("--ext", default="*")
    r.add_argument("--yes", action="store_true")
    a = p.parse_args(argv)
    if a.cmd == "baseline":
        return cmd_baseline(a)
    if a.cmd == "add-rule":
        return cmd_add_rule(a)
    if a.cmd is None:
        p.print_help()
        return 0
    root = Path(a.root).resolve()
    res = collect(root, offline=a.offline, no_scanners=a.no_scanners, history=a.history, timeout=a.timeout,
                  runner=runner, which=which, discover=a.discover, limit=a.limit, max_files=a.max_files)
    if a.json == "-":
        sys.stdout.write(json.dumps(res, indent=1, sort_keys=True) + "\n")
        return ac.finish_gate(res, a, "luismc-audits security", rule_text=rule_text(root), out=sys.stderr)
    jp = Path(a.json) if a.json else default_json(root)
    try:
        jp.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    except OSError as e:
        print(f"could not write {jp}: {e}", file=sys.stderr)
    sys.stdout.write(render(res, a.limit))
    return ac.finish_gate(res, a, "luismc-audits security", rule_text=rule_text(root))


if __name__ == "__main__":
    sys.exit(main())
