"""DL452: the docs-index-fresh pre-push guard fails a push whose generated docs are stale."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1] / "templates" / "shared" / "scripts" / "delivery"))
import fast_guards as F  # noqa: E402

DOCS_SCRIPTS = HERE.parents[2] / "docs" / "scripts"
SPEC = "---\nid: alpha\ntitle: Alpha\nstatus: shipped\nlast_verified: 2020-01-01\napps: [plugin]\ntopics: [docs]\nowner: me\n---\n# Alpha\n"


class DocsIndexGuard(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "docs/features/alpha").mkdir(parents=True)
        (self.root / "docs/docs.json").write_text(json.dumps({"apps": ["plugin"]}) + "\n", encoding="utf-8")
        (self.root / "docs/features/alpha/spec.md").write_text(SPEC, encoding="utf-8")
        # the guard finds the plugin the way the join does: $LUISMC_DOCS_WORK names the docs plugin's scripts
        env = mock.patch.dict(os.environ, {"LUISMC_DOCS_WORK": str(DOCS_SCRIPTS / "docs_work.py")})
        env.start()
        self.addCleanup(env.stop)

    def build(self):
        sys.path.insert(0, str(DOCS_SCRIPTS))
        import docs_index as I
        I.build(self.root)

    def guard(self, files):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            ok = F.run_docs_index_guard(self.root, files)
        return ok, buf.getvalue()

    def snapshot(self):
        return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

    def test_fresh_tree_passes(self):
        self.build()
        ok, out = self.guard(["docs/features/alpha/spec.md"])
        self.assertTrue(ok, out)
        self.assertIn("always-on guard docs-index-fresh: pass", out)

    def test_stale_tree_fails_names_command_and_files_and_writes_nothing(self):
        self.build()
        spec = self.root / "docs/features/alpha/spec.md"
        spec.write_text(SPEC.replace("title: Alpha", "title: Alpha two"), encoding="utf-8")
        before = self.snapshot()
        ok, out = self.guard(["docs/features/alpha/spec.md"])
        self.assertFalse(ok)
        self.assertIn("FAIL always-on guard docs-index-fresh", out)
        self.assertIn("docs/features/index.md", out)
        self.assertIn("docs_index.py build", out)
        self.assertEqual(self.snapshot(), before)

    def test_skips_when_push_has_no_docs_change(self):
        ok, out = self.guard(["src/app.py"])  # stale (never built), but the push changes no docs
        self.assertTrue(ok)
        self.assertIn("skipped, the push changes no docs/ file", out)

    def test_skips_without_docs_plugin(self):
        with mock.patch.object(F, "find_docs_index", return_value=None):
            ok, out = self.guard(["docs/features/alpha/spec.md"])
        self.assertTrue(ok)
        self.assertIn("skipped, the luismc-docs docs_index.py is not installed", out)

    def test_skips_without_docs_config(self):
        (self.root / "docs/docs.json").unlink()
        ok, out = self.guard(["docs/features/alpha/spec.md"])
        self.assertTrue(ok)
        self.assertIn("skipped, the project has no docs/docs.json", out)


if __name__ == "__main__":
    unittest.main()
