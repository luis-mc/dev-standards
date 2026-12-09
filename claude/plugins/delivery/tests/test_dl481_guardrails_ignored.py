"""DL481: the test guardrails skip gitignored paths and still report real breaks."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "templates" / "shared" / "scripts" / "delivery"))
import test_guardrails as tg  # noqa: E402

# test-cost: allow fixture text the guardrail scan must flag or ignore, not run
BAD = "import time\n\ndef test_a():\n    time.sleep(5)\n"


def make_repo(files, ignore):
    root = Path(tempfile.mkdtemp())
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    (root / ".gitignore").write_text(ignore)
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    return root


class IgnoredPaths(unittest.TestCase):
    def test_ignored_files_are_not_scanned(self):
        root = make_repo({".dev-standards-tools/t/test_x.py": BAD, "tests/test_y.py": BAD}, ".dev-standards-tools/\n")
        try:
            files = tg.Repo(root).files
            self.assertNotIn(".dev-standards-tools/t/test_x.py", files)
            self.assertIn("tests/test_y.py", files)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_real_breaks_are_still_reported(self):
        root = make_repo({".dev-standards-tools/t/test_x.py": BAD, "tests/test_y.py": BAD}, ".dev-standards-tools/\n")
        try:
            res = tg.scan(root, {})["results"]
            paths = [b["file"] for r in res.values() for b in r["breaks"]]
            self.assertTrue(any(p.startswith("tests/") for p in paths), res)
            self.assertFalse(any(p.startswith(".dev-standards-tools/") for p in paths), paths)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_outside_git_nothing_is_dropped(self):
        root = Path(tempfile.mkdtemp())
        try:
            (root / "a.py").write_text("x = 1\n")
            self.assertEqual(tg.drop_ignored(root, ["a.py"]), ["a.py"])
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
