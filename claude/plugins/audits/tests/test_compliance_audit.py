#!/usr/bin/env python3
"""Tests for scripts/compliance_audit.py (DL608). Fixtures only: no network, checkov is faked.
The fixture project has planted risks and false-positive traps (words in a log line with no
value, an id in a log line, namespace URLs, a comment, test code, a modern cipher, a
disabled button's colours). The audit reports evidence and the lack of it. No test here
accepts a line that says a project is compliant."""
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))
import audit_common as ac  # noqa: E402
import compliance_audit as ca  # noqa: E402
from test_security_audit import fake_runner, no_tools  # noqa: E402

FIX = HERE / "fixtures"
PROJECT = FIX / "compliance_project"

PLANTED = {
    ("log-pii", "src/users.js"), ("log-secret", "src/users.js"), ("session-lifetime-long", "src/session.js"),
    ("weak-cipher-mode", "src/crypto.js"), ("cleartext-url", "src/partner.js"), ("tls-off-db", "config/db.env"),
    ("iac-encryption-off", "infra/main.tf"), ("iac-public-access", "infra/main.tf"),
    ("a11y-img-no-alt", "public/index.html"), ("a11y-no-lang", "public/index.html"), ("a11y-zoom-disabled", "public/index.html"),
    ("a11y-click-no-keyboard", "public/index.html"), ("a11y-input-no-label", "public/index.html"),
    ("a11y-positive-tabindex", "public/index.html"), ("a11y-outline-none", "public/style.css"),
    ("a11y-contrast-low", "public/style.css"),
    ("erasure-soft-delete-only", "db/schema.sql"), ("retention-none-seen", "db/schema.sql"), ("no-export-seen", "db/schema.sql"),
    ("pii-no-audit-log-seen", "db/schema.sql"), ("phi-no-audit-log-seen", "prisma/schema.prisma"),
    ("tracker-without-consent-signal", "public/index.html"), ("no-incident-path-seen", "db/schema.sql"),
}


def make_project():
    d = Path(tempfile.mkdtemp(prefix="compaudit-"))
    root = d / "proj"
    shutil.copytree(PROJECT, root)
    (root / "fixtures").mkdir()
    (root / "fixtures" / "skip.js").write_text("logger.info(`x ${user.email}`);\n", encoding="utf-8")
    return root


def run_collect(root, **kw):
    kw.setdefault("which", no_tools)
    return ca.collect(root, **kw)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = make_project()
        self.addCleanup(shutil.rmtree, self.root.parent, True)

    def pairs(self, res):
        return {(f["rule"], f["file"]) for f in res["findings"]}

    def signals(self, res):
        return {s["id"]: s for c in res["evidence"] for s in c["signals"]}

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")


class RuleTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(ca.RULES_FILE.read_text())
        self.samples = json.loads((FIX / "compliance_rule_samples.json").read_text())

    def test_every_rule_matches_its_bad_sample_and_not_its_ok_sample(self):
        rules, errs = ac.compile_rules(self.data["rules"], "built-in")
        self.assertEqual(errs, [])
        self.assertEqual({r["id"] for r in rules}, set(self.samples["rules"]))
        tmp = Path(tempfile.mkdtemp(prefix="comprule-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for r in rules:
            ext = "txt" if r["ext"] == "*" else sorted(r["ext"])[0]
            for kind in ("bad", "ok"):
                (tmp / f"{kind}.{ext}").write_text(self.samples["rules"][r["id"]][kind] + "\n", encoding="utf-8")
                hits, _ = ac.scan_rules(tmp, [f"{kind}.{ext}"], [r])
                self.assertEqual(bool(hits), kind == "bad", f"{r['id']} {kind}")
            self.assertTrue(r["msg"] and r["map"], r["id"])

    def test_every_signal_matches_its_bad_sample_and_not_its_ok_sample(self):
        controls, errs = ca.compile_controls(self.data)
        self.assertEqual(errs, [])
        sigs = {s["id"]: s for c in controls for s in c["signals"]}
        self.assertEqual(set(sigs), set(self.samples["signals"]))
        for sid, s in sigs.items():
            bad, ok = self.samples["signals"][sid]["bad"], self.samples["signals"][sid]["ok"]
            target = (lambda t: s["path"].search(t)) if s["rx"] is None else (lambda t: s["rx"].search(t))
            self.assertTrue(target(bad), sid)
            self.assertFalse(target(ok), sid)

    def test_every_implication_names_known_signals_and_says_absence_is_not_proof(self):
        ids = {s["id"] for c in self.data["controls"] for s in c["signals"]}
        for imp in self.data["implications"]:
            self.assertTrue(set(imp["if"]) | set(imp["unless"]) <= ids, imp["id"])
            self.assertIn("not proof of a gap", imp["msg"])
            self.assertTrue(imp["map"])

    def test_no_text_says_a_project_is_compliant(self):
        blob = ca.RULES_FILE.read_text() + ca.DISCLAIMER + " ".join(ca.NOT_CHECKED)
        self.assertFalse(re.search(r"(?i)\b(?:non-?compliant|is compliant|are compliant|fully compliant|violates|in breach)\b", blob))


class CollectTests(Base):
    def test_finds_the_planted_risks_and_implications(self):
        res = run_collect(self.root)
        missing = PLANTED - self.pairs(res)
        self.assertFalse(missing, missing)

    def test_false_positive_traps_are_not_reported(self):
        res = run_collect(self.root)
        got = [(f["rule"], f["file"], f["snippet"]) for f in res["findings"]]
        self.assertEqual(len([g for g in got if g[0] == "log-pii"]), 1)
        self.assertEqual(len([g for g in got if g[0] == "log-secret"]), 1)
        self.assertEqual(len([g for g in got if g[0] == "cleartext-url"]), 1)
        self.assertFalse([g for g in got if g[1] in ("src/crypto_ok.js", "tests/users.test.js") or g[1].startswith("fixtures/")])
        self.assertEqual(len([g for g in got if g[0] == "a11y-contrast-low"]), 2)
        self.assertFalse([g for g in got if ".ok " in g[2] or "disabled" in g[2] or ".only-color" in g[2]])
        self.assertEqual(len([g for g in got if g[0] == "a11y-img-no-alt"]), 1)
        self.assertEqual(len([g for g in got if g[0] == "a11y-click-no-keyboard"]), 1)
        self.assertEqual(len([g for g in got if g[0] == "iac-encryption-off"]), 1)
        self.assertEqual(res["in_tests_skipped"], 1)

    def test_a_comment_is_not_evidence(self):
        self.assertEqual(self.signals(run_collect(self.root))["erase-path"]["count"], 0)

    def test_contrast_is_computed_and_graded(self):
        self.assertAlmostEqual(ca.contrast_ratio("#000", "#fff"), 21.0, places=1)
        self.assertLess(ca.contrast_ratio("#777", "#ffffff"), 4.5)
        self.assertGreaterEqual(ca.contrast_ratio("#767676", "#fff"), 4.5)
        res = run_collect(self.root)
        c = {f["snippet"].split(" color")[0]: f["sev"] for f in res["findings"] if f["rule"] == "a11y-contrast-low"}
        self.assertEqual(c, {".muted": "P2", ".almost": "P3"})

    def test_evidence_lists_found_and_none_found_with_values(self):
        s = self.signals(run_collect(self.root))
        self.assertEqual(s["pii-fields"]["values"], ["dateofbirth", "email", "phone"])
        self.assertEqual(s["frameworks-named"]["values"], ["gdpr", "hipaa", "soc 2"])
        self.assertEqual(s["processor-sdk"]["values"], ["stripe"])
        self.assertEqual(s["region-config"]["values"], ["eu-west-1"])
        self.assertEqual(s["tracker-sdk"]["values"], ["googletagmanager"])
        self.assertEqual(s["audit-log"]["count"], 0)
        self.assertEqual(s["soft-delete"]["example"], "db/schema.sql:7")

    def test_output_states_it_is_evidence_and_never_a_verdict(self):
        text = ca.render(run_collect(self.root, discover=True))
        self.assertIn("evidence collection, not a compliance check", text)
        self.assertIn("Neither shows that the project complies with, or breaks", text)
        self.assertIn("none found:", text)
        self.assertIn("## not checked by this script", text)
        self.assertIn("not proof of a gap", text)
        self.assertFalse(re.search(r"(?i)\b(?:non-?compliant|compliant|compliance ok)\b", text))

    def test_implications_follow_the_signals_both_ways(self):
        self.assertIn(("erasure-soft-delete-only", "db/schema.sql"), self.pairs(run_collect(self.root)))
        self.write("src/erase.js", "async function anonymizeUser(id) { await db.update(id); }\n")
        self.write("src/audit.js", "async function writeAudit(a, b) {}\n")
        self.write("src/retention.js", "const retentionDays = 90;\n")
        self.write("src/export.js", "function exportMyData(u) {}\n")
        self.write("src/consent.js", "const marketingConsent = true;\n")
        self.write("SECURITY.md", "Report here.\n")
        got = {f["rule"] for f in run_collect(self.root)["findings"]}
        for gone in ("erasure-soft-delete-only", "retention-none-seen", "no-export-seen", "pii-no-audit-log-seen",
                     "phi-no-audit-log-seen", "tracker-without-consent-signal", "no-incident-path-seen"):
            self.assertNotIn(gone, got)
        # a project with no personal-data fields gets none of them
        shutil.rmtree(self.root / "db")
        shutil.rmtree(self.root / "prisma")
        got = {f["rule"] for f in run_collect(self.root)["findings"]}
        self.assertFalse({g for g in got if g.endswith("-seen")})

    def test_session_and_encryption_implications(self):
        self.write("src/session.js", "const jwt = require('jsonwebtoken');\nconst t = (u) => jwt.sign({ sub: u.id }, k);\n")
        self.assertIn("session-no-expiry-seen", {f["rule"] for f in run_collect(self.root)["findings"]})
        (self.root / "src" / "crypto_ok.js").unlink()
        (self.root / "infra" / "main.tf").write_text('resource "x" "y" {}\n')
        self.assertIn("no-encryption-at-rest-seen", {f["rule"] for f in run_collect(self.root)["findings"]})

    def test_ids_hold_no_line_number_and_survive_moved_code(self):
        before = {f["id"]: f for f in run_collect(self.root)["findings"]}
        p = self.root / "src" / "users.js"
        p.write_text("\n\n\n// moved down\n" + p.read_text(), encoding="utf-8")
        after = {f["id"]: f for f in run_collect(self.root)["findings"]}
        self.assertEqual(set(before), set(after))
        k = next(i for i in before if i.startswith("log-pii"))
        self.assertNotEqual(before[k]["line"], after[k]["line"])

    def test_same_input_gives_the_same_output_in_severity_order(self):
        a, b = run_collect(self.root, discover=True), run_collect(self.root, discover=True)
        a.pop("seconds"), b.pop("seconds")
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(ca.render(a), ca.render(b))
        sevs = [f["sev"] for f in a["findings"]]
        self.assertEqual(sevs, sorted(sevs))

    def test_output_is_bounded(self):
        for i in range(60):
            self.write(f"src/l{i}.js", f"logger.info(`x ${{user{i}.email}}`);\n")
        text = ca.render(run_collect(self.root), limit=10)
        self.assertLess(len(text), 16000)
        self.assertIn("more not shown", text)

    def test_file_cap_is_said_at_the_top(self):
        res = run_collect(self.root, max_files=3)
        self.assertIn("PARTIAL SCAN", ca.render(res).splitlines()[1])
        self.assertNotIn("PARTIAL SCAN", ca.render(run_collect(self.root)))

    def test_discover_scope_is_capped_and_the_same_each_run(self):
        a = run_collect(self.root, discover=True)["discover"]
        self.assertEqual(a, run_collect(self.root, discover=True)["discover"])
        names = [x["file"] for x in a["files"]]
        self.assertIn("src/users.js", names)
        self.assertNotIn("README.md", names)
        self.assertNotIn("tests/users.test.js", names)

    def test_stack_detection(self):
        self.assertEqual(run_collect(self.root)["stack"], ["express", "node"])


class ScannerTests(Base):
    CHECKOV = {"check_type": "terraform", "results": {"failed_checks": [
        {"check_id": "CKV_AWS_16", "check_name": "Ensure all data stored in the RDS is securely encrypted at rest",
         "file_path": "/infra/main.tf", "file_line_range": [1, 5], "resource": "aws_db_instance.main"},
        {"check_id": "CKV_AWS_999", "check_name": "Ensure the instance has a tag", "file_path": "/infra/main.tf", "file_line_range": [1, 5]}]}}

    def test_checkov_not_installed_is_not_run_never_clean(self):
        res = run_collect(self.root)
        st = {s["name"]: s for s in res["scanners"]}
        self.assertEqual(st["checkov"]["state"], "not run")
        self.assertIn("did not run is NOT a clean result", ca.render(res))

    def test_checkov_needs_terraform_or_a_dockerfile(self):
        shutil.rmtree(self.root / "infra")
        self.assertEqual({s["name"]: s["state"] for s in run_collect(self.root)["scanners"]}["checkov"], "n/a")

    def test_checkov_output_is_parsed_in_both_shapes_and_filtered(self):
        for payload in (self.CHECKOV, [self.CHECKOV, {"check_type": "dockerfile", "results": {"failed_checks": []}}]):
            calls = []
            res = run_collect(self.root, which=lambda n: "/x/" + n, runner=fake_runner({"checkov": (1, json.dumps(payload), "")}, calls))
            c = [f for f in res["findings"] if f["src"] == "checkov"]
            self.assertEqual([(f["rule"], f["file"], f["line"]) for f in c], [("checkov-CKV_AWS_16", "infra/main.tf", 1)])
            self.assertIn("--skip-download", calls[0])
            self.assertNotIn("install", " ".join(calls[0]))

    def test_offline_skips_checkov_and_the_network_use_is_stated(self):
        res = run_collect(self.root, offline=True, which=lambda n: "/x/" + n, runner=fake_runner({}))
        st = {s["name"]: s for s in res["scanners"]}
        self.assertEqual(st["checkov"]["state"], "not run")
        self.assertIn("--offline", st["checkov"]["detail"])
        res = run_collect(self.root, which=lambda n: "/x/" + n, runner=fake_runner({"checkov": (0, json.dumps(self.CHECKOV), "")}))
        self.assertIn("network: the checkov CLI may contact its vendor", ca.render(res))

    def test_failing_checkov_is_failed(self):
        res = run_collect(self.root, which=lambda n: "/x/" + n, runner=fake_runner({"checkov": (2, "", "boom")}))
        self.assertEqual({s["name"]: s["state"] for s in res["scanners"]}["checkov"], "failed")


class BaselineAndRuleTests(Base):
    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = ca.main(list(args), which=no_tools)
        return rc, out.getvalue(), err.getvalue()

    def test_baseline_hides_reviewed_findings_only_with_yes(self):
        res = run_collect(self.root)
        p = self.root.parent / "last.json"
        p.write_text(json.dumps(res), encoding="utf-8")
        i = next(f["id"] for f in res["findings"] if f["rule"] == "no-export-seen")
        base = ["baseline", "--root", str(self.root), "--json", str(p), "--id", i, "--status", "dismissed", "--reason", "export is in the admin tool"]
        self.assertEqual(self.cli(*base)[0], 0)
        self.assertFalse((self.root / ".audit").exists())
        self.assertEqual(self.cli(*base, "--yes")[0], 0)
        self.assertEqual([x.name for x in (self.root / ".audit").iterdir()], ["compliance-baseline.json"])
        after = run_collect(self.root)
        self.assertNotIn(i, {f["id"] for f in after["findings"]})
        self.assertEqual(after["baseline"]["known"]["dismissed"], 1)

    def test_confirmed_discovery_becomes_a_project_rule(self):
        self.write("src/audit_gap.js", "await mailer.send(user.ssn);\n")
        args = ["add-rule", "--root", str(self.root), "--id", "proj-ssn-mail", "--sev", "P1", "--msg", "An SSN goes out by mail.",
                "--file", "src/audit_gap.js", "--sample", "await mailer.send(user.ssn)", "--ext", "js", "--re", r"mailer\.send\(\w+\.ssn\)"]
        self.assertIn("dry run", self.cli(*args)[1])
        self.assertFalse((self.root / ".audit").exists())
        self.assertEqual(self.cli(*args, "--yes")[0], 0)
        res = run_collect(self.root)
        self.assertEqual(res["rules"]["project"], 1)
        self.assertEqual([f["file"] for f in res["findings"] if f["rule"] == "proj-ssn-mail"], ["src/audit_gap.js"])
        self.assertEqual(self.cli(*args[:-2], "--re", "NEVER-MATCHES", "--yes")[0], 2)


class NoNetworkTests(unittest.TestCase):
    def test_the_script_opens_no_connection(self):
        src = (HERE.parent / "scripts" / "compliance_audit.py").read_text()
        for mod in ("urllib", "socket", "http.client", "requests", "ftplib", "smtplib"):
            self.assertNotIn("import " + mod, src)


if __name__ == "__main__":
    unittest.main()
