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
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_common as ac  # noqa: E402

AUDIT = "security"
RULES_FILE = HERE.parent / "rules" / "security.json"
LIMIT = 40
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
    import shutil
    which = which or shutil.which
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
LANGS = {"package.json": "node", "pyproject.toml": "python", "requirements.txt": "python", "go.mod": "go",
         "Cargo.toml": "rust", "pom.xml": "java", "build.gradle": "java"}


def detect_stack(root, files):
    tags = set()
    for f in files:
        base = f.rsplit("/", 1)[-1]
        if f.count("/") > 2:
            continue
        if base in LANGS:
            tags.add(LANGS[base])
            txt = (ac.read_text(root, f) or "").lower()
            for h in STACK_HINTS.get(base, []):
                if re.search(r"[\"'\s/]" + re.escape(h) + r"[\"'\s=<>~^@:\[]", txt):
                    tags.add(h)
        elif base.endswith((".csproj", ".sln")):
            tags.add("dotnet")
    return sorted(tags)


_P = re.compile
DISCOVER_PROFILE = [
    ("route", _P(r"(?i)(?:^|/)(?:routes?|controllers?|handlers?|api|endpoints?|views|pages/api|app/api)(?:/|\.)"),
     _P(r"(?:\b(?:app|router|server)\.(?:get|post|put|patch|delete|use|all)\(|@(?:app|router|bp)\.route|@(?:Get|Post|Put|Delete|Patch|Request)Mapping|\[Http(?:Get|Post|Put|Delete|Patch)|\bhttp\.HandleFunc|#\[(?:get|post|put|delete)\()"), 3),
    ("auth", _P(r"(?i)(?:^|/)[\w.-]*(?:auth|session|login|permission|policy|guard|acl|rbac|middleware|jwt|token)[\w.-]*"),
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


def collect(root, *, offline=False, no_scanners=False, history=False, timeout=120,
            runner=ac.run_cmd, which=None, discover=False, limit=LIMIT):
    import shutil
    which = which or shutil.which
    t0 = time.time()
    files, skipped = ac.walk_files(root)
    rules, rule_errs, n_builtin, n_project = load_rules(root)
    rule_f, in_tests = ac.scan_rules(root, files, rules)
    scan_f, statuses = ac.run_scanners(root, build_scanners(history, which), offline=offline,
                                       disabled=no_scanners, timeout=timeout, runner=runner, which=which)
    # A scanner hit and an own-rule hit on the same secret line: keep the scanner's.
    scanned = {(f["file"], f["line"]) for f in scan_f if f["rule"].startswith("secret-") and f["line"]}
    rule_f = [f for f in rule_f if not (f["rule"].startswith("secret-") and (f["file"], f["line"]) in scanned)]
    findings = ac.dedupe(rule_f + scan_f)
    entries, base_problems = ac.load_baseline(root, AUDIT)
    shown, known, stale = ac.apply_baseline(findings, entries)
    res = {"schema": ac.SCHEMA, "audit": AUDIT, "root": root.name, "files": len(files), "skipped": skipped,
           "stack": detect_stack(root, files), "scanners": statuses, "rules": {"built_in": n_builtin, "project": n_project},
           "rule_errors": rule_errs, "baseline": {"known": known, "stale": stale, "problems": base_problems},
           "in_tests_skipped": in_tests, "findings_total": len(findings), "findings": shown}
    if discover:
        picked, info = ac.pick_scope(root, files, DISCOVER_PROFILE)
        res["discover"] = {"files": picked, **info}
    res["seconds"] = round(time.time() - t0, 1)
    return res


def render(res, limit=LIMIT):
    out = [f"# security audit collect: {res['root']}",
           f"files {res['files']} scanned (skipped: {res['skipped']['big']} big, {res['skipped']['binary']} binary, "
           f"{res['skipped']['limit']} over the file cap); stack: {', '.join(res['stack']) or 'unknown'}",
           "## scanners (a scanner that did not run is NOT a clean result)"]
    for s in res["scanners"]:
        net = f" | network: {s['net']}" if s["net"] and s["state"] == "ran" else ""
        out.append(f"- {s['name']}: {s['state']}" + (f" ({s['detail']})" if s["detail"] else "") + net)
    r = res["rules"]
    out.append(f"## rules: {r['built_in']} built in, {r['project']} project" +
               (f"; errors: {'; '.join(res['rule_errors'])}" if res["rule_errors"] else "") +
               (f"; {res['in_tests_skipped']} non-secret hit(s) in test files not listed" if res["in_tests_skipped"] else ""))
    b = res["baseline"]
    if b["known"]["confirmed"] or b["known"]["dismissed"] or b["stale"] or b["problems"]:
        out.append(f"## baseline: {b['known']['confirmed']} confirmed and {b['known']['dismissed']} dismissed hidden; "
                   f"{len(b['stale'])} no longer found" + (f"; problems: {'; '.join(b['problems'][:5])}" if b["problems"] else ""))
    fs = res["findings"]
    counts = {s: sum(1 for f in fs if f["sev"] == s) for s in ac.SEVS}
    out.append(f"## findings: {len(fs)} new or changed ("
               + ", ".join(f"{s} {n}" for s, n in counts.items() if n) + ")" if fs else "## findings: none new or changed by the rules and the scanners that ran")
    lines, shown = ac.render_findings(fs, limit)
    out.extend(lines)
    if shown < len(fs):
        rest = fs[shown:]
        by = {}
        for f in rest:
            by[f["rule"]] = by.get(f["rule"], 0) + 1
        out.append(f"... {len(rest)} more not shown (lowest severity first cut): "
                   + ", ".join(f"{k} {v}" for k, v in sorted(by.items())[:12]) + ". Full list: --json FILE")
    legend = {}
    for f in fs[:shown]:
        if f["msg"] and f["rule"] not in legend:
            legend[f["rule"]] = f"{f['msg']} {f['ref']}".strip()
    if legend:
        out.append("## rule legend")
        out.extend(f"- {k}: {v}" for k, v in sorted(legend.items()))
    d = res.get("discover")
    if d is not None:
        out.append(f"## discover scope: {d['picked']} of {d['candidates']} candidate files, {d['bytes']} bytes (same each run)")
        out.extend(f"- {x['file']} [{','.join(x['tags'])}] {x['bytes']}" for x in d["files"])
    return "\n".join(out) + "\n"


def default_json(root):
    return Path(tempfile.gettempdir()) / f"security-audit-{root.name}.json"


# ---------- writes (only with --yes) ----------

def cmd_baseline(a):
    root = Path(a.root).resolve()
    src = Path(a.json) if a.json else default_json(root)
    try:
        last = {f["id"]: f for f in json.loads(src.read_text(encoding="utf-8"))["findings"]}
    except (OSError, ValueError, KeyError):
        print(f"cannot read the last scan at {src}: run scan first", file=sys.stderr)
        return 2
    if not a.reason.strip():
        print("a reason is required", file=sys.stderr)
        return 2
    ids = [i for i in a.id.split(",") if i]
    missing = [i for i in ids if i not in last]
    if missing:
        print("not in the last scan: " + ", ".join(missing), file=sys.stderr)
        return 2
    if not a.yes:
        print("dry run: would write .audit/security-baseline.json with " + ", ".join(ids) + ". Add --yes after the user agrees.")
        return 0
    data, prob = ac.load_audit_file(ac.audit_path(root, AUDIT, "baseline"))
    if prob:
        print(prob, file=sys.stderr)
        return 2
    data = data or {"schema": ac.SCHEMA, "reviewed": []}
    cur = {e["id"]: e for e in data["reviewed"] if isinstance(e, dict) and "id" in e}
    for i in ids:
        f = last[i]
        cur[i] = {"id": i, "status": a.status, "reason": a.reason.strip(), "rule": f["rule"], "file": f["file"],
                  "sev": f["sev"], "date": datetime.date.today().isoformat()}
    data["reviewed"] = [cur[k] for k in sorted(cur)]
    print("wrote", ac.write_audit_file(root, AUDIT, "baseline", data))
    return 0


def cmd_add_rule(a):
    root = Path(a.root).resolve()
    if not re.fullmatch(r"proj-[a-z0-9-]{2,40}", a.id):
        print("rule id must look like proj-name", file=sys.stderr)
        return 2
    ext = [e.strip().lstrip(".") for e in a.ext.split(",")] if a.ext != "*" else "*"
    rule = {"id": a.id, "sev": a.sev, "re": a.re, "msg": a.msg, "ext": ext, "code": True,
            "sample": a.sample, "added": datetime.date.today().isoformat()}
    comp, errs = ac.compile_rules([rule], "project")
    if errs:
        print("rule refused: " + errs[0], file=sys.stderr)
        return 2
    if not comp[0]["rx"].search(a.sample):
        print("rule refused: it does not match the sample line of the confirmed finding", file=sys.stderr)
        return 2
    files, _ = ac.walk_files(root)
    hits, _ = ac.scan_rules(root, files, [comp[0]])
    if not any(h["file"] == a.file for h in hits):
        print(f"rule refused: it finds nothing in {a.file}", file=sys.stderr)
        return 2
    if len(hits) > MAX_HITS_NEW_RULE:
        print(f"rule refused: {len(hits)} hits is too broad (limit {MAX_HITS_NEW_RULE}). Narrow the pattern.", file=sys.stderr)
        return 2
    if not a.yes:
        print(f"dry run: the rule finds {len(hits)} place(s). Would write .audit/security-rules.json. Add --yes after the user agrees.")
        return 0
    data, prob = ac.load_audit_file(ac.audit_path(root, AUDIT, "rules"))
    if prob:
        print(prob, file=sys.stderr)
        return 2
    data = data or {"schema": ac.SCHEMA, "rules": []}
    data["rules"] = sorted([r for r in data["rules"] if r.get("id") != a.id] + [rule], key=lambda r: r["id"])
    print("wrote", ac.write_audit_file(root, AUDIT, "rules", data))
    return 0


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
    s.add_argument("--json", help="write the full result here; '-' prints it instead of the text")
    s.add_argument("--timeout", type=int, default=120)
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
                  runner=runner, which=which, discover=a.discover, limit=a.limit)
    if a.json == "-":
        sys.stdout.write(json.dumps(res, indent=1, sort_keys=True) + "\n")
        return 0
    jp = Path(a.json) if a.json else default_json(root)
    try:
        jp.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    except OSError as e:
        print(f"could not write {jp}: {e}", file=sys.stderr)
    sys.stdout.write(render(res, a.limit))
    return 0


if __name__ == "__main__":
    sys.exit(main())
