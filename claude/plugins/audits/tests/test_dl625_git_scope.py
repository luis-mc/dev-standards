#!/usr/bin/env python3
"""DL625: the security audit reads only git-visible files, folds repeats, reports no false P0
from ignored files, and picks model-pass files by content. Skill front matter is strict YAML."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLUGIN = HERE.parent
sys.path.insert(0, str(PLUGIN / "scripts"))
import audit_common as ac  # noqa: E402
import security_audit as sa  # noqa: E402

AWS = "AKI" + "AIOSFODNN7EXAMPLE"
HAS_GIT = shutil.which("git") is not None


def git(root, *args):
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", *args],
                   check=True, capture_output=True)


def make_repo():
    d = Path(tempfile.mkdtemp(prefix="dl625-"))
    root = d / "proj"
    root.mkdir()
    git(root, "init", "-q")
    (root / ".gitignore").write_text("__pycache__/\ngenerated/\n", encoding="utf-8")
    (root / "src").mkdir()
    (root / "src" / "app.js").write_text("const x = 1;\n", encoding="utf-8")
    (root / "generated").mkdir()
    (root / "generated" / "bundle.js").write_text(f'const k = "{AWS}";\n', encoding="utf-8")
    (root / "__pycache__").mkdir()
    (root / "__pycache__" / "a.pyc").write_text(f'k="{AWS}"\n', encoding="utf-8")
    git(root, "add", ".gitignore", "src")
    return root


def no_tools(_n):
    return None


def fake_gitleaks(paths):
    """A gitleaks that reports every path it is given, as `--no-git` does for files on disk."""
    out = json.dumps([{"File": p, "StartLine": 1, "RuleID": "aws-access-token", "Description": "AWS key"} for p in paths])

    def run(cmd, cwd, timeout):
        return (0, out, "") if "gitleaks" in " ".join(cmd) else (1, "", "not faked")
    return run


@unittest.skipUnless(HAS_GIT, "git is needed")
class GitVisible(unittest.TestCase):
    def setUp(self):
        self.root = make_repo()
        self.addCleanup(shutil.rmtree, self.root.parent, True)

    def test_walk_lists_tracked_and_untracked_but_not_ignored(self):
        (self.root / "src" / "new.js").write_text("1;\n", encoding="utf-8")
        files, _ = ac.walk_files(self.root)
        self.assertEqual(files, [".gitignore", "src/app.js", "src/new.js"])

    def test_walk_outside_git_still_walks(self):
        d = Path(tempfile.mkdtemp(prefix="dl625-nogit-"))
        self.addCleanup(shutil.rmtree, d, True)
        (d / "a.js").write_text("1;\n", encoding="utf-8")
        files, _ = ac.walk_files(d)
        self.assertEqual(files, ["a.js"])

    def test_scanner_hits_in_ignored_files_are_no_p0(self):
        run = fake_gitleaks(["generated/bundle.js", "__pycache__/a.pyc"])
        res = sa.collect(self.root, which=lambda n: "/x/gitleaks" if n == "gitleaks" else None, runner=run)
        self.assertEqual([f for f in res["findings"] if f["sev"] == "P0"], [])
        self.assertEqual(res["scanner_outside_skipped"], 2)
        self.assertIn("2 scanner hit(s) in ignored or skipped files", sa.render(res))

    def test_scanner_hit_in_a_tracked_source_file_is_still_p0(self):
        (self.root / "src" / "app.js").write_text(f'const k = "{AWS}";\n', encoding="utf-8")
        run = fake_gitleaks(["src/app.js"])
        res = sa.collect(self.root, which=lambda n: "/x/gitleaks" if n == "gitleaks" else None, runner=run)
        self.assertEqual([f["file"] for f in res["findings"] if f["sev"] == "P0"], ["src/app.js"])

    def test_scanner_hit_in_a_test_file_is_counted_not_listed(self):
        (self.root / "tests").mkdir()
        (self.root / "tests" / "t.py").write_text("k = 'looks like a secret to the scanner only'\n", encoding="utf-8")
        git(self.root, "add", "tests")
        res = sa.collect(self.root, which=lambda n: "/x/gitleaks" if n == "gitleaks" else None,
                         runner=fake_gitleaks(["tests/t.py"]))
        self.assertEqual([f for f in res["findings"] if f["sev"] == "P0"], [])
        self.assertGreaterEqual(res["in_tests_skipped"], 1)


class Fold(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="dl625-fold-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        for n in ("a", "b", "c"):
            (self.d / f"{n}.html").write_text("<div id=x></div><script>el.innerHTML = name</script>\n", encoding="utf-8")

    def test_same_rule_and_snippet_in_many_files_is_one_finding(self):
        res = sa.collect(self.d, which=no_tools)
        xss = [f for f in res["findings"] if f["rule"] == "xss-html-sink"]
        self.assertEqual(len(xss), 1)
        self.assertEqual((xss[0]["n"], xss[0]["files"]), (3, 3))
        self.assertIn("x3 in 3 files", sa.render(res))

    def test_baseline_of_a_folded_finding_covers_every_member(self):
        res = sa.collect(self.d, which=no_tools)
        f = [f for f in res["findings"] if f["rule"] == "xss-html-sink"][0]
        jp = self.d / "last.json"
        jp.write_text(json.dumps(res), encoding="utf-8")
        rc = ac.baseline_cmd("security", self.d, ids=f["id"], status="dismissed", reason="generated", yes=True,
                             json_path=str(jp))
        self.assertEqual(rc, 0)
        again = sa.collect(self.d, which=no_tools)
        self.assertEqual([x for x in again["findings"] if x["rule"] == "xss-html-sink"], [])


class Scope(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="dl625-scope-"))
        self.addCleanup(shutil.rmtree, self.d, True)

    def w(self, rel, text):
        p = self.d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def test_path_match_without_content_hit_is_not_picked(self):
        self.w("design/gallery_tokens.py", "COLORS = {}\n")
        self.w("hooks/session_guard.py", "print('hi')\n")
        self.w("src/auth/login.ts", "export function go(){ requireAuth(); }\n")
        files = ["design/gallery_tokens.py", "hooks/session_guard.py", "src/auth/login.ts"]
        picked, info = ac.pick_scope(self.d, files, sa.DISCOVER_PROFILE, require_content=True, min_score=3)
        self.assertEqual([p["file"] for p in picked], ["src/auth/login.ts"])
        self.assertEqual(info["candidates"], 1)

    def test_weak_content_only_match_is_below_the_minimum(self):
        self.w("lib/util.py", "rows = db.query(1)\n")            # data tag, weight 2, path does not match
        self.w("models/user.py", "rows = db.query(1)\n")         # data tag, weight 2, path matches: 3
        files = ["lib/util.py", "models/user.py"]
        picked, _ = ac.pick_scope(self.d, files, sa.DISCOVER_PROFILE, require_content=True, min_score=3)
        self.assertEqual([p["file"] for p in picked], ["models/user.py"])

    def test_generic_words_in_a_file_name_no_longer_match_the_auth_path(self):
        rx = sa.DISCOVER_PROFILE[1][1]
        for bad in ("design/gallery_tokens.py", "hooks/hook_session_start.py", "x/pre_tool_guardrail.py"):
            self.assertIsNone(rx.search(bad), bad)
        for good in ("src/auth/index.ts", "src/auth.ts", "app/middleware.ts", "svc/session_store.py"):
            self.assertIsNotNone(rx.search(good), good)

    def test_without_the_flag_the_old_behaviour_stays(self):
        self.w("lib/tokens.py", "x = 1\n")
        picked, _ = ac.pick_scope(self.d, ["lib/tokens.py"], [("t", re.compile("tokens"), None, 1)])
        self.assertEqual(len(picked), 1)


def _plain_scalar_problem(value):
    v = value.strip()
    if not v or v[0] in "\"'|>[{":
        return None
    if ": " in v or " #" in v or v.endswith(":"):
        return "plain scalar holds ': ' or ' #'"
    return None


class FrontMatterIsStrictYaml(unittest.TestCase):
    """An unquoted ': ' in a description makes a strict parser drop every field (DL625)."""

    def blocks(self):
        for md in sorted((PLUGIN / "skills").glob("*/SKILL.md")):
            text = md.read_text(encoding="utf-8")
            m = re.match(r"---\n(.*?)\n---\n", text, re.S)
            self.assertIsNotNone(m, f"{md}: no front matter")
            yield md, m.group(1)

    def test_no_plain_scalar_holds_a_colon_space_or_comment(self):
        n = 0
        for md, block in self.blocks():
            n += 1
            for line in block.splitlines():
                k = re.match(r"([A-Za-z_-]+):(.*)$", line)
                self.assertIsNotNone(k, f"{md.parent.name}: line is not key: value: {line[:40]}")
                self.assertIsNone(_plain_scalar_problem(k.group(2)), f"{md.parent.name}: {k.group(1)}")
        self.assertGreaterEqual(n, 5)

    def test_a_real_yaml_parser_reads_every_block_when_installed(self):
        try:
            import yaml
        except ImportError:
            self.skipTest("PyYAML is not installed; the plain scalar test above still runs")
        for md, block in self.blocks():
            d = yaml.safe_load(block)
            self.assertIsInstance(d, dict, md)
            self.assertTrue(str(d.get("description", "")).startswith("Use "), md)
            self.assertIn("model", d)

    def test_the_check_itself_catches_the_old_form(self):
        self.assertIsNotNone(_plain_scalar_problem("Dead code audit: code no entry point reaches."))
        self.assertIsNone(_plain_scalar_problem('"Use for dead code: unused code."'))


if __name__ == "__main__":
    unittest.main()
