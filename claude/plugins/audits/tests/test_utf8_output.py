#!/usr/bin/env python3
"""DL612: on Windows a piped stdout is cp1252, and an audit script crashed with UnicodeEncodeError
on non-Latin text in a finding. audit_common sets UTF-8 output with errors='replace' once.
Each script runs as a subprocess with PYTHONIOENCODING=cp1252 over a fixture that has CJK text."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
FIX = HERE / "fixtures"
CJK = "危险调用 日本語 한국어"

# script -> (fixture folder, file to add, its text, extra args). The finding shows the line (security,
# compliance, performance) or the file name (CI, dead code), so the CJK text is in both kinds.
CASES = {
    "security_audit.py": ("security_project", "src/cjk.js", f"eval(userInput); // {CJK}\n", []),
    "compliance_audit.py": ("compliance_project", "src/cjk.js", f'logger.info("{CJK} %s", req.body.password)\n', []),
    "performance_audit.py": ("performance_project", "src/cjk.js", f'rows = db.query("SELECT * FROM users") // {CJK}\n', []),
    "dead_code_audit.py": ("dead_code_project", "py/demo/中文.py", "def unused_helper():\n    return 1\n",
                           []),
    "ci_audit.py": ("repo", "tests/中文.spec.ts", 'test.only("x", () => {});\n', ["--no-gh"]),
}


class Utf8OutputTests(unittest.TestCase):
    def run_script(self, script):
        folder, rel, text, extra = CASES[script]
        tmp = Path(tempfile.mkdtemp(prefix="utf8audit-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        root = tmp / "proj"
        shutil.copytree(FIX / folder, root)
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8")
        out_json = str(tmp / "out.json")
        if script == "dead_code_audit.py":
            cmd = [sys.executable, str(SCRIPTS / script), "scan", "--root", str(root), "--no-tools", "--limit", "200",
                   "--json", out_json]
        else:
            cmd = [sys.executable, str(SCRIPTS / script), "--root", str(root), "--json", out_json] + extra
        env = dict(os.environ, PYTHONIOENCODING="cp1252")
        env.pop("PYTHONUTF8", None)
        return subprocess.run(cmd, capture_output=True, env=env, timeout=120, cwd=str(tmp))

    def test_every_audit_script_survives_cp1252_stdout(self):
        for script in CASES:
            with self.subTest(script=script):
                p = self.run_script(script)
                err = p.stderr.decode("utf-8", "replace")
                self.assertNotIn("UnicodeEncodeError", err, err[-400:])
                self.assertEqual(p.returncode, 0, err[-400:])
                out = p.stdout.decode("utf-8")
                self.assertIn("中文" if script in ("dead_code_audit.py", "ci_audit.py") else "危险调用", out)

    def test_every_audit_script_imports_audit_common(self):
        for script in CASES:
            text = (SCRIPTS / script).read_text(encoding="utf-8")
            self.assertIn("import audit_common as ac", text, script)

    def test_errors_are_replaced_not_raised(self):
        code = ("import sys; sys.path.insert(0, %r); import audit_common; "
                "print('a\\udcffb')" % str(SCRIPTS))
        p = subprocess.run([sys.executable, "-c", code], capture_output=True,
                           env=dict(os.environ, PYTHONIOENCODING="cp1252"), timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
