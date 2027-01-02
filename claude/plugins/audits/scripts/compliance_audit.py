#!/usr/bin/env python3
"""Compliance audit collector (DL608). Step 1 (collect), the scope for step 3 (discover) and
the two writes of steps 4 and 5 (ratchet, baseline). Same design as security_audit.py.

    python3 compliance_audit.py [scan] [--root DIR] [--offline] [--no-scanners] [--discover]
                                [--limit N] [--max-files N] [--json FILE|-] [--timeout S]
    python3 compliance_audit.py baseline --id ID[,ID] --status confirmed|dismissed --reason TEXT --yes
    python3 compliance_audit.py add-rule --id proj-NAME --re REGEX --sev P2 --msg TEXT
                                --file PATH --sample LINE [--ext js,ts] --yes

This collects EVIDENCE per control: data inventory, erasure, access and export, consent,
audit trail, retention, encryption, access control, processors, incident handling. A signal
shows a pattern in the code. No signal shows only that none was found in the files read. It
never shows that a project complies with a law or a standard, and it never shows that it does
not. Rules list risk patterns (personal data in a log line, TLS off, a weak cipher, an
accessibility defect). "Implications" are a signal without its usual counterpart (soft delete
and no purge code): evidence of absence, worded so.

It runs checkov (encryption, logging, public access checks) when it is installed and the
project has Terraform or a Dockerfile. It installs nothing and opens no connection itself.
Writes: `baseline` and `add-rule` write .audit/compliance-baseline.json and
.audit/compliance-rules.json, and only with --yes. `scan` writes only the --json file
(default: one file in the temp folder). Python 3.11+, standard library only.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_common as ac  # noqa: E402

AUDIT = "compliance"
RULES_FILE = HERE.parent / "rules" / "compliance.json"
LIMIT = 40
DISCLAIMER = ("## this is evidence collection, not a compliance check. A signal is a pattern in code. No signal means the script "
              "found none in the files read. Neither shows that the project complies with, or breaks, GDPR, CCPA/CPRA, HIPAA, "
              "SOC 2, NIST SP 800-53, FedRAMP High or NIS2")
NOT_CHECKED = [
    "whether the project complies with any framework. FedRAMP High and the others apply only where the project declares them",
    "whether the server enforces consent, deletion, export and access rules: a signal is a name in code, not enforcement",
    "anything outside this repository: contracts with processors, privacy notices, retention in other systems, backups, hand-made infrastructure",
    "a secret passed through a nested call inside a log line (only a direct argument is read)",
    "personal data in free-form columns, JSON blobs and names the patterns do not know",
    "residency: regions are listed, the script does not decide where data may go",
    "accessibility beyond the listed patterns and hex colour pairs in one CSS rule: keyboard flow, focus traps and screen-reader text need a browser or a person",
]

# ---------- scanners ----------

CHECKOV_KEEP = re.compile(r"(?i)encrypt|kms|\blog|logging|retention|backup|versioning|\btls\b|\bssl\b|https|public|audit|mfa|rotation")


def parse_checkov(out, root):
    data = ac.jloads(out)
    reports = data if isinstance(data, list) else [data]
    res = []
    for rep in reports:
        if not isinstance(rep, dict):
            raise ValueError("unexpected report")
        for c in (rep.get("results") or {}).get("failed_checks", []):
            name = str(c.get("check_name", ""))
            if not CHECKOV_KEEP.search(name):
                continue
            f = str(c.get("file_path", "")).replace("\\", "/").lstrip("/")
            line = int((c.get("file_line_range") or [0])[0] or 0)
            lines = (ac.read_text(root, f) or "").splitlines()
            raw = lines[line - 1] if 0 < line <= len(lines) else str(c.get("resource", name))
            res.append(ac.make_finding("checkov-" + str(c.get("check_id", "?")), "checkov", "P2", f, ac.snippet_of(raw),
                                       ac.norm(name)[:100], "encryption, logging or access setting in infrastructure code", line))
    return res


def _has_iac(files):
    def applies(root):
        ok = any(f.endswith((".tf", ".tf.json")) or f.rsplit("/", 1)[-1] == "Dockerfile" for f in files)
        return None if ok else "no Terraform or Dockerfile"
    return applies


def build_scanners(files):
    return [ac.Scanner("checkov", "checkov", _has_iac(files),
                       lambda r: ["checkov", "-d", ".", "--quiet", "--compact", "--skip-download", "--framework", "terraform", "dockerfile", "-o", "json"],
                       parse_checkov, "the checkov CLI may contact its vendor for version or guideline data (--skip-download is set); sends no code")]


# ---------- evidence ----------

def compile_controls(data):
    controls, errors = [], []
    for c in data.get("controls", []):
        sigs = []
        for s in c["signals"]:
            try:
                ext = s.get("ext", "*")
                sigs.append({"id": s["id"], "label": s["label"], "ext": ext if ext == "*" else set(ext),
                             "rx": re.compile(s["re"]) if s.get("re") else None,
                             "path": re.compile(s["path"]) if s.get("path") else None,
                             "values": bool(s.get("values")), "code": bool(s.get("code", True))})
            except (KeyError, re.error, TypeError) as e:
                errors.append(f"signal {s.get('id', '?') if isinstance(s, dict) else '?'}: {str(e)[:60]}")
        controls.append({"id": c["id"], "label": c["label"], "frameworks": c["frameworks"], "signals": sigs})
    return controls, errors


def _norm_value(v):
    return v.strip().strip("'\"").lower().replace("_", "")


def scan_evidence(root, files, controls):
    """Count each signal: lines, files, the first place, and for `values` signals what matched."""
    acc = {s["id"]: {"count": 0, "files": set(), "example": "", "values": set()} for c in controls for s in c["signals"]}
    sigs = [s for c in controls for s in c["signals"]]
    for rel in files:
        ext = rel.rsplit(".", 1)[-1].lower() if "." in rel.rsplit("/", 1)[-1] else ""
        applicable = [s for s in sigs if (s["ext"] == "*" or ext in s["ext"]) and (s["path"] is None or s["path"].search(rel))]
        for s in [s for s in applicable if s["rx"] is None]:
            a = acc[s["id"]]
            a["count"] += 1
            a["files"].add(rel)
            a["example"] = a["example"] or rel
        content = [s for s in applicable if s["rx"] is not None]
        if not content:
            continue
        text = ac.read_text(root, rel)
        if text is None:
            continue
        testy = ac.is_test_path(rel)
        for n, raw in enumerate(text.splitlines(), 1):
            line = raw[:ac.MAX_LINE]
            if not line.strip():
                continue
            comment = line.lstrip().startswith(("//", "#", "*", "/*", "--", "<!--"))
            for s in content:
                if s["code"] and (comment or testy):
                    continue
                m = s["rx"].search(line)
                if not m:
                    continue
                a = acc[s["id"]]
                a["count"] += 1
                a["files"].add(rel)
                if not a["example"]:
                    a["example"] = f"{rel}:{n}|{ac.snippet_of(line)}"
                if s["values"]:
                    for vm in s["rx"].finditer(line):
                        a["values"].add(_norm_value(vm.group(1) if vm.groups() else vm.group(0)))
    out = []
    for c in controls:
        sl = []
        for s in c["signals"]:
            a = acc[s["id"]]
            ex = a["example"].split("|", 1)
            sl.append({"id": s["id"], "label": s["label"], "count": a["count"], "files": len(a["files"]),
                       "example": ex[0], "snippet": ex[1] if len(ex) > 1 else "", "values": sorted(a["values"])[:8]})
        out.append({"id": c["id"], "label": c["label"], "frameworks": c["frameworks"], "signals": sl})
    return out


def implication_findings(evidence, implications):
    """A signal present and its usual counterpart absent: evidence of absence, never proof."""
    by = {s["id"]: s for c in evidence for s in c["signals"]}
    found = []
    for imp in implications:
        trig = next((by[i] for i in imp["if"] if by.get(i, {}).get("count")), None)
        if trig is None or any(by.get(i, {}).get("count") for i in imp["unless"]):
            continue
        ex = trig["example"]
        file, _, line = ex.partition(":")
        found.append(ac.make_finding(imp["id"], "implication", imp["sev"], file, trig["snippet"] or file, imp["msg"], imp["map"],
                                     int(line) if line.isdigit() else 0))
    return found


# ---------- contrast (WCAG 1.4.3) ----------

_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
_FG = re.compile(r"(?<![-\w])color\s*:\s*(#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6})\b")
_BG = re.compile(r"(?<![-\w])background(?:-color)?\s*:\s*[^;}]*?(#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6})\b")


def _lum(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    chan = []
    for i in (0, 2, 4):
        v = int(h[i:i + 2], 16) / 255
        chan.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * chan[0] + 0.7152 * chan[1] + 0.0722 * chan[2]


def contrast_ratio(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def contrast_findings(root, files):
    found = []
    for rel in files:
        if not rel.lower().endswith((".css", ".scss", ".less")) or ac.is_test_path(rel):
            continue
        text = ac.read_text(root, rel) or ""
        for m in _BLOCK.finditer(text):
            sel, body = ac.norm(m.group(1)), m.group(2)
            fg, bg = _FG.search(body), _BG.search(body)
            if not (fg and bg) or re.search(r"(?i)disabled|placeholder", sel):
                continue
            ratio = contrast_ratio(fg.group(1), bg.group(1))
            if ratio >= 4.5:
                continue
            lead = len(m.group(1)) - len(m.group(1).lstrip())
            line = text.count("\n", 0, m.start(1) + lead) + 1
            found.append(ac.make_finding(
                "a11y-contrast-low", "rule", "P2" if ratio < 3 else "P3", rel,
                ac.snippet_of(f"{sel} color {fg.group(1).lower()} on {bg.group(1).lower()} = {int(ratio * 100) / 100:.2f}:1"),
                "Text and background colours in one rule are below the WCAG AA ratio (4.5:1, 3:1 for large text). Only hex colours in the same rule are read.",
                "WCAG 2.2 AA; Section 508 (SC 1.4.3)", line))
    return found


# ---------- stack and scope ----------

STACK_HINTS = {
    "package.json": ["express", "fastify", "next", "react", "vue", "prisma", "drizzle-orm", "sequelize", "typeorm", "mongoose",
                     "passport", "next-auth", "@nestjs/core"],
    "pyproject.toml": ["django", "flask", "fastapi", "sqlalchemy", "celery"],
    "requirements.txt": ["django", "flask", "fastapi", "sqlalchemy", "celery"],
    "go.mod": ["gin-gonic", "echo", "gorm", "chi"],
    "Cargo.toml": ["axum", "actix-web", "sqlx", "diesel"],
}
_P = re.compile
SCOPE_EXT = {"js", "jsx", "ts", "tsx", "mjs", "cjs", "py", "go", "java", "kt", "cs", "rb", "php", "rs", "sql", "prisma", "html", "vue", "svelte", "tf"}
DISCOVER_PROFILE = [
    ("personal-data", _P(r"(?i)(?:models?|schemas?|migrations?|entit(?:y|ies)|prisma|drizzle|dtos?)(?:/|\.)|\.sql$|\.prisma$"),
     _P(r"(?i)\b(?:e-?mail|phone|first_?name|last_?name|date_?of_?birth|dob|ssn|passport|ip_?address|diagnos[ie]s|patient|card_?number|iban)\b"), 3),
    ("deletion-export", _P(r"(?i)(?:delete|erase|purge|gdpr|privacy|consent|export|retention|anonym)"),
     _P(r"(?i)\b(?:anonymi[sz]e|delete_?(?:user|account)|deleteUser|deleteAccount|purge|hard_?delete|export_?(?:user|my|data)|soft_?delete|is_?deleted)\b"), 3),
    ("logging", _P(r"(?i)(?:^|/)[\w.-]*(?:logger|logging|audit)[\w.-]*\.\w+$"), _P(r"(?i)\b(?:audit_?log|AuditLog|logger\.(?:info|debug|error))\b"), 2),
    ("session", _P(r"(?i)(?:^|/)[\w.-]*(?:auth|session|login|middleware|consent)[\w.-]*\.\w+$"), None, 2),
    ("admin", _P(r"(?i)(?:^|/)(?:admin|backoffice)(?:/|\.)"), None, 1),
]


# ---------- scan ----------

def collect(root, *, offline=False, no_scanners=False, timeout=120, runner=ac.run_cmd, which=None,
            discover=False, limit=LIMIT, max_files=None):
    which = which or ac.find_tool
    t0 = time.time()
    files, skipped = ac.walk_files(root, max_files)
    data, rules, rule_errs, n_builtin, n_project = ac.load_all_rules(root, AUDIT, RULES_FILE)
    controls, sig_errs = compile_controls(data)
    rule_f, in_tests = ac.scan_rules(root, files, rules)
    evidence = scan_evidence(root, files, controls)
    scan_f, statuses = ac.run_scanners(root, build_scanners(files), offline=offline, disabled=no_scanners,
                                       timeout=timeout, runner=runner, which=which)
    findings = ac.dedupe(rule_f + implication_findings(evidence, data.get("implications", [])) + contrast_findings(root, files) + scan_f)
    entries, base_problems = ac.load_baseline(root, AUDIT)
    shown, known, stale = ac.apply_baseline(findings, entries)
    res = {"schema": ac.SCHEMA, "audit": AUDIT, "root": root.name, "files": len(files), "skipped": skipped,
           "stack": ac.detect_stack(root, files, STACK_HINTS), "scanners": statuses,
           "rules": {"built_in": n_builtin, "project": n_project}, "rule_errors": rule_errs + sig_errs,
           "baseline": {"known": known, "stale": stale, "problems": base_problems},
           "in_tests_skipped": in_tests, "evidence": evidence, "not_checked": NOT_CHECKED,
           "findings_total": len(findings), "findings": shown}
    if discover:
        picked, info = ac.pick_scope(root, [f for f in files if f.rsplit(".", 1)[-1].lower() in SCOPE_EXT], DISCOVER_PROFILE)
        res["discover"] = {"files": picked, **info}
    res["seconds"] = round(time.time() - t0, 1)
    return res


def render_evidence(evidence):
    out = ["## evidence by control"]
    for c in evidence:
        out.append(f"- {c['id']}: {c['label']} [{c['frameworks']}]")
        found = [s for s in c["signals"] if s["count"]]
        none = [s["id"] for s in c["signals"] if not s["count"]]
        for s in found:
            vals = f" ({', '.join(s['values'][:6])}{'…' if len(s['values']) > 6 else ''})" if s["values"] else ""
            out.append(f"    found {s['id']} x{s['count']} in {s['files']} file(s){vals}, first {s['example']}")
        if none:
            out.append(f"    none found: {', '.join(none)}")
    return out


def render(res, limit=LIMIT):
    middle = [DISCLAIMER] + render_evidence(res["evidence"])
    footer = ["## not checked by this script"] + [f"- {x}" for x in res["not_checked"]]
    return ac.render_report("compliance audit collect", res, limit, middle, footer)


def main(argv=None, runner=ac.run_cmd, which=None):
    return ac.run_cli(AUDIT, "Compliance audit evidence collector", argv, collect, render, LIMIT, runner, which)


if __name__ == "__main__":
    sys.exit(main())
