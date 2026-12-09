"""DL524: `--service other` installs only the neutral scripts, writes no .github/ file and prints the by-hand list."""
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO

import _helpers  # noqa: F401
import delivery_ci_install as INS


def run(*argv):
    out = StringIO()
    with redirect_stdout(out), redirect_stderr(StringIO()):
        code = INS.main(list(argv))
    return code, out.getvalue()


def tree(root):
    return sorted(os.path.relpath(os.path.join(d, f), root).replace(os.sep, "/")
                  for d, _n, fs in os.walk(root) for f in fs)


class OtherService(unittest.TestCase):
    def setUp(self):
        self.a, self.b, self.c = (tempfile.mkdtemp() for _ in range(3))
        for d in (self.a, self.b, self.c):
            self.addCleanup(shutil.rmtree, d, True)

    def test_other_writes_no_github_file(self):
        code, out = run("install", "--track", "ts", "--root", self.a, "--service", "other")
        self.assertEqual(code, 0, out)
        files = tree(self.a)
        self.assertFalse([f for f in files if f.startswith(".github/")], files)
        self.assertTrue([f for f in files if f.startswith("scripts/delivery/")])
        self.assertIn("other CI service", out)
        self.assertIn("ci-checks.md", out)

    def test_default_equals_github_actions(self):
        c1, o1 = run("install", "--track", "ts", "--root", self.b)
        c2, o2 = run("install", "--track", "ts", "--root", self.c, "--service", "github-actions")
        self.assertEqual((c1, c2), (0, 0))
        self.assertEqual(tree(self.b), tree(self.c))
        self.assertTrue([f for f in tree(self.b) if f.startswith(".github/")])
        self.assertNotIn("other CI service", o1 + o2)


if __name__ == "__main__":
    unittest.main()
