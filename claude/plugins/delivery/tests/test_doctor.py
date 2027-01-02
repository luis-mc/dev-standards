import io
import json
import os
import sys
import tempfile
import unittest
import zoneinfo
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from _helpers import L, make_root
import delivery_doctor as D
import delivery_config as C


def stub_gh(rc):
    d = Path(tempfile.mkdtemp(prefix="ghstub-"))
    (d / "gh.py").write_text("import sys\nsys.exit(%d)\n" % rc)
    return str(d / "gh.py")


def enabled_root(cfg=None, plugin_id="luismc-delivery@dev-standards"):
    root = make_root(cfg if cfg is not None else {})
    (root / ".claude").mkdir()
    (root / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {plugin_id: True}}))
    return root


def run(root, gh_rc=0, home=None):
    env = {"DELIVERY_GH": stub_gh(gh_rc), "HOME": home or tempfile.mkdtemp(), "USERPROFILE": home or tempfile.mkdtemp()}
    with mock.patch.dict(os.environ, env):
        return {r["check"]: r for r in D.run_checks(str(root))}


class DoctorTests(unittest.TestCase):
    def test_all_ok(self):
        res = run(enabled_root({"tz": "Europe/Lisbon"}))
        self.assertTrue(all(r["ok"] for r in res.values()), res)
        self.assertEqual(set(res), {"config", "gh", "tz", "hooks", "ledger", "ci", "stack", "stale-prs-branches", "workflow-guards"})

    def test_invalid_config_fails(self):
        res = run(enabled_root({"enforcement": {"mode": "stop"}}))
        self.assertFalse(res["config"]["ok"])
        self.assertIn("enforcement.mode", res["config"]["detail"])

    def test_gh_not_signed_in_fails(self):
        res = run(enabled_root(), gh_rc=1)
        self.assertFalse(res["gh"]["ok"])
        self.assertIn("gh auth login", res["gh"]["detail"])

    def test_gh_missing_fails(self):
        root = enabled_root()
        with mock.patch.dict(os.environ, {"DELIVERY_GH": "/nonexistent/gh"}):
            self.assertFalse({r["check"]: r for r in D.run_checks(str(root))}["gh"]["ok"])

    def test_bad_tz_fails_loudly_not_utc(self):
        res = run(enabled_root({"tz": "Mars/Base"}))
        self.assertFalse(res["tz"]["ok"])
        self.assertIn("tzdata", res["tz"]["detail"])

    def test_missing_tzdata_fails_for_a_real_zone_but_utc_still_works(self):
        err = zoneinfo.ZoneInfoNotFoundError("No time zone found with key Europe/Lisbon")
        with mock.patch("zoneinfo.ZoneInfo", side_effect=err):
            self.assertFalse(run(enabled_root({"tz": "Europe/Lisbon"}))["tz"]["ok"])
            self.assertTrue(run(enabled_root({"tz": "UTC"}))["tz"]["ok"])

    def test_tz_match_warns_when_the_manifest_zone_differs(self):
        # DL-66 (DS320, RD-E9): one zone; a different manifest `timezone` warns and never fails
        root = enabled_root({"tz": "Europe/Lisbon"})
        (root / "docs" / "project").mkdir(parents=True)
        mf = root / "docs" / "project" / "manifest.json"
        mf.write_text(json.dumps({"timezone": "Europe/Paris"}))
        row = run(root)["tz-match"]
        self.assertTrue(row["ok"])
        self.assertIn("WARN DL-66", row["detail"])
        self.assertIn("Europe/Paris", row["detail"])
        mf.write_text(json.dumps({"timezone": "Europe/Lisbon"}))
        self.assertNotIn("tz-match", run(root))

    def test_ledger_owner_tz_warns_on_stderr_before_falling_back(self):
        L._TZ_WARNED.clear()
        err = io.StringIO()
        with mock.patch("zoneinfo.ZoneInfo", side_effect=zoneinfo.ZoneInfoNotFoundError("x")), redirect_stderr(err):
            tz = L.owner_tz(cfg={"tz": "Europe/Lisbon"})
            L.owner_tz(cfg={"tz": "Europe/Lisbon"})
        self.assertEqual(tz, L.timezone.utc)
        self.assertEqual(err.getvalue().count("cannot be loaded"), 1)
        self.assertIn("tzdata", err.getvalue())

    def test_hooks_need_plugin_enabled(self):
        res = run(make_root({}))
        self.assertFalse(res["hooks"]["ok"])
        self.assertIn("enabledPlugins", res["hooks"]["detail"])
        home = tempfile.mkdtemp()
        (Path(home) / ".claude").mkdir()
        (Path(home) / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"luismc-delivery@x": True}}))
        self.assertTrue(run(make_root({}), home=home)["hooks"]["ok"])
        off = enabled_root()
        (off / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"luismc-delivery@x": False}}))
        self.assertFalse(run(off)["hooks"]["ok"])

    def test_hooks_note_project_rule_wins_when_no_attribution(self):
        on = run(enabled_root({"no_attribution": True}))["hooks"]
        self.assertTrue(on["ok"])
        self.assertIn("project rule wins", on["detail"])
        off = run(enabled_root({"no_attribution": False}))["hooks"]
        self.assertNotIn("project rule wins", off["detail"])

    def test_hooks_json_missing_script_fails(self):
        root = enabled_root()
        with mock.patch.object(D, "HOOK_SCRIPTS", ("hook_nope.py",)):
            self.assertFalse(run(root)["hooks"]["ok"])

    def test_ledger_unwritable_or_corrupt_fails(self):
        root = enabled_root()
        (root / ".delivery" / "ledger.json").write_text("{nope")
        self.assertFalse(run(root)["ledger"]["ok"])
        (root / ".delivery" / "ledger.json").write_text("{}")
        self.assertTrue(run(root)["ledger"]["ok"])
        with mock.patch("tempfile.mkstemp", side_effect=PermissionError("denied")):
            res = run(root)
        self.assertFalse(res["ledger"]["ok"])
        self.assertIn("not writable", res["ledger"]["detail"])

    def test_same_tree_check_needs_the_step_and_the_script(self):
        # DL453: an installed ci.yml with the decide job must run same_tree_pass.py, and the script must exist.
        plugin = Path(D.PLUGIN)
        good = (plugin / "adapters/github-actions/go/workflows/ci.yml").read_text(encoding="utf-8")
        root = make_root({})
        self.assertIsNone(D.check_same_tree(str(root), {}), "no workflows: no row")
        (root / ".github" / "workflows").mkdir(parents=True)
        (root / ".github" / "workflows" / "other.yml").write_text("on: push\n")
        self.assertIsNone(D.check_same_tree(str(root), {}), "no delivery CI workflow: no row")
        (root / ".github" / "workflows" / "ci.yml").write_text(good, encoding="utf-8")
        ok, detail, _ = D.check_same_tree(str(root), {})
        self.assertFalse(ok)
        self.assertIn("same_tree_pass.py is missing", detail)
        (root / "scripts" / "delivery").mkdir(parents=True, exist_ok=True)
        (root / "scripts" / "delivery" / "same_tree_pass.py").write_text("")
        ok, detail, _ = D.check_same_tree(str(root), {})
        self.assertTrue(ok, detail)
        (root / ".github" / "workflows" / "ci.yml").write_text(
            good.replace("python3 scripts/delivery/same_tree_pass.py", "true"), encoding="utf-8")
        ok, detail, _ = D.check_same_tree(str(root), {})
        self.assertFalse(ok)
        self.assertIn("does not run scripts/delivery/same_tree_pass.py", detail)
        self.assertIn("same-tree", dict(D.CHECKS))

    def test_secret_scan_check_needs_the_nightly_full_scan_and_the_script(self):
        # DL592: a workflow that scans only the added commits needs a scheduled full-history scan and the script.
        plugin = Path(D.PLUGIN)
        ci = (plugin / "adapters/github-actions/go/workflows/ci.yml").read_text(encoding="utf-8")
        full = (plugin / "adapters/github-actions/shared/workflows/secret-scan-full.yml").read_text(encoding="utf-8")
        root = make_root({})
        self.assertIsNone(D.check_secret_scan(str(root), {}), "no workflows: no row")
        wf = root / ".github" / "workflows"
        wf.mkdir(parents=True)
        (wf / "other.yml").write_text("on: push\n")
        self.assertIsNone(D.check_secret_scan(str(root), {}), "no range scan: no row")
        (wf / "ci.yml").write_text(ci, encoding="utf-8")
        ok, detail, _ = D.check_secret_scan(str(root), {})
        self.assertFalse(ok)
        self.assertIn("no workflow runs a full-history gitleaks scan on a schedule", detail)
        self.assertIn("scripts/delivery/secret_scan_range.py is missing", detail)
        (wf / "secret-scan-full.yml").write_text(full, encoding="utf-8")
        (root / "scripts" / "delivery").mkdir(parents=True)
        (root / "scripts" / "delivery" / "secret_scan_range.py").write_text("")
        ok, detail, _ = D.check_secret_scan(str(root), {})
        self.assertTrue(ok, detail)
        # a full scan with no schedule, or a range-only one, does not count
        (wf / "secret-scan-full.yml").write_text(full.replace("  schedule:\n    - cron: '45 2 * * *'\n", ""), encoding="utf-8")
        ok, detail, _ = D.check_secret_scan(str(root), {})
        self.assertFalse(ok)
        (wf / "secret-scan-full.yml").write_text(full.replace('--log-opts="HEAD"', '--log-opts="a..b"'), encoding="utf-8")
        self.assertFalse(D.check_secret_scan(str(root), {})[0])
        self.assertIn("secret-scan", dict(D.CHECKS))

    def test_cli_exit_codes_and_output(self):
        root = enabled_root({"tz": "Mars/Base"})
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"DELIVERY_GH": stub_gh(0)}), redirect_stdout(buf):
            self.assertEqual(D.main(["self-check", "--root", str(root)]), 1)
        self.assertIn("FAIL tz", buf.getvalue())
        with redirect_stderr(io.StringIO()):
            self.assertEqual(D.main(["--root", tempfile.mkdtemp()]), 2)
        ok = enabled_root({"tz": "Europe/Lisbon"})
        buf = io.StringIO()
        with mock.patch.dict(os.environ, {"DELIVERY_GH": stub_gh(0)}), redirect_stdout(buf):
            self.assertEqual(D.main(["--root", str(ok), "--json"]), 0)
        self.assertTrue(json.loads(buf.getvalue())["ok"])


if __name__ == "__main__":
    unittest.main()
