"""DL545: the installer records existing test cost findings as a dated baseline; strict fails only on new ones."""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import _helpers  # noqa: F401
import delivery_ci_install as INS

DELIVERY = Path(__file__).resolve().parent.parent / "templates" / "shared" / "scripts" / "delivery"
spec = importlib.util.spec_from_file_location("test_cost_lint_dl545", DELIVERY / "test_cost_lint.py")
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

WAIT = "await page.waitFor" + "Timeout(500);\n"  # split so the repo's own lint does not see a wait here
NESTED = "for (const a of [1, 2]) {\n  for (const b of [3]) {\n    test('x', () => {});\n  }\n}\n"


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.put(".delivery/config.json", "{}")  # strict by default
        # CI sets GITHUB_BASE_REF; these temporary repos have no origin, so the lint must fall back to HEAD.
        os.environ["GITHUB_BASE_REF"] = "main"
        self.addCleanup(os.environ.pop, "GITHUB_BASE_REF", None)

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def lint(self, *extra):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = L.main(["--root", str(self.root), *extra])
        return code, out.getvalue()

    def baseline(self):
        return json.loads((self.root / L.BASELINE).read_text(encoding="utf-8"))


class LintBaseline(Base):
    def test_covered_findings_pass_strict_and_new_ones_fail(self):
        self.put("a.spec.ts", WAIT + NESTED)
        L.write_baseline(self.root, L.baseline_entries(self.root), "9.9.9")
        data = self.baseline()
        self.assertEqual(data["plugin_version"], "9.9.9")
        self.assertEqual(sorted(e["rule"] for e in data["findings"]), ["TC-1", "TC-2"])
        self.assertTrue(all(set(e) == {"file", "rule", "fingerprint"} for e in data["findings"]))
        code, out = self.lint()
        self.assertEqual(code, 0, out)
        self.assertIn("2 existing finding(s) covered", out)
        self.put("b.spec.ts", WAIT)
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("b.spec.ts:1: TC-2", out)
        self.assertNotIn("a.spec.ts:1: TC-2", out)

    def test_fingerprint_ignores_line_numbers(self):
        self.put("a.spec.ts", WAIT)
        L.write_baseline(self.root, L.baseline_entries(self.root))
        self.put("a.spec.ts", "// a new first line\n\n    " + WAIT)
        self.assertEqual(self.lint()[0], 0)

    def test_each_entry_covers_one_finding(self):
        self.put("a.spec.ts", WAIT)
        L.write_baseline(self.root, L.baseline_entries(self.root))
        self.put("a.spec.ts", WAIT + WAIT)
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertEqual(out.count("TC-2"), 1)

    def test_changed_line_loses_cover(self):
        git(self.root, "init", "-q")
        git(self.root, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "--allow-empty", "-m", "base")
        self.put("a.spec.ts", "const x = 1;\n" + WAIT)
        L.write_baseline(self.root, L.baseline_entries(self.root))
        git(self.root, "add", "-A")
        git(self.root, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "-m", "tests")
        self.assertEqual(self.lint()[0], 0)
        self.put("a.spec.ts", "const x = 2;\n" + WAIT)  # the finding's own line is untouched
        self.assertEqual(self.lint()[0], 0)
        self.put("a.spec.ts", "const x = 2;\n" + WAIT.replace(";\n", ";  \n"))  # same fingerprint, but changed
        code, out = self.lint()
        self.assertEqual(code, 1, out)
        self.assertIn("a.spec.ts:2: TC-2", out)
        git(self.root, "add", "-A")
        git(self.root, "-c", "user.email=a@b", "-c", "user.name=a", "commit", "-q", "-m", "edit")
        self.assertEqual(self.lint("--base", "HEAD~1")[0], 1)
        self.assertEqual(self.lint("--base", "HEAD")[0], 0)

    def test_stale_entries_reported_and_pruned_never_added(self):
        self.put("a.spec.ts", WAIT)
        L.write_baseline(self.root, L.baseline_entries(self.root))
        self.put("a.spec.ts", "const ok = 1;\n")
        code, out = self.lint()
        self.assertEqual(code, 0)
        self.assertIn("1 entry match no finding and can be removed", out)
        self.put("b.spec.ts", WAIT)
        self.assertEqual(L.prune_baseline(self.root), (0, 1))
        self.assertEqual(self.baseline()["findings"], [])
        self.assertEqual(self.lint()[0], 1)

    def test_file_mode_uses_the_baseline(self):
        self.put("a.spec.ts", WAIT)
        L.write_baseline(self.root, L.baseline_entries(self.root))
        code, out = self.lint("--file", str(self.root / "a.spec.ts"))
        self.assertEqual(code, 0)
        self.assertNotIn("can be removed", out)


class InstallerBaseline(Base):
    def run_ins(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            INS.main([*argv, "--track", "ts", "--root", str(self.root)])
        return out.getvalue()

    def mine(self):
        return sorted(e["rule"] for e in self.baseline()["findings"] if e["file"].endswith(".spec.ts"))

    def test_install_records_and_update_only_shrinks(self):
        self.put("a.spec.ts", WAIT + NESTED)
        out = self.run_ins("install", "--dry-run")
        self.assertRegex(out, r"test-cost baseline: would record \d+ existing finding\(s\)")
        self.assertFalse((self.root / L.BASELINE).exists())
        out = self.run_ins("install")
        data = self.baseline()
        n = len(data["findings"])
        self.assertIn("test-cost baseline: %d existing finding(s) recorded in scripts/delivery/test-cost-baseline.json;"
                      " strict applies to new code" % n, out)
        self.assertEqual(data["plugin_version"], INS.plugin_version())
        self.assertRegex(data["date"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(self.mine(), ["TC-1", "TC-2"])
        self.assertEqual(self.lint()[0], 0)
        self.put("a.spec.ts", NESTED)
        self.put("b.spec.ts", WAIT)  # a new finding after install is never added
        out = self.run_ins("update")
        self.assertIn("test-cost baseline: %d existing finding(s) in scripts/delivery/test-cost-baseline.json; "
                      "1 fixed entry removed" % (n - 1), out)
        self.assertEqual(self.mine(), ["TC-1"])
        code, out = self.lint()
        self.assertEqual(code, 1)
        self.assertIn("b.spec.ts:1: TC-2", out)

    def test_update_writes_the_first_baseline_when_absent(self):
        self.run_ins("install")
        os.remove(self.root / L.BASELINE)
        self.put("a.spec.ts", WAIT)
        out = self.run_ins("update")
        self.assertRegex(out, r"test-cost baseline: \d+ existing finding\(s\) recorded")
        self.assertEqual(self.mine(), ["TC-2"])

    def test_install_keeps_an_existing_baseline(self):
        self.run_ins("install")
        self.put("a.spec.ts", WAIT)
        out = self.run_ins("install")
        self.assertIn("(kept)", out)
        self.assertEqual(self.mine(), [])


if __name__ == "__main__":
    unittest.main()
