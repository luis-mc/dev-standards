"""DS349: forge.py is the one place that starts the pull request host's program (`gh`).

Checks the interface, DELIVERY_FORGE_BIN, that the plugin copy and the project copy are equal,
and that no other file in the two script folders starts `gh` itself."""
import ast
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _helpers  # noqa: F401  (puts scripts/ on sys.path)
import forge

PLUGIN = Path(__file__).resolve().parents[1]
PLUGIN_SCRIPTS = PLUGIN / "scripts"
PROJECT_SCRIPTS = PLUGIN / "templates" / "shared" / "scripts" / "delivery"
COPIES = (PLUGIN_SCRIPTS / "forge.py", PROJECT_SCRIPTS / "forge.py")

# Files that may still start gh themselves. Empty since stage 2 (DL433): every start goes through forge.py.
ALLOW = {}
GH = ("gh", "gh.exe")


def _env(**kw):
    env = {k: v for k, v in os.environ.items() if k != forge.BIN_ENV}
    env.update(kw)
    return mock.patch.dict(os.environ, env, clear=True)


class Interface(unittest.TestCase):
    def test_program_defaults_to_gh(self):
        with _env():
            self.assertEqual(forge.program(), "gh")
            self.assertEqual(forge.command(["pr", "view", "7"]), ["gh", "pr", "view", "7"])

    def test_bin_env_replaces_the_program(self):
        with _env(DELIVERY_FORGE_BIN="/opt/other/host-cli"):
            self.assertEqual(forge.program(), "/opt/other/host-cli")
            self.assertEqual(forge.command(["run", "list"]), ["/opt/other/host-cli", "run", "list"])

    def test_empty_bin_env_means_gh(self):
        with _env(DELIVERY_FORGE_BIN=""):
            self.assertEqual(forge.program(), "gh")

    def test_prog_and_resolve(self):
        with _env(), mock.patch.object(forge.shutil, "which", return_value="/usr/bin/gh") as which:
            self.assertEqual(forge.command(["api"], resolve=True), ["/usr/bin/gh", "api"])
            which.assert_called_with("gh")
            self.assertEqual(forge.command(["api"], prog="/x/gh", resolve=True), ["/x/gh", "api"])
            self.assertEqual(forge.command(["api"], prog=["py", "gh.py"]), ["py", "gh.py", "api"])
            self.assertTrue(forge.available())
        with _env(), mock.patch.object(forge.shutil, "which", return_value=None):
            self.assertEqual(forge.command(["api"], resolve=True), ["gh", "api"])
            self.assertIsNone(forge.which())
            self.assertFalse(forge.available())

    def test_args_of(self):
        with _env():
            self.assertEqual(forge.args_of(["gh", "pr", "list"]), ["pr", "list"])
            self.assertIsNone(forge.args_of(["git", "status"]))
            self.assertIsNone(forge.args_of([]))
        with _env(DELIVERY_FORGE_BIN="hostcli"):
            self.assertEqual(forge.args_of(["hostcli", "x"]), ["x"])
            self.assertIsNone(forge.args_of(["gh", "x"]))

    def test_run_passes_the_options_unchanged(self):
        done = subprocess.CompletedProcess(["gh"], 0, "out", "err")
        with _env(), mock.patch.object(forge.subprocess, "run", return_value=done) as run:
            p = forge.run(["pr", "view"], cwd="/w", text=True, timeout=15)
        self.assertIs(p, done)
        run.assert_called_once_with(["gh", "pr", "view"], capture_output=True, cwd="/w", text=True, timeout=15)
        with _env(), mock.patch.object(forge.subprocess, "run", return_value=done) as run:
            forge.run(["x"], capture=False, check=True)
        run.assert_called_once_with(["gh", "x"], check=True)

    def test_api_get_args(self):
        self.assertEqual(forge.api_get_args("repos/o/r/pulls", state="open", per_page="100"),
                         ["api", "--method", "GET", "-H", "Accept: application/vnd.github+json", "repos/o/r/pulls",
                          "-f", "state=open", "-f", "per_page=100"])


class RealProgram(unittest.TestCase):
    """run() and json() against a small stand-in program named by DELIVERY_FORGE_BIN."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ds349-")
        d = Path(self.tmp.name)
        (d / "fake.py").write_text(
            "import json, sys\n"
            "a = sys.argv[1:]\n"
            "if a[:1] == ['fail']:\n    sys.stderr.write('boom\\n'); sys.exit(3)\n"
            "if a[:1] == ['text']:\n    print('not json'); sys.exit(0)\n"
            "print(json.dumps({'args': a}))\n", encoding="utf-8")
        if os.name == "nt":
            self.bin = d / "fake.cmd"
            self.bin.write_text('@"%s" "%%~dp0fake.py" %%*\r\n' % sys.executable, encoding="utf-8")
        else:
            self.bin = d / "fake"
            self.bin.write_text('#!/bin/sh\nexec "%s" "$(dirname "$0")/fake.py" "$@"\n' % sys.executable,
                                encoding="utf-8")
            self.bin.chmod(0o755)

    def tearDown(self):
        self.tmp.cleanup()

    def test_run_and_json(self):
        with _env(DELIVERY_FORGE_BIN=str(self.bin)):
            p = forge.run(["pr", "list"], text=True, timeout=60)
            self.assertEqual(p.returncode, 0)
            self.assertIn('"pr"', p.stdout)
            self.assertEqual(forge.json(["run", "view", "5"], timeout=60), {"args": ["run", "view", "5"]})
            with self.assertRaises(forge.ForgeError) as cm:
                forge.json(["fail"], timeout=60)
            self.assertEqual(cm.exception.returncode, 3)
            self.assertIn("boom", str(cm.exception))
            with self.assertRaises(forge.ForgeError):
                forge.json(["text"], timeout=60)


class Copies(unittest.TestCase):
    def test_the_two_copies_are_equal(self):
        a, b = (p.read_bytes().replace(b"\r\n", b"\n") for p in COPIES)
        self.assertEqual(a, b, "scripts/forge.py and templates/shared/scripts/delivery/forge.py differ; "
                               "copy one over the other")


def _has_gh(node):
    """True when the expression is the literal "gh" or holds it (`x or "gh"`)."""
    return any(isinstance(n, ast.Constant) and n.value in GH for n in ast.walk(node))


def direct_starts(source):
    """Line numbers where `source` builds a gh command itself: a list or tuple whose first item holds the
    literal "gh", or shutil.which("gh"). Lists given to a `starts_with` matcher and operands of a comparison
    (`prog in ("gh", "gh.exe")`) only match a command line someone typed; they are not starts."""
    tree = ast.parse(source)
    skip = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name == "starts_with":
                skip.update(id(a) for a in n.args)
        if isinstance(n, ast.Compare):
            skip.update(id(x) for x in [n.left, *n.comparators])
    hits = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Tuple) and len(n.elts) == 2 and isinstance(n.elts[1], ast.Name) and n.elts[1].id.startswith("check_"):
            continue  # a (name, check function) row of the doctor, not a command line
        if isinstance(n, (ast.List, ast.Tuple)) and id(n) not in skip and n.elts and _has_gh(n.elts[0]):
            hits.append(n.lineno)
        elif isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name == "which" and n.args and _has_gh(n.args[0]):
                hits.append(n.lineno)
    return sorted(set(hits))


class NoDirectStarts(unittest.TestCase):
    def test_no_script_starts_gh_outside_forge(self):
        found = []
        for folder in (PLUGIN_SCRIPTS, PROJECT_SCRIPTS):
            for path in sorted(folder.glob("*.py")):
                if path.name == "forge.py":
                    continue
                rel = path.relative_to(PLUGIN).as_posix()
                if rel in ALLOW:
                    continue
                for line in direct_starts(path.read_text(encoding="utf-8")):
                    found.append("%s:%d" % (rel, line))
        self.assertEqual(found, [], "these start gh directly; call forge.run / forge.command instead")

    def test_every_allow_entry_names_a_file_and_a_reason(self):
        for rel, reason in ALLOW.items():
            self.assertTrue((PLUGIN / rel).is_file(), rel)
            self.assertTrue(reason.strip(), rel)

    def test_the_scan_catches_each_shape(self):
        shapes = [
            'subprocess.run(["gh", "pr", "view"])',
            'subprocess.run([shutil.which("gh") or "gh", *args])',
            'gh = shutil.which("gh")',
            'if shutil.which("gh") is None: pass',
            'run(["gh"] + argv)',
            'cmd = [os.environ.get("X") or "gh", *args]',
        ]
        for code in shapes:
            self.assertTrue(direct_starts(code), code)
        for code in ('H.starts_with(seg, ["gh", "pr", "merge"])', 'ok = prog in ("gh", "gh.exe")',
                     'toks[0] != "gh"', 'forge.run(["pr", "view"])'):
            self.assertFalse(direct_starts(code), code)


class DL509Reads(unittest.TestCase):
    """DL509: the neutral reads the docs hooks use give neutral names, and None or ForgeError on a failure."""

    def done(self, out="", code=0):
        return subprocess.CompletedProcess([], code, out, "")

    def test_ci_runs_for_renames_fields(self):
        raw = [{"name": "ci", "status": "completed", "conclusion": "success", "url": "u", "createdAt": "c",
                "updatedAt": "d", "headBranch": "b", "event": "push"}]
        with mock.patch.object(forge, "run", return_value=self.done(json.dumps(raw))):
            rows = forge.ci_runs_for("abc")
        self.assertEqual(rows, [{"name": "ci", "status": "completed", "conclusion": "success", "url": "u",
                                 "created_at": "c", "updated_at": "d", "head_branch": "b", "event": "push"}])
        with mock.patch.object(forge, "run", return_value=self.done("", 1)):
            self.assertIsNone(forge.ci_runs_for("abc"))

    def test_pr_commits_and_run_head(self):
        with mock.patch.object(forge, "run", return_value=self.done('{"headRefOid": "h", "mergeCommit": {"oid": "m"}}')):
            self.assertEqual(forge.pr_commits(3), {"head_sha": "h", "merge_sha": "m"})
        with mock.patch.object(forge, "run", return_value=self.done('{"headRefOid": "h", "mergeCommit": null}')):
            self.assertEqual(forge.pr_commits(3)["merge_sha"], "")
        with mock.patch.object(forge, "run", return_value=self.done('{"headBranch": "b", "headSha": "s"}')):
            self.assertEqual(forge.run_head(1), {"head_branch": "b", "head_sha": "s"})
        with mock.patch.object(forge, "run", return_value=self.done("x", 1)):
            self.assertIsNone(forge.run_head(1))

    def test_prs_all(self):
        raw = '[{"number": 7, "headRefName": "a", "state": "OPEN", "mergedAt": null}]'
        with mock.patch.object(forge, "run", return_value=self.done(raw)):
            self.assertEqual(forge.prs_all(), [{"number": 7, "head_ref": "a", "state": "OPEN", "merged_at": None}])
        with mock.patch.object(forge, "run", return_value=self.done("", 2)):
            with self.assertRaises(forge.ForgeError) as cm:
                forge.prs_all()
        self.assertEqual(cm.exception.returncode, 2)
        with mock.patch.object(forge, "run", return_value=self.done("nope")):
            with self.assertRaises(forge.ForgeError) as cm:
                forge.prs_all()
        self.assertEqual(cm.exception.returncode, 0)


if __name__ == "__main__":
    unittest.main()
