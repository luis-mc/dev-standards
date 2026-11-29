"""D360, DOCSPEC R7.7: the fold keeps the newest 20 rows of a change log or Versions table and moves the
oldest to a history file beside the doc, newest first, with one link line under the table."""
import contextlib
import io
import json
import unittest

from _helpers import *  # noqa
import docs_check as C
import docs_fold as F

GONE = "DL" + "-50"  # a removed delivery rule ID, built so this file does not cite it
HEAD = "| Version | Date | Release | What changed | Tasks |\n|---|---|---|---|---|\n"


def table_spec(n):
    """A feature spec at 1.0.<n-1> whose Versions table has n rows, newest first."""
    rows = "".join("| 1.0.%d | 2026-01-%02d | RELEASE-%d | change %d | T%d |\n" % (i, i % 28 + 1, i, i, i)
                   for i in range(n - 1, -1, -1))
    return spec(version="1.0.%d" % (n - 1), body="# T\n\n## Versions\n\nWritten by the release fold. Do not edit by hand.\n\n" + HEAD + rows)


def fold_feature(d, task):
    with contextlib.redirect_stdout(io.StringIO()):
        F.main(["note", "--root", str(d), "--doc", "features/import", "--task", task, "--change", "minor", "--text", "new " + task])
        return F.main(["fold", "--release", "RELEASE-99", "--root", str(d), "--all"])


def body_rows(text):
    return [l for l in text.split("\n") if l.startswith("| 1.") or l.startswith("| 2.")]


class FeatureHistoryTests(unittest.TestCase):
    def test_twenty_rows_stay_put(self):
        d = project({"docs/features/import/spec.md": table_spec(19)})
        self.assertEqual(fold_feature(d, "T50"), 0)
        self.assertEqual(len(body_rows(r(d, "docs/features/import/spec.md"))), 20)
        self.assertFalse((d / "docs/features/import/history.md").exists())
        self.assertNotIn("Older rows", r(d, "docs/features/import/spec.md"))

    def test_twenty_five_rows_become_twenty_plus_five(self):
        d = project({"docs/features/import/spec.md": table_spec(24)})
        before = body_rows(table_spec(24))
        self.assertEqual(fold_feature(d, "T50"), 0)
        text = r(d, "docs/features/import/spec.md")
        kept = body_rows(text)
        hist = body_rows(r(d, "docs/features/import/history.md"))
        self.assertEqual(len(kept), 20)
        self.assertTrue(kept[0].startswith("| 1.1.0 |"))
        self.assertEqual(hist, before[19:])  # the five oldest, newest first, unchanged
        self.assertIn("Older rows are in [history.md](history.md).", text)
        self.assertEqual(text.count("Older rows are in"), 1)

    def test_a_second_fold_appends_to_the_same_history(self):
        d = project({"docs/features/import/spec.md": table_spec(24)})
        fold_feature(d, "T50")
        first = body_rows(r(d, "docs/features/import/history.md"))
        fold_feature(d, "T51")
        text = r(d, "docs/features/import/spec.md")
        hist = body_rows(r(d, "docs/features/import/history.md"))
        self.assertEqual(len(body_rows(text)), 20)
        self.assertEqual(len(hist), 6)
        self.assertEqual(hist[1:], first)  # the newly moved row is on top: newest first
        self.assertEqual(text.count("Older rows are in"), 1)
        self.assertEqual(r(d, "docs/features/import/history.md").count("| Version |"), 1)

    def test_docs_check_accepts_the_history_file_and_link(self):
        d = project({"docs/features/import/spec.md": table_spec(24)})
        fold_feature(d, "T50")
        found = [x for x in C.run_checks(d, None, reference=False) if x["severity"] == C.ERR and "history" in (x["path"] + x["message"])]
        self.assertEqual(found, [])


SHIPPED = """# Alpha spec

**Version:** 1.0.{last}

## What changed

{entries}
---

## 1. Rules

Text.
"""


def shipped_spec(n):
    entries = "".join("**1.0.%d — 2026-01-01.**\n\n- Change %d (%s was here).\n\n" % (i, i, GONE) for i in range(n - 1, -1, -1))
    return SHIPPED.format(last=n - 1, entries=entries)


CFG = {"specs": ["specs/*.md"], "notes_dir": "notes", "default_branch": "main"}


def shipped_box(n):
    return make_repo({"specs/alpha.md": shipped_spec(n), "tools/cn.json": json.dumps(CFG)})


def fold_shipped(d, task):
    w(d, "notes/%s-x.md" % task, "---\nspec: specs/alpha.md\nchange: minor\n---\nNew %s.\n" % task)
    with contextlib.redirect_stdout(io.StringIO()):
        return F.main(["fold", "--config", "tools/cn.json", "--root", str(d), "--date", "2026-11-29"])


def entries(text):
    return [l for l in text.split("\n") if F.ENTRY_RE.match(l)]


class ShippedHistoryTests(unittest.TestCase):
    def test_twenty_entries_stay_put(self):
        d = shipped_box(19)
        self.assertEqual(fold_shipped(d, "T50"), 0)
        self.assertEqual(len(entries(r(d, "specs/alpha.md"))), 20)
        self.assertFalse((d / "specs/alpha.history.md").exists())

    def test_twenty_five_entries_become_twenty_plus_five(self):
        d = shipped_box(24)
        self.assertEqual(fold_shipped(d, "T50"), 0)
        text = r(d, "specs/alpha.md")
        hist = r(d, "specs/alpha.history.md")
        self.assertEqual(len(entries(text)), 20)
        self.assertEqual(entries(hist), entries(shipped_spec(24))[19:])
        self.assertIn("- Change 0 (%s was here)." % GONE, hist)  # moved, not reworded
        self.assertIn("Older entries are in [alpha.history.md](alpha.history.md).", text)
        self.assertIn("---\n\n## 1. Rules", text)  # the section rule stays with the spec

    def test_a_second_fold_appends_to_the_same_history(self):
        d = shipped_box(24)
        fold_shipped(d, "T50")
        first = entries(r(d, "specs/alpha.history.md"))
        fold_shipped(d, "T51")
        text = r(d, "specs/alpha.md")
        hist = entries(r(d, "specs/alpha.history.md"))
        self.assertEqual(len(entries(text)), 20)
        self.assertEqual(len(hist), 6)
        self.assertEqual(hist[1:], first)
        self.assertEqual(text.count("Older entries are in"), 1)


class CheckHistoryTests(unittest.TestCase):
    def test_spec_check_accepts_the_link_line_and_skips_the_history_file(self):
        import subprocess
        import sys
        d = shipped_box(24)
        fold_shipped(d, "T50")
        w(d, "specs/alpha.history.md", r(d, "specs/alpha.history.md") + "\nSee \u00a79.9 and R9.9.\n")
        tool = SCRIPTS.parent / "skills" / "spec-check" / "assets" / "spec_check.py"
        res = subprocess.run([sys.executable, str(tool), str(d / "specs")], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("history file", res.stderr)

    def test_r1_skips_a_history_file(self):
        d = project({"specs/alpha.history.md": "# History\n\n**1.0.0 — 2026-01-01.**\n\n- %s was here.\n" % GONE})
        (d / ".delivery").mkdir()
        found = [x for x in C.check_removed_ids(d) if "history" in x["path"]]
        self.assertEqual(found, [])

    def test_a_history_file_is_not_a_binding_doc(self):
        import docs_lib as D
        cfg = {"binding": ["docs/features/"]}
        self.assertTrue(D.is_binding("docs/features/import/spec.md", cfg))
        self.assertFalse(D.is_binding("docs/features/import/history.md", cfg))


if __name__ == "__main__":
    unittest.main()
