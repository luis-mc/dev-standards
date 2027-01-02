#!/usr/bin/env python3
"""Tests for scripts/security_audit.py and scripts/audit_common.py (DL593).
Fixtures only: no network, and every scanner is faked. Planted secrets are built
here from pieces and written into a temporary copy, so no secret-looking text sits in
the repository."""
import contextlib
import io
import json
import shutil
import socket
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import audit_common as ac  # noqa: E402
import security_audit as sa  # noqa: E402

FIX = HERE / "fixtures"
PROJECT = FIX / "security_project"
AWS = "AKI" + "AIOSFODNN7EXAMPLE"
PW = "correct-horse-" + "battery"
URLPW = "s3cret" + "pw"
KEYHEAD = "-----BEGIN RSA " + "PRIVATE KEY-----"

RULE_DETECTABLE = {"sql-concat", "shell-dynamic", "eval-dynamic", "weak-hash", "jwt-no-verify",
                   "tls-verify-off", "cors-wildcard", "xss-html-sink", "unsafe-deserialize", "debug-enabled",
                   "secret-aws-key", "secret-assign", "secret-url-password", "secret-private-key"}


def make_project(extra=True):
    d = Path(tempfile.mkdtemp(prefix="secaudit-"))
    root = d / "proj"
    shutil.copytree(PROJECT, root)
    if extra:
        (root / "config").mkdir()
        (root / "config" / "settings.js").write_text(
            f'module.exports = {{\n  awsKey: "{AWS}",\n  dbPassword: "{PW}",\n'
            f'  url: "postgres://app:{URLPW}@db.internal/app",\n}};\n', encoding="utf-8")
        (root / "config" / "dev.pem").write_text(f"{KEYHEAD}\nFAKE\n", encoding="utf-8")
        (root / "fixtures").mkdir()
        (root / "fixtures" / "skip.js").write_text(f'const k = "{AWS}";\n', encoding="utf-8")
        (root / "node_modules").mkdir()
        (root / "node_modules" / "x.js").write_text('eval(1)\n', encoding="utf-8")
    return root


def no_tools(_name):
    return None


def fake_runner(outputs, calls=None):
    """outputs: program name or 'tool sub' -> (rc, stdout, stderr)."""
    def run(cmd, cwd, timeout):
        if calls is not None:
            calls.append(list(cmd))
        for k, v in outputs.items():
            if k in " ".join(cmd):
                return v
        return 1, "", "not faked"
    return run


def run_collect(root, **kw):
    kw.setdefault("which", no_tools)
    return sa.collect(root, **kw)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = make_project()
        self.addCleanup(shutil.rmtree, self.root.parent, True)


class RuleTests(unittest.TestCase):
    def test_every_rule_matches_its_bad_sample_and_not_its_ok_sample(self):
        rules, errs = ac.compile_rules(json.loads(sa.RULES_FILE.read_text())["rules"], "built-in")
        samples = json.loads((FIX / "security_rule_samples.json").read_text())
        self.assertEqual(errs, [])
        self.assertEqual({r["id"] for r in rules}, set(samples))
        for r in rules:
            self.assertTrue(r["rx"].search(samples[r["id"]]["bad"]), r["id"])
            self.assertFalse(r["rx"].search(samples[r["id"]]["ok"]), r["id"])
            self.assertTrue(r["msg"] and r["map"], r["id"])


class CollectTests(Base):
    def test_finds_the_rule_detectable_planted_bugs(self):
        res = run_collect(self.root)
        got = {f["rule"] for f in res["findings"]}
        self.assertTrue(RULE_DETECTABLE <= got, RULE_DETECTABLE - got)
        files = {(f["rule"], f["file"]) for f in res["findings"]}
        self.assertIn(("sql-concat", "src/server.js"), files)
        self.assertIn(("secret-private-key", "config/dev.pem"), files)

    def test_clean_file_fixtures_tests_and_node_modules_are_not_reported(self):
        res = run_collect(self.root)
        fs = {f["file"] for f in res["findings"]}
        self.assertNotIn("src/clean.js", fs)
        self.assertFalse([f for f in fs if f.startswith(("fixtures/", "node_modules/", "tests/"))])
        self.assertEqual(res["in_tests_skipped"], 1)

    def test_not_rule_detectable_bugs_are_left_for_the_model(self):
        res = run_collect(self.root, discover=True)
        self.assertFalse([f for f in res["findings"] if f["file"] in ("src/routes/invoices.js", "src/lib/auth.js")])
        scope = [x["file"] for x in res["discover"]["files"]]
        self.assertIn("src/routes/invoices.js", scope)
        self.assertIn("src/lib/auth.js", scope)

    def test_secret_values_never_appear_in_output(self):
        res = run_collect(self.root)
        blob = sa.render(res) + json.dumps(res)
        for secret in (AWS, PW, URLPW):
            self.assertNotIn(secret, blob)
        self.assertIn("<redacted:", blob)

    def test_ids_hold_no_line_number_and_survive_moved_code(self):
        before = {f["id"]: f for f in run_collect(self.root)["findings"]}
        p = self.root / "src" / "server.js"
        p.write_text("\n\n\n// moved down\n" + p.read_text(), encoding="utf-8")
        after = {f["id"]: f for f in run_collect(self.root)["findings"]}
        self.assertEqual(set(before), set(after))
        k = next(i for i in before if i.startswith("sql-concat"))
        self.assertNotEqual(before[k]["line"], after[k]["line"])

    def test_same_input_gives_byte_identical_output(self):
        a = sa.render(run_collect(self.root, discover=True))
        b = sa.render(run_collect(self.root, discover=True))
        self.assertEqual(a.replace("\n", ""), b.replace("\n", ""))
        ra, rb = run_collect(self.root), run_collect(self.root)
        ra.pop("seconds"), rb.pop("seconds")
        self.assertEqual(json.dumps(ra, sort_keys=True), json.dumps(rb, sort_keys=True))
        sevs = [f["sev"] for f in ra["findings"]]
        self.assertEqual(sevs, sorted(sevs))

    def test_output_is_bounded(self):
        big = self.root / "src" / "many.js"
        big.write_text("\n".join(f'db.query("SELECT * FROM t WHERE a = " + x{i});' for i in range(200)), encoding="utf-8")
        res = run_collect(self.root)
        text = sa.render(res, limit=10)
        self.assertLess(len(text.splitlines()), 70)
        self.assertLess(len(text), 12000)
        self.assertIn("more not shown", text)

    def test_stack_detection(self):
        self.assertEqual(run_collect(self.root)["stack"], ["drizzle-orm", "express", "node"])


class ScannerTests(Base):
    def states(self, res):
        return {s["name"]: s["state"] for s in res["scanners"]}

    def test_absent_scanner_is_not_run_never_clean(self):
        res = run_collect(self.root)
        st = self.states(res)
        self.assertEqual(st["gitleaks"], "not run")
        self.assertEqual(st["npm audit"], "not run")
        text = sa.render(res)
        self.assertIn("did not run is NOT a clean result", text)
        self.assertIn("gitleaks: not run (gitleaks is not installed)", text)
        self.assertNotIn("clean:", text.replace("NOT a clean result", ""))

    def test_failing_scanner_is_failed(self):
        runner = fake_runner({"gitleaks": (2, "", "boom: bad config"), "npm": (1, "<html>", "")})
        res = run_collect(self.root, which=lambda n: "/x/" + n, runner=runner)
        st = self.states(res)
        self.assertEqual(st["gitleaks"], "failed")
        self.assertEqual(st["npm audit"], "failed")
        self.assertIn("boom", [s for s in res["scanners"] if s["name"] == "gitleaks"][0]["detail"])

    def test_gitleaks_result_is_redacted_and_replaces_own_hit(self):
        hit = [{"RuleID": "aws-access-token", "File": "config/settings.js", "StartLine": 2, "Secret": "REDACTED",
                "Description": "AWS"}]
        runner = fake_runner({"gitleaks": (1, json.dumps(hit), "")})
        calls = []
        res = run_collect(self.root, which=lambda n: "/x/" + n if n == "gitleaks" else None,
                          runner=fake_runner({"gitleaks": (1, json.dumps(hit), "")}, calls))
        g = [f for f in res["findings"] if f["src"] == "gitleaks"]
        self.assertEqual(len(g), 1)
        self.assertNotIn(AWS, json.dumps(res))
        own = [f for f in res["findings"] if f["rule"] == "secret-aws-key"]
        self.assertEqual(own, [])
        cmd = " ".join(calls[0])
        self.assertIn("--redact", cmd)
        self.assertIn("--no-git", cmd)

    def test_dependency_scanners_parse_faked_output(self):
        npm = {"vulnerabilities": {"lodash": {"name": "lodash", "severity": "high", "range": "<4.17.21",
               "via": [{"source": 1523, "title": "Prototype Pollution", "url": "https://x/adv", "severity": "high"}]}}}
        res = run_collect(self.root, which=lambda n: "/x/" + n if n == "npm" else None,
                          runner=fake_runner({"npm audit": (1, json.dumps(npm), "")}))
        d = [f for f in res["findings"] if f["rule"] == "dep-npm"]
        self.assertEqual([(f["sev"], f["file"]) for f in d], [("P1", "package-lock.json")])
        self.assertEqual(d[0]["snippet"], "lodash@<4.17.21 1523")

    def test_all_adapters_parse_their_formats(self):
        root = self.root
        cargo = {"vulnerabilities": {"list": [{"advisory": {"id": "RUSTSEC-2020-0001", "title": "t"},
                 "package": {"name": "smallvec", "version": "0.6.0"}}]}}
        self.assertEqual(sa.parse_cargo_audit(json.dumps(cargo), root)[0]["snippet"], "smallvec@0.6.0 RUSTSEC-2020-0001")
        deny = json.dumps({"type": "diagnostic", "fields": {"code": "vulnerability", "message": "m",
                           "advisory": {"id": "RUSTSEC-2021-1", "title": "t"}, "graphs": [{"Krate": {"name": "a", "version": "1"}}]}})
        self.assertEqual(sa.parse_cargo_deny(deny + "\n" + json.dumps({"type": "summary"}), root)[0]["sev"], "P1")
        gv = "\n".join(json.dumps(o) for o in [
            {"osv": {"id": "GO-2023-1", "summary": "bad"}},
            {"finding": {"osv": "GO-2023-1", "trace": [{"module": "m", "version": "v1", "function": "F"}]}},
            {"finding": {"osv": "GO-2023-1", "trace": [{"module": "n", "version": "v2"}]}}])
        self.assertEqual([f["sev"] for f in sa.parse_govulncheck(gv, root)], ["P1", "P3"])
        dn = {"projects": [{"path": "a.csproj", "frameworks": [{"topLevelPackages": [{"id": "P", "resolvedVersion": "1.0",
              "vulnerabilities": [{"severity": "High", "advisoryurl": "https://github.com/advisories/GHSA-1"}]}]}]}]}
        self.assertEqual(sa.parse_dotnet(json.dumps(dn), root)[0]["snippet"], "P@1.0 GHSA-1")
        pn = {"advisories": {"9": {"module_name": "m", "severity": "critical", "vulnerable_versions": "<2", "title": "t", "github_advisory_id": "GHSA-2"}}}
        self.assertEqual(sa.parse_pnpm_audit(json.dumps(pn), root)[0]["sev"], "P0")
        sg = {"results": [{"check_id": "r.my-rule", "path": "a.py", "start": {"line": 3},
                           "extra": {"message": "m", "severity": "ERROR", "lines": "x = 1"}}]}
        self.assertEqual(sa.parse_semgrep(json.dumps(sg), root)[0]["rule"], "sg-my-rule")

    def test_offline_skips_scanners_that_use_a_network(self):
        res = run_collect(self.root, offline=True, which=lambda n: "/x/" + n, runner=fake_runner({"gitleaks": (0, "[]", "")}))
        st = {s["name"]: s for s in res["scanners"]}
        self.assertEqual(st["gitleaks"]["state"], "ran")
        self.assertEqual(st["npm audit"]["state"], "not run")
        self.assertIn("--offline", st["npm audit"]["detail"])

    def test_network_use_is_stated_and_semgrep_uses_only_local_rules(self):
        res = run_collect(self.root, which=lambda n: "/x/" + n if n == "npm" else None,
                          runner=fake_runner({"npm audit": (0, '{"vulnerabilities": {}}', "")}))
        self.assertIn("network: sends package names and versions", sa.render(res))
        st = {s["name"]: s for s in res["scanners"]}
        self.assertEqual(st["semgrep"]["state"], "n/a")
        self.assertIn("registry rules are not used", st["semgrep"]["detail"])
        (self.root / ".audit" / "semgrep").mkdir(parents=True)
        calls = []
        run_collect(self.root, which=lambda n: "/x/" + n if n == "semgrep" else None,
                    runner=fake_runner({"semgrep": (0, '{"results": []}', "")}, calls))
        cmd = calls[0]
        self.assertIn("--metrics=off", cmd)
        self.assertNotIn("auto", cmd)
        self.assertTrue(any(c.replace("\\", "/").endswith(".audit/semgrep") for c in cmd))

    def test_nothing_is_installed_and_no_trivy(self):
        calls = []
        run_collect(self.root, which=lambda n: "/x/" + n, runner=fake_runner({}, calls))
        flat = " ".join(" ".join(c) for c in calls)
        for bad in ("install", "trivy", "--config auto", "p/"):
            self.assertNotIn(bad, flat)


class BaselineTests(Base):
    def scan_json(self):
        res = run_collect(self.root)
        p = self.root.parent / "last.json"
        p.write_text(json.dumps(res), encoding="utf-8")
        return res, p

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = sa.main(list(args), which=no_tools)
        return rc, out.getvalue(), err.getvalue()

    def test_baseline_hides_reviewed_findings_and_shows_new_or_changed(self):
        res, p = self.scan_json()
        ids = [f["id"] for f in res["findings"] if f["rule"] == "sql-concat"]
        self.assertEqual(self.cli("baseline", "--root", str(self.root), "--json", str(p), "--id", ids[0],
                                  "--status", "dismissed", "--reason", "internal tool")[0], 0)
        self.assertFalse((self.root / ".audit").exists(), "no --yes, no write")
        rc, out, _ = self.cli("baseline", "--root", str(self.root), "--json", str(p), "--id", ids[0],
                              "--status", "dismissed", "--reason", "internal tool", "--yes")
        self.assertEqual(rc, 0)
        self.assertEqual([x.name for x in (self.root / ".audit").iterdir()], ["security-baseline.json"])
        after = run_collect(self.root)
        self.assertEqual(after["findings_total"], res["findings_total"])
        self.assertNotIn(ids[0], {f["id"] for f in after["findings"]})
        self.assertEqual(after["baseline"]["known"]["dismissed"], 1)
        # the snippet changes: a new ID, tagged changed, and the old entry is stale
        p2 = self.root / "src" / "server.js"
        p2.write_text(p2.read_text().replace("req.params.id, (e", "req.params.id + '', (e"), encoding="utf-8")
        again = run_collect(self.root)
        ch = [f for f in again["findings"] if f["rule"] == "sql-concat"]
        self.assertEqual([f.get("tag") for f in ch], ["changed"])
        self.assertEqual(again["baseline"]["stale"], [ids[0]])

    def test_entry_without_reason_hides_nothing(self):
        res = run_collect(self.root)
        i = res["findings"][0]["id"]
        (self.root / ".audit").mkdir()
        (self.root / ".audit" / "security-baseline.json").write_text(
            json.dumps({"reviewed": [{"id": i, "status": "dismissed", "reason": " "}]}), encoding="utf-8")
        after = run_collect(self.root)
        self.assertIn(i, {f["id"] for f in after["findings"]})
        self.assertTrue(after["baseline"]["problems"])

    def test_baseline_refuses_an_unknown_id_and_a_missing_reason(self):
        _, p = self.scan_json()
        rc, _, err = self.cli("baseline", "--root", str(self.root), "--json", str(p), "--id", "nope-1",
                              "--status", "dismissed", "--reason", "x", "--yes")
        self.assertEqual(rc, 2)
        self.assertIn("not in the last scan", err)
        rc, _, err = self.cli("baseline", "--root", str(self.root), "--json", str(p), "--id", "nope-1",
                              "--status", "dismissed", "--reason", " ", "--yes")
        self.assertEqual(rc, 2)


class RatchetTests(Base):
    def cli(self, *extra, yes=True):
        a = ["add-rule", "--root", str(self.root), "--id", "proj-role-header", "--sev", "P1",
             "--msg", "Role taken from a request header.", "--file", "src/lib/auth.js",
             "--sample", "return req.headers['x-role'] === 'admin'", "--ext", "js"] + list(extra)
        if yes:
            a.append("--yes")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = sa.main(a, which=no_tools)
        return rc, out.getvalue(), err.getvalue()

    def test_confirmed_discovery_becomes_a_rule_the_next_run_finds_without_the_model(self):
        self.assertEqual(run_collect(self.root)["rules"]["project"], 0)
        self.assertFalse([f for f in run_collect(self.root)["findings"] if f["file"] == "src/lib/auth.js"])
        rc, _, err = self.cli("--re", r"req\.headers\[['\"]x-role['\"]\]")
        self.assertEqual(rc, 0, err)
        self.assertEqual([x.name for x in (self.root / ".audit").iterdir()], ["security-rules.json"])
        res = run_collect(self.root)
        self.assertEqual(res["rules"]["project"], 1)
        hit = [f for f in res["findings"] if f["rule"] == "proj-role-header"]
        self.assertEqual([f["file"] for f in hit], ["src/lib/auth.js"])

    def test_dry_run_without_yes_writes_nothing(self):
        rc, out, _ = self.cli("--re", r"req\.headers\[['\"]x-role['\"]\]", yes=False)
        self.assertEqual(rc, 0)
        self.assertIn("dry run", out)
        self.assertFalse((self.root / ".audit").exists())

    def test_bad_rules_are_refused(self):
        self.assertEqual(self.cli("--re", "([")[0], 2)
        self.assertEqual(self.cli("--re", r"NEVER-MATCHES")[0], 2)
        for i in range(30):
            (self.root / "src" / f"m{i}.js").write_text("return req.headers['x-role'] === 'admin'\n", encoding="utf-8")
        rc, _, err = self.cli("--re", r"req\.headers")
        self.assertEqual(rc, 2)
        self.assertIn("too broad", err)

    def test_bad_project_rule_is_listed_and_the_run_goes_on(self):
        (self.root / ".audit").mkdir()
        (self.root / ".audit" / "security-rules.json").write_text(
            json.dumps({"rules": [{"id": "proj-x", "sev": "P1", "re": "(["}]}), encoding="utf-8")
        res = run_collect(self.root)
        self.assertEqual(len(res["rule_errors"]), 1)
        self.assertTrue(res["findings"])

    def test_rule_id_must_be_a_project_id(self):
        out = io.StringIO()
        with contextlib.redirect_stderr(out):
            rc = sa.main(["add-rule", "--root", str(self.root), "--id", "sql-concat", "--sev", "P1", "--msg", "m",
                          "--file", "a", "--sample", "a", "--re", "a", "--yes"], which=no_tools)
        self.assertEqual(rc, 2)

    def test_write_stays_inside_the_audit_folder(self):
        with self.assertRaises(ValueError):
            ac.write_audit_file(self.root, "../x", "rules", {})


class DiscoverTests(Base):
    def test_scope_is_capped_and_the_same_each_run(self):
        for i in range(40):
            (self.root / "src" / "routes" / f"r{i:02}.js").write_text("router.get('/a', h);\n", encoding="utf-8")
        a = run_collect(self.root, discover=True)["discover"]
        b = run_collect(self.root, discover=True)["discover"]
        self.assertEqual(a, b)
        self.assertLessEqual(a["picked"], 20)
        self.assertGreater(a["candidates"], 20)
        self.assertLessEqual(a["bytes"], 150_000)


class FileCapTests(Base):
    def test_cap_hit_is_said_at_the_top(self):
        res = run_collect(self.root, max_files=3)
        self.assertGreater(res["skipped"]["limit"], 0)
        text = sa.render(res)
        self.assertIn("PARTIAL SCAN", text.splitlines()[1])
        self.assertIn("--max-files", text)

    def test_no_cap_no_banner(self):
        self.assertNotIn("PARTIAL SCAN", sa.render(run_collect(self.root)))

    def test_delivery_folder_is_skipped(self):
        d = self.root / ".delivery" / "ci-install-base"
        d.mkdir(parents=True)
        (d / "x.js").write_text("eval(req.query.x)\n")
        files, _ = ac.walk_files(self.root)
        self.assertFalse([f for f in files if f.startswith(".delivery")])


class NoNetworkTests(Base):
    def test_the_scripts_open_no_connection(self):
        for name in ("security_audit.py", "audit_common.py"):
            src = (HERE.parent / "scripts" / name).read_text()
            for mod in ("urllib", "socket", "http.client", "requests", "ftplib", "smtplib"):
                self.assertNotIn(f"import {mod}", src, f"{name} imports {mod}")
        real = socket.socket

        def boom(*a, **k):
            raise AssertionError("network used")
        socket.socket = boom
        try:
            run_collect(self.root, discover=True)
        finally:
            socket.socket = real


if __name__ == "__main__":
    unittest.main()
