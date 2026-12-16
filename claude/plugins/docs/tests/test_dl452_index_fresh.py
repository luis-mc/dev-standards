"""DL452: docs_fold.py note and the record's content writers rebuild the docs index, so no generated file is stale."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs_fold as F  # noqa: E402
import docs_index as I  # noqa: E402
from test_dl228_record_messages import ENV, RecordCase  # noqa: E402

SPEC = """---
id: alpha
title: Alpha
status: shipped
version: 1.0.0
last_verified: 2020-01-01
apps: [plugin]
topics: [docs]
owner: me
---
# Alpha

Text.
"""


def docs_project(root: Path) -> None:
    (root / "docs/features/alpha").mkdir(parents=True)
    (root / "docs/docs.json").write_text(json.dumps({"apps": ["plugin"]}) + "\n", encoding="utf-8")
    (root / "docs/features/alpha/spec.md").write_text(SPEC, encoding="utf-8")
    I.build(root)


def run_fold(root: Path, *args):
    return subprocess.run([sys.executable, str(SCRIPTS / "docs_fold.py"), *args, "--root", str(root)],
                          capture_output=True, text=True, encoding="utf-8", env=ENV)


class NoteRebuilds(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True, env=ENV)

    def test_note_leaves_no_stale_generated_file(self):
        docs_project(self.root)
        self.assertEqual(I.stale_generated(self.root), [])
        r = run_fold(self.root, "note", "--doc", "features/alpha", "--task", "DL452", "--change", "patch",
                     "--text", "A fix.")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # the note sets last_verified, which features/index.md shows: the build ran after it
        self.assertIn("docs index rebuilt (docs_index.py build): docs/features/index.md", r.stdout)
        self.assertEqual(I.stale_generated(self.root), [])

    def test_failed_build_keeps_the_note_and_exits_1(self):
        docs_project(self.root)
        with mock.patch.object(I, "build", side_effect=OSError("disk full")):
            rc = F.main(["note", "--doc", "features/alpha", "--task", "DL452", "--change", "patch",
                         "--text", "A fix.", "--root", str(self.root)])
        self.assertEqual(rc, 1)
        self.assertTrue((self.root / "docs/features/alpha/changes/DL452.md").is_file())

    def test_no_docs_config_names_why_not_rebuilt(self):
        (self.root / "docs/features/alpha").mkdir(parents=True)
        (self.root / "docs/features/alpha/spec.md").write_text(SPEC, encoding="utf-8")
        r = run_fold(self.root, "note", "--doc", "features/alpha", "--task", "DL452", "--text", "A fix.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("docs index not rebuilt: this project has no docs/docs.json", r.stdout)
        self.assertFalse((self.root / "docs/index.html").exists())


class ContentWritersRebuild(RecordCase):
    def decisions(self):
        d = self.export()
        dec = {"id": "D1", "question": "Q?", "status": "decided", "chosen": "A", "asked": "2026-10-11",
               "decided": "2026-10-12",
               "options": [{"label": "A", "summary": "first"}, {"label": "B", "summary": "second"}]}
        (d / "decisions.json").write_text(json.dumps({"decisions": [dec]}), encoding="utf-8")
        return d

    def test_edit_content_rebuilds_decisions_md(self):
        (self.root / "docs/docs.json").write_text('{"record_dir": "docs/artifacts"}\n', encoding="utf-8")
        I.build(self.root)
        d = self.decisions()
        out, err = self.ok("edit-content", "alpha", "--from", str(d))
        self.assertIn("docs index rebuilt (docs_index.py build): docs/architecture/decisions.md", err)  # DL555: notes on stderr
        self.assertNotIn("run docs_index.py build:", out + err)
        self.assertEqual(I.stale_generated(self.root), [])
        self.assertIn("D1", (self.root / "docs/architecture/decisions.md").read_text(encoding="utf-8"))

    def test_no_docs_config_keeps_the_note_with_the_reason(self):
        out, err = self.ok("edit-content", "alpha", "--from", str(self.decisions()))
        self.assertIn("run docs_index.py build: docs/architecture/decisions.md is now stale "
                      "(docs index not rebuilt: this project has no docs/docs.json)", err)  # DL555


if __name__ == "__main__":
    unittest.main()
