#!/usr/bin/env python3
"""Tests for scripts/performance_audit.py (DL608). Fixtures only: no network, ruff is faked.
The fixture project has planted bugs and false-positive traps (a query outside the loop,
a fixed list, cursor paging, a one-off script, test code, bounded caches, calls with the
timeout on a later line)."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))
import audit_common as ac  # noqa: E402
import performance_audit as pa  # noqa: E402
from test_security_audit import fake_runner, no_tools  # noqa: E402

FIX = HERE / "fixtures"
PROJECT = FIX / "performance_project"

# (rule, file) the rules must find in the fixture project
PLANTED = {
    ("n-plus-one", "src/routes/orders.js"), ("n-plus-one", "app/service.py"),
    ("http-in-loop", "app/service.py"), ("sequential-awaits", "src/routes/orders.js"),
    ("orm-find-many-no-limit", "src/routes/orders.js"), ("orm-all-no-limit", "app/service.py"),
    ("requests-no-timeout", "app/service.py"), ("io-in-transaction", "src/txn.js"),
    ("retry-unbounded", "src/worker.js"), ("db-polling", "src/worker.js"),
    ("db-pool-default-size", "src/db.js"), ("db-client-no-timeouts", "src/db.js"),
    ("global-cache-no-eviction-js", "src/cache.js"), ("blocking-io", "src/routes/report.js"),
    ("fk-without-index", "prisma/schema.prisma"), ("fk-without-index", "db/schema.sql"),
    ("blocking-third-party-script", "public/index.html"), ("img-no-dimensions", "public/index.html"),
    ("runtime-css-in-js", "package.json"), ("no-compression-signal", "(project)"), ("no-cache-signal", "(project)"),
}


def make_project():
    d = Path(tempfile.mkdtemp(prefix="perfaudit-"))
    root = d / "proj"
    shutil.copytree(PROJECT, root)
    (root / "public" / "hero.jpg").write_bytes(b"\xff\xd8" + b"0" * 400_000)
    (root / "public" / "huge.png").write_bytes(b"\x89PNG" + b"0" * 1_200_000)
    (root / "public" / "small.png").write_bytes(b"\x89PNG" + b"0" * 1_000)
    (root / "fixtures").mkdir()
    (root / "fixtures" / "skip.js").write_text("for (const x of xs) { await db.query(x); }\n", encoding="utf-8")
    (root / "node_modules").mkdir()
    (root / "node_modules" / "x.js").write_text("for (const x of xs) { await db.query(x); }\n", encoding="utf-8")
    return root


def run_collect(root, **kw):
    kw.setdefault("which", no_tools)
    return pa.collect(root, **kw)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = make_project()
        self.addCleanup(shutil.rmtree, self.root.parent, True)

    def pairs(self, res):
        return {(f["rule"], f["file"]) for f in res["findings"]}

    def hits(self, res, rule, file):
        return [f for f in res["findings"] if f["rule"] == rule and f["file"] == file]


class RuleTests(unittest.TestCase):
    def test_every_rule_matches_its_bad_sample_and_not_its_ok_sample(self):
        data = json.loads(pa.RULES_FILE.read_text())
        rules, errs = ac.compile_rules(data["rules"], "built-in")
        samples = json.loads((FIX / "performance_rule_samples.json").read_text())
        self.assertEqual(errs, [])
        self.assertEqual({r["id"] for r in rules}, set(samples))
        tmp = Path(tempfile.mkdtemp(prefix="perfrule-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for r in rules:
            ext = "txt" if r["ext"] == "*" else sorted(r["ext"])[0]
            for kind in ("bad", "ok"):
                (tmp / f"{kind}.{ext}").write_text(samples[r["id"]][kind] + "\n", encoding="utf-8")
                hits, _ = ac.scan_rules(tmp, [f"{kind}.{ext}"], [r])
                self.assertEqual(bool(hits), kind == "bad", f"{r['id']} {kind}")
            self.assertTrue(r["msg"] and r["map"], r["id"])

    def test_no_message_promises_a_gain(self):
        blob = (pa.RULES_FILE.read_text() + (HERE.parent / "scripts" / "performance_audit.py").read_text()).lower()
        for bad in ("faster", "saves", "speed-up", "speedup", "x faster", "% less", "ms faster"):
            self.assertNotIn(bad, blob.replace("not measured", ""), bad)


class CollectTests(Base):
    def test_finds_the_planted_problems(self):
        res = run_collect(self.root)
        missing = PLANTED - self.pairs(res)
        self.assertFalse(missing, missing)

    def test_false_positive_traps_are_not_reported(self):
        res = run_collect(self.root)
        hit_lines = {f["line"] for f in res["findings"] if f["file"] == "src/routes/orders.js"}
        src = (self.root / "src/routes/orders.js").read_text().splitlines()
        # batch query outside the loop, fixed list, cursor paging, dependent chain, take on a later line
        for trap in ("o.customer = byId.get", "out[s] = await prisma.order.count", "const page = await prisma.order.findMany",
                     "id: order.customerId", "id: customer.addressId", "orderBy: { createdAt"):
            line = next(i for i, l in enumerate(src, 1) if trap in l)
            self.assertFalse({line - 1, line, line + 1} & hit_lines - {9, 18, 57, 73, 74}, trap)
        self.assertEqual(len(self.hits(res, "n-plus-one", "src/routes/orders.js")), 2)
        self.assertEqual(len(self.hits(res, "sequential-awaits", "src/routes/orders.js")), 1)
        self.assertEqual(len(self.hits(res, "orm-find-many-no-limit", "src/routes/orders.js")), 1)
        self.assertEqual(self.hits(res, "orm-find-many-no-limit", "src/routes/orders.js")[0]["line"], 73)
        self.assertEqual(len(self.hits(res, "n-plus-one", "app/service.py")), 1)
        for rule, file in (("requests-no-timeout", "app/service.py"), ("orm-all-no-limit", "app/service.py")):
            self.assertEqual([f["line"] for f in self.hits(res, rule, file)].__len__(), 1, rule)
        fs = {f["file"] for f in res["findings"]}
        for quiet in ("src/db_ok.js", "src/cache_ok.js", "scripts/seed.js", "tests/orders.test.js", "src/util.js"):
            self.assertNotIn(quiet, fs)
        self.assertFalse([f for f in fs if f.startswith(("fixtures/", "node_modules/"))])
        self.assertEqual(len(self.hits(res, "io-in-transaction", "src/txn.js")), 1)
        self.assertEqual(len(self.hits(res, "retry-unbounded", "src/worker.js")), 1)
        self.assertEqual(len(self.hits(res, "fk-without-index", "db/schema.sql")), 1)
        self.assertEqual(self.hits(res, "fk-without-index", "db/schema.sql")[0]["snippet"], "table invoices: order_id")
        self.assertEqual(len(self.hits(res, "fk-without-index", "prisma/schema.prisma")), 1)
        self.assertEqual(len(self.hits(res, "img-no-dimensions", "public/index.html")), 1)
        self.assertEqual(len(self.hits(res, "blocking-third-party-script", "public/index.html")), 1)
        self.assertEqual(res["one_off_skipped"], 1)

    def test_heavy_assets_by_size(self):
        res = run_collect(self.root)
        a = {f["file"]: f for f in res["findings"] if f["rule"] == "asset-heavy"}
        self.assertEqual(set(a), {"public/hero.jpg", "public/huge.png"})
        self.assertEqual((a["public/hero.jpg"]["sev"], a["public/huge.png"]["sev"]), ("P2", "P1"))
        self.assertIn("KB", a["public/hero.jpg"]["snippet"])
        # the ID comes from the name, so a re-saved image keeps it
        (self.root / "public" / "hero.jpg").write_bytes(b"\xff\xd8" + b"1" * 450_000)
        b = {f["file"]: f for f in run_collect(self.root)["findings"] if f["rule"] == "asset-heavy"}
        self.assertEqual(a["public/hero.jpg"]["id"], b["public/hero.jpg"]["id"])

    def test_project_signals_go_when_the_repository_shows_the_setting(self):
        (self.root / "src" / "mw.js").write_text(
            "app.use(compression());\nres.set('Cache-Control', 'public, max-age=60');\n", encoding="utf-8")
        got = self.pairs(run_collect(self.root))
        self.assertNotIn(("no-compression-signal", "(project)"), got)
        self.assertNotIn(("no-cache-signal", "(project)"), got)

    def test_no_server_no_project_signal(self):
        (self.root / "src" / "server.js").unlink()
        got = self.pairs(run_collect(self.root))
        self.assertNotIn(("no-compression-signal", "(project)"), got)

    def test_blocking_io_is_p2_in_request_paths_and_not_listed_in_tooling(self):
        (self.root / "scripts" / "build.js").write_text("const a = fs.readFileSync('x');\n", encoding="utf-8")
        (self.root / "src" / "boot.js").write_text("const express = require('express');\nconst a = fs.readFileSync('x');\n", encoding="utf-8")
        (self.root / "src" / "kit.mjs").write_text("const a = fs.readFileSync('x');\n", encoding="utf-8")
        res = run_collect(self.root)
        b = {f["file"]: f["sev"] for f in res["findings"] if f["rule"] == "blocking-io"}
        self.assertEqual(b, {"src/routes/report.js": "P2", "src/boot.js": "P3"})
        self.assertEqual(res["blocking_io_skipped"], 2)
        self.assertIn("2 blocking-IO call(s) not listed", pa.render(res))

    def test_ids_hold_no_line_number_and_survive_moved_code(self):
        before = {f["id"]: f for f in run_collect(self.root)["findings"]}
        p = self.root / "src" / "routes" / "orders.js"
        p.write_text("\n\n\n// moved down\n" + p.read_text(), encoding="utf-8")
        after = {f["id"]: f for f in run_collect(self.root)["findings"]}
        self.assertEqual(set(before), set(after))
        k = next(i for i in before if i.startswith("n-plus-one") and before[i]["file"].endswith("orders.js"))
        self.assertNotEqual(before[k]["line"], after[k]["line"])

    def test_same_input_gives_the_same_output_in_severity_order(self):
        a, b = run_collect(self.root, discover=True), run_collect(self.root, discover=True)
        a.pop("seconds"), b.pop("seconds")
        self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))
        self.assertEqual(pa.render(a), pa.render(b))
        sevs = [f["sev"] for f in a["findings"]]
        self.assertEqual(sevs, sorted(sevs))

    def test_output_is_bounded(self):
        for i in range(60):
            (self.root / "src" / f"q{i}.js").write_text(f"async function f{i}(xs) {{ for (const x of xs) {{ await db.query(x + {i}); }} }}\n", encoding="utf-8")
        res = run_collect(self.root)
        text = pa.render(res, limit=10)
        self.assertLess(len(text), 14000)
        self.assertIn("more not shown", text)

    def test_the_output_says_nothing_is_measured_and_lists_what_was_not_checked(self):
        text = pa.render(run_collect(self.root))
        self.assertIn("nothing here is a measurement", text)
        self.assertIn("## not checked by this script", text)
        self.assertIn("missing indexes: only foreign keys are checked", text)
        self.assertIn("did not run is NOT a clean result", text)

    def test_stack_detection(self):
        self.assertEqual(run_collect(self.root)["stack"], ["express", "node", "pg", "prisma", "styled-components"])

    def test_discover_scope_is_capped_and_the_same_each_run(self):
        a = run_collect(self.root, discover=True)["discover"]
        self.assertEqual(a, run_collect(self.root, discover=True)["discover"])
        names = [x["file"] for x in a["files"]]
        self.assertIn("src/routes/orders.js", names)
        self.assertNotIn("tests/orders.test.js", names)
        self.assertLessEqual(a["picked"], 20)

    def test_file_cap_is_said_at_the_top(self):
        res = run_collect(self.root, max_files=3)
        self.assertGreater(res["skipped"]["limit"], 0)
        self.assertIn("PARTIAL SCAN", pa.render(res).splitlines()[1])
        self.assertNotIn("PARTIAL SCAN", pa.render(run_collect(self.root)))


class ScannerTests(Base):
    RUFF = [{"code": "PERF401", "message": "Use a list comprehension", "filename": "", "location": {"row": 7, "column": 9}},
            {"code": "ASYNC210", "message": "Async functions should not call blocking HTTP methods", "filename": "", "location": {"row": 14, "column": 5}},
            {"code": "PERF203", "message": "try-except within a loop incurs performance overhead", "filename": "", "location": {"row": 14, "column": 12}}]

    def test_ruff_not_installed_is_not_run_never_clean(self):
        res = run_collect(self.root)
        st = {s["name"]: s for s in res["scanners"]}
        self.assertEqual(st["ruff"]["state"], "not run")
        self.assertIn("ruff is not installed", pa.render(res))

    def test_ruff_needs_python_files(self):
        shutil.rmtree(self.root / "app")
        st = {s["name"]: s for s in run_collect(self.root)["scanners"]}
        self.assertEqual(st["ruff"]["state"], "n/a")

    def test_ruff_output_is_parsed_and_the_command_is_fixed(self):
        data = [dict(d, filename=str(self.root / "app" / "service.py")) for d in self.RUFF]
        calls = []
        res = run_collect(self.root, which=lambda n: "/x/" + n,
                          runner=fake_runner({"ruff": (0, json.dumps(data), "")}, calls))
        r = {f["rule"]: f for f in res["findings"] if f["src"] == "ruff"}
        self.assertEqual({k: v["sev"] for k, v in r.items()}, {"ruff-PERF401": "P3", "ruff-ASYNC210": "P2", "ruff-PERF203": "P3"})
        self.assertEqual(r["ruff-PERF401"]["file"], "app/service.py")
        cmd = calls[0]
        for flag in ("--isolated", "--no-cache", "PERF,ASYNC", "--exit-zero"):
            self.assertIn(flag, cmd)
        self.assertNotIn("--fix", cmd)
        self.assertNotIn("install", " ".join(cmd))

    def test_failing_ruff_is_failed(self):
        res = run_collect(self.root, which=lambda n: "/x/" + n, runner=fake_runner({"ruff": (2, "", "error: bad")}))
        self.assertEqual({s["name"]: s["state"] for s in res["scanners"]}["ruff"], "failed")


class BaselineAndRuleTests(Base):
    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = pa.main(list(args), which=no_tools)
        return rc, out.getvalue(), err.getvalue()

    def test_baseline_hides_reviewed_findings_only_with_yes(self):
        res = run_collect(self.root)
        p = self.root.parent / "last.json"
        p.write_text(json.dumps(res), encoding="utf-8")
        i = next(f["id"] for f in res["findings"] if f["rule"] == "no-cache-signal")
        base = ["baseline", "--root", str(self.root), "--json", str(p), "--id", i, "--status", "dismissed", "--reason", "a CDN does it"]
        self.assertEqual(self.cli(*base)[0], 0)
        self.assertFalse((self.root / ".audit").exists())
        self.assertEqual(self.cli(*base, "--yes")[0], 0)
        self.assertEqual([x.name for x in (self.root / ".audit").iterdir()], ["performance-baseline.json"])
        after = run_collect(self.root)
        self.assertNotIn(i, {f["id"] for f in after["findings"]})
        self.assertEqual(after["baseline"]["known"]["dismissed"], 1)

    def test_confirmed_discovery_becomes_a_project_rule(self):
        (self.root / "src" / "slow.js").write_text("const r = await legacyClient.fetchAllRows(table);\n", encoding="utf-8")
        args = ["add-rule", "--root", str(self.root), "--id", "proj-fetch-all", "--sev", "P2", "--msg", "Reads a whole table.",
                "--file", "src/slow.js", "--sample", "await legacyClient.fetchAllRows(table)", "--ext", "js", "--re", r"legacyClient\.fetchAllRows\("]
        rc, out, _ = self.cli(*args)
        self.assertIn("dry run", out)
        self.assertFalse((self.root / ".audit").exists())
        self.assertEqual(self.cli(*args, "--yes")[0], 0)
        res = run_collect(self.root)
        self.assertEqual(res["rules"]["project"], 1)
        self.assertEqual([f["file"] for f in res["findings"] if f["rule"] == "proj-fetch-all"], ["src/slow.js"])
        self.assertEqual(self.cli(*args[:-2], "--re", "NEVER-MATCHES", "--yes")[0], 2)


class NoNetworkTests(unittest.TestCase):
    def test_the_script_opens_no_connection(self):
        src = (HERE.parent / "scripts" / "performance_audit.py").read_text()
        for mod in ("urllib", "socket", "http.client", "requests", "ftplib", "smtplib"):
            self.assertNotIn("import " + mod, src)


if __name__ == "__main__":
    unittest.main()
