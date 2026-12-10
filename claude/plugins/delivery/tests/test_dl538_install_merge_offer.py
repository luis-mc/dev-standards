"""DL538: update offers a reviewable <file>.new for each project-owned file that differs; it never writes the file."""
import json
import os
import shutil
import tempfile
import tomllib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

import _helpers  # noqa: F401  (puts the plugin scripts on sys.path)
import delivery_ci_install as INS

LEAKS = ".gitleaks.toml"
CONFIG = ".delivery/config.json"
CI = ".github/workflows/ci.yml"
AREAS = "scripts/delivery/ci-areas.json"


def run(*argv):
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = INS.main(list(argv))
    return code, out.getvalue() + err.getvalue()


class MergeOffer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.tpl = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tpl, True)
        shutil.copytree(INS.TEMPLATES, os.path.join(self.tpl, "templates"))
        old = INS.TEMPLATES
        INS.TEMPLATES = os.path.join(self.tpl, "templates")
        self.addCleanup(setattr, INS, "TEMPLATES", old)
        shutil.copytree(INS.ADAPTER, os.path.join(self.tpl, "adapter"))
        old_adapter = INS.ADAPTER
        INS.ADAPTER = os.path.join(self.tpl, "adapter")
        self.addCleanup(setattr, INS, "ADAPTER", old_adapter)
        self.write(self.p("package.json"), "{}\n")
        self.write(self.p("Dockerfile"), "FROM scratch\n")
        self.assertEqual(run("install", "--track", "ts", "--root", self.tmp)[0], 0)

    def p(self, rel):
        return os.path.join(self.tmp, rel.replace("/", os.sep))

    def read(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def write(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    def no_record(self):
        os.remove(self.p(".delivery/ci-install-state.json"))
        shutil.rmtree(self.p(".delivery/ci-install-base"))

    def template(self, rel):
        for part in ("shared", "ts"):
            for path in (os.path.join(INS.TEMPLATES, part, rel), INS.template_path(part, rel)):
                if os.path.exists(path):
                    return path
        raise AssertionError(rel)

    def test_gitleaks_union_keeps_project_allowlist_and_adds_template_entries(self):
        self.no_record()
        proj = self.read(self.p(LEAKS)).replace("paths = [\n", "paths = [\n  '''^my/fixtures/''',\n", 1)
        self.write(self.p(LEAKS), proj)
        tpl = self.read(self.template(LEAKS)).replace("paths = [\n", "paths = [\n  '''^new/tpl/''',\n", 1)
        tpl += '\n[[rules]]\nid = "tpl-new-rule"\nregex = \'\'\'NEWRULE\'\'\'\n'
        self.write(self.template(LEAKS), tpl)
        code, out = run("update", "--track", "ts", "--root", self.tmp)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read(self.p(LEAKS)), proj)                # never written
        new = tomllib.loads(self.read(self.p(LEAKS + ".new")))
        self.assertIn("^my/fixtures/", new["allowlist"]["paths"])
        self.assertIn("^new/tpl/", new["allowlist"]["paths"])
        self.assertIn("tpl-new-rule", [r["id"] for r in new["rules"]])
        self.assertTrue(self.read(self.p(LEAKS + ".new")).startswith(proj.split("paths = [")[0]))   # project text kept
        self.assertIn("proposed    " + LEAKS, out)
        self.assertIn("review %s: proposal in %s.new (keeps every project entry, adds " % (LEAKS, LEAKS), out)
        self.assertIn("apply: mv %s.new %s" % (LEAKS, LEAKS), out)
        # the next update with the same template proposes nothing more: the template is now the base
        os.remove(self.p(LEAKS + ".new"))
        code, out = run("update", "--track", "ts", "--root", self.tmp)
        self.assertIn("differs     " + LEAKS, out)
        self.assertFalse(os.path.exists(self.p(LEAKS + ".new")))

    def test_config_union_adds_missing_keys_and_keeps_project_values(self):
        self.no_record()
        cfg = json.loads(self.read(self.p(CONFIG)))
        gone = next(k for k, v in cfg.items() if isinstance(v, (dict, int, str)))
        del cfg[gone]
        cfg["mine"] = {"x": 1}
        self.write(self.p(CONFIG), json.dumps(cfg, indent=2) + "\n")
        before = self.read(self.p(CONFIG))
        code, out = run("update", "--track", "ts", "--root", self.tmp)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read(self.p(CONFIG)), before)
        new = json.loads(self.read(self.p(CONFIG + ".new")))
        self.assertIn(gone, new)
        self.assertEqual(new["mine"], {"x": 1})
        self.assertFalse([k for k in new if k.startswith("_")])
        self.assertIn("review %s:" % CONFIG, out)

    def test_nothing_to_add_stays_differs_without_new(self):
        self.no_record()
        areas = json.loads(self.read(self.p(AREAS)))
        areas["project_only"] = True
        self.write(self.p(AREAS), json.dumps(areas, indent=4) + "\n")
        code, out = run("update", "--track", "ts", "--root", self.tmp)
        self.assertIn("differs     " + AREAS, out)
        self.assertFalse(os.path.exists(self.p(AREAS + ".new")))

    def test_workflow_without_record_gets_the_template_to_review(self):
        self.no_record()
        proj = self.read(self.p(CI)).replace("jobs:\n", "jobs:\n  mine:\n    runs-on: x\n", 1)
        self.write(self.p(CI), proj)
        code, out = run("update", "--track", "ts", "--root", self.tmp)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.read(self.p(CI)), proj)
        self.assertEqual(self.read(self.p(CI + ".new")), self.read(self.template(CI)))
        self.assertIn("review %s: proposal in %s.new (no install record, so this is the template itself; "
                      "template jobs the project lacks: none); compare: git diff --no-index %s %s.new; "
                      "take the parts you want into %s by hand, then delete %s.new" % ((CI,) * 6), out)
        # with the base now stored, a template change is merged into the proposal
        os.remove(self.p(CI + ".new"))
        self.write(self.template(CI), self.read(self.template(CI)) + "# template line\n")
        code, out = run("update", "--track", "ts", "--root", self.tmp)
        self.assertEqual(self.read(self.p(CI + ".new")), proj + "# template line\n")
        self.assertIn("template changes since the last update merged in", out)
        self.assertEqual(self.read(self.p(CI)), proj)

    def test_dry_run_writes_nothing(self):
        self.no_record()
        self.write(self.p(CI), self.read(self.p(CI)) + "# mine\n")
        code, out = run("update", "--track", "ts", "--root", self.tmp, "--dry-run")
        self.assertIn("review %s: would write %s.new" % (CI, CI), out)
        self.assertFalse(os.path.exists(self.p(CI + ".new")))


class Union(unittest.TestCase):
    def test_base_keeps_a_removed_entry_removed(self):
        merged, added = INS.union_data({"a": 1, "l": ["x"]}, {"a": 2, "b": 3, "c": 4, "l": ["x", "y", "z"]},
                                       {"a": 2, "b": 3, "l": ["x", "y"]})
        self.assertEqual(merged, {"a": 1, "l": ["x", "z"], "c": 4})
        self.assertEqual(added, ["c", "l += \"z\""])

    def test_toml_single_and_multi_line_lists(self):
        proj = "[allowlist]\nregexes = ['a']\npaths = [\n  'p1'\n]\n"
        tpl = "[allowlist]\nregexes = ['b']\npaths = ['p2']\nstopwords = ['s']\n"
        text, added = INS.propose_toml(proj, tpl, None)
        data = tomllib.loads(text)
        self.assertEqual(data["allowlist"], {"regexes": ["a", "b"], "paths": ["p1", "p2"], "stopwords": ["s"]})
        self.assertEqual(len(added), 3)

    def test_toml_nothing_new(self):
        self.assertEqual(INS.propose_toml("a = 1\n", "a = 2\n", None), ("a = 1\n", []))


if __name__ == "__main__":
    unittest.main()
