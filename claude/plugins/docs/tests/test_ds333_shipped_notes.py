"""D357: docs_fold.py check, fold and pending for shipped specs and plugin manifests (DOCSPEC R7.1).

The full scenario set lives in the delivery plugin's test_change_notes.py, which runs every case
through change_notes.py both alone and as a thin caller of this script. These cases call
docs_fold.py directly.
"""
import contextlib
import io
import json
import unittest

from _helpers import *  # noqa
import docs_fold as F

SPEC = """# Alpha spec

**Version:** 7.0.0

## 1. Rules

Text.

## What changed

**7.0.0 — 2026-01-01.** First.
"""
PLUGIN = '{\n  "name": "p",\n  "version": "2.3.4"\n}\n'
CFG = {"specs": ["specs/*.md"], "plugins": ["plugins/*/.claude-plugin/plugin.json"],
       "notes_dir": "notes", "default_branch": "main", "plugin_notes_required": True,
       "plugin_note_exempt": ["plugins/*/tests/**"]}


def box():
    d = make_repo({"specs/alpha.md": SPEC, "plugins/p/.claude-plugin/plugin.json": PLUGIN,
                   "plugins/p/run.py": "x = 1\n", "tools/cn.json": json.dumps(CFG)})
    git(d, "checkout", "-q", "-b", "T1-x")
    return d


def run(d, *argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = F.main([argv[0], "--config", "tools/cn.json", "--root", str(d), *argv[1:]])
    return code, out.getvalue() + err.getvalue()


def commit(d, msg="c"):
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", msg)


def note(d, name, text, spec="", plugin="", change="minor"):
    fm = ("spec: %s\n" % spec if spec else "") + ("plugin: %s\n" % plugin if plugin else "")
    w(d, "notes/%s.md" % name, "---\n%schange: %s\n---\n%s\n" % (fm, change, text))


class ShippedCheckTests(unittest.TestCase):
    def test_a_version_edit_fails(self):
        d = box()
        w(d, "specs/alpha.md", SPEC.replace("7.0.0\n\n## 1", "7.1.0\n\n## 1"))
        commit(d)
        code, out = run(d, "check", "--base-ref", "main")
        self.assertEqual(code, 1, out)
        self.assertIn("specs/alpha.md:3:", out)

    def test_a_plugin_change_needs_a_note(self):
        d = box()
        w(d, "plugins/p/run.py", "x = 2\n")
        commit(d)
        code, out = run(d, "check", "--base-ref", "main")
        self.assertEqual(code, 1, out)
        self.assertIn("no change note names plugins/p/.claude-plugin/plugin.json", out)
        note(d, "T1-x", "Run changes.", plugin="plugins/p/.claude-plugin/plugin.json")
        commit(d)
        code, out = run(d, "check", "--base-ref", "main")
        self.assertEqual(code, 0, out)

    def test_a_missing_base_ref_is_a_usage_error(self):
        d = box()
        code, out = run(d, "check", "--base-ref", "nope")
        self.assertEqual(code, 2, out)


class ShippedFoldTests(unittest.TestCase):
    def test_pending_then_fold(self):
        d = box()
        note(d, "T1-a", "Adds a rule.", spec="specs/alpha.md")
        note(d, "T1-b", "Plugin fix.", plugin="plugins/p/.claude-plugin/plugin.json", change="patch")
        self.assertEqual(run(d, "pending")[0], 1)
        code, out = run(d, "fold", "--date", "2026-11-29", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("7.0.0 -> 7.1.0", out)
        self.assertIn("**Version:** 7.0.0", r(d, "specs/alpha.md"))
        code, out = run(d, "fold", "--date", "2026-11-29")
        self.assertEqual(code, 0, out)
        text = r(d, "specs/alpha.md")
        self.assertIn("**Version:** 7.1.0", text)
        self.assertIn("**7.1.0 — 2026-11-29.**\n\n- Adds a rule.", text)
        self.assertIn('"version": "2.3.5"', r(d, "plugins/p/.claude-plugin/plugin.json"))
        self.assertEqual(run(d, "pending")[0], 0)

    def test_shipped_without_config_reads_gate_json(self):
        d = box()
        w(d, "scripts/delivery/gate.json", json.dumps({"schema": 1, "specs": ["specs/*.md"], "notes_dir": "notes"}))
        note(d, "T1-a", "Adds.", spec="specs/alpha.md")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(F.main(["pending", "--shipped", "--root", str(d)]), 1)
            self.assertEqual(F.main(["fold", "--shipped", "--root", str(d), "--date", "2026-11-29"]), 0)
        self.assertIn("**Version:** 7.1.0", r(d, "specs/alpha.md"))

    def test_doc_fold_still_needs_a_release(self):
        d = box()
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            F.main(["fold", "--root", str(d)])


if __name__ == "__main__":
    unittest.main()
