"""DL554 (DL-135): the large-files guard refuses a big file or a build-output binary."""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1] / "templates" / "shared" / "scripts" / "delivery"))
import large_files as L  # noqa: E402


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


class LargeFiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp())
        git(cls.root, "init", "-q")
        git(cls.root, "config", "user.email", "t@example.com")
        git(cls.root, "config", "user.name", "t")
        (cls.root / "README.md").write_text("hi\n")
        git(cls.root, "add", "-A")
        git(cls.root, "commit", "-qm", "base")
        cls.base = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=cls.root, text=True).strip()
        (cls.root / ".delivery").mkdir()
        (cls.root / ".delivery/config.json").write_text(json.dumps({"large_files": {"max_kb": 100, "allow": ["vendor/**"]}}))
        for rel, data in {
            "src/app.py": b"print(1)\n",
            "data/big.txt": b"x" * (200 * 1024),                    # over the limit
            "dist/app.bin": b"\0" * 2048,                            # binary under dist/
            "dist/app.js": b"console.log(1)\n",                      # text under dist/ passes
            "tools/pkg.zip": b"PK\0\0",                              # archive extension
            "vendor/big.zip": b"\0" * (300 * 1024),                  # allow-listed
            "assets/lfs.zip": b"version https://git-lfs.github.com/spec/v1\noid sha256:ab\nsize 9\n",  # LFS pointer
        }.items():
            p = cls.root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        git(cls.root, "add", "-A")
        git(cls.root, "commit", "-qm", "files")
        cls.head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=cls.root, text=True).strip()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.root, ignore_errors=True)

    def lines(self):
        max_kb, allow = L.load_settings(self.root)
        return L.check(self.root, [self.base, self.head], self.head + ":", max_kb, allow)

    def test_hits_and_passes(self):
        out = self.lines()
        hit = {ln.split(" ")[1].rstrip(",") for ln in out}
        self.assertEqual(hit, {"data/big.txt", "dist/app.bin", "tools/pkg.zip"})
        big = next(ln for ln in out if "data/big.txt" in ln)
        self.assertIn("over the 100 KB limit", big)
        self.assertIn("large_files.allow", big)
        self.assertIn(".gitignore", big)

    def test_run_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(L.run(self.root, [self.base, self.head], self.head + ":"), 1)
            self.assertEqual(L.run(self.root, [self.base, self.base], self.base + ":"), 0)  # a normal commit passes

    def test_defaults(self):
        self.assertEqual(L.DEFAULT_MAX_KB, 5120)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(L.load_settings(Path(d)), (5120, []))


if __name__ == "__main__":
    unittest.main()
