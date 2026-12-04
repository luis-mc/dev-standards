#!/usr/bin/env python3
"""DL448: cleanup.py closes the open pull requests of a merged release and sweeps stale branches.

Each case builds a throwaway bare "origin", a working clone that holds the delivery
scripts, and a stub `gh` on PATH that answers from a JSON fixture and logs every call.
Nothing here touches a real repository or GitHub.

Run:  python3 claude/plugins/delivery/tests/test_dl448_cleanup_close.py
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
SCRIPTS = REPO / "claude/plugins/delivery/templates/shared/scripts/delivery"
FILES = ["delivery_common.py", "fast_guards.py", "delivery_log.py", "cleanup.py", "forge.py"]
GATE = {"schema": 1, "track": "test", "default_branch": "main", "setup": [],
        "packages": {"kind": "pnpm-workspace"}, "widen_on": [], "ui_paths": [],
        "steps": [{"name": "guards", "scope": "always", "run": "true"}]}

STUB_GH = r'''
import json, os, sys
argv = sys.argv[1:]
fx = json.load(open(os.environ["GH_STUB_FIXTURE"], encoding="utf-8"))
with open(os.environ["GH_STUB_LOG"], "a", encoding="utf-8") as fh:
    fh.write(json.dumps(argv) + "\n")
def opt(name):
    return argv[argv.index(name) + 1] if name in argv else None
if argv[:2] == ["pr", "list"]:
    key = ("head:" + opt("--head")) if opt("--head") else ("base:" + opt("--base"))
    items = fx["lists"].get(key, [])
    if opt("--state") == "open":
        items = [p for p in items if p["state"] == "OPEN"]
    print(json.dumps(items))
elif argv[:2] == ["pr", "view"]:
    view = fx["views"].get(argv[2])
    if view is None:
        sys.stderr.write("no pull request\n"); sys.exit(1)
    print(json.dumps(view))
elif argv[:2] == ["pr", "close"]:
    if int(argv[2]) in fx.get("close_errors", []):
        sys.stderr.write("HTTP 403: forbidden\n"); sys.exit(1)
else:
    sys.stderr.write("stub gh: unexpected call " + " ".join(argv) + "\n"); sys.exit(1)
'''


def git(*args: str, cwd: Path) -> str:
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(args), p.stderr))
    return p.stdout.strip()


class World:
    def __init__(self, tmp: Path):
        self.origin, self.work, self.stub = tmp / "origin.git", tmp / "work", tmp / "gh"
        git("init", "-q", "--bare", "-b", "main", str(self.origin), cwd=tmp)
        self.work.mkdir()
        self.g("init", "-q", "-b", "main")
        self.g("config", "user.email", "t@example.com")
        self.g("config", "user.name", "t")
        self.g("remote", "add", "origin", self.origin.as_posix())
        d = self.work / "scripts/delivery"
        d.mkdir(parents=True)
        for name in FILES:
            shutil.copy(SCRIPTS / name, d / name)
        (d / "gate.json").write_text(json.dumps(GATE), encoding="utf-8")
        self.write(".gitignore", ".delivery/\n__pycache__/\ndocs/project/\n")
        self.write("README.md", "hello\n")
        self.g("add", "-A")
        self.g("commit", "-q", "-m", "init")
        self.g("push", "-q", "-u", "origin", "main")
        self.stub.mkdir()
        (self.stub / "gh.py").write_text(STUB_GH, encoding="utf-8")
        shim = self.stub / "gh"
        shim.write_text('#!/bin/sh\nexec "%s" "$(dirname "$0")/gh.py" "$@"\n' % sys.executable, encoding="utf-8")
        shim.chmod(shim.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        self.fx: dict = {"lists": {}, "views": {}, "close_errors": []}
        self.log = self.stub / "gh.log"
        self.save()

    def g(self, *args: str) -> str:
        return git(*args, cwd=self.work)

    def write(self, rel: str, text: str) -> None:
        p = self.work / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def save(self) -> None:
        (self.stub / "fixture.json").write_text(json.dumps(self.fx), encoding="utf-8")

    def branch(self, name: str, frm: str = "main", files: dict | None = None) -> str:
        self.g("checkout", "-q", "-B", name, frm)
        for rel, text in (files or {"%s.txt" % name: name + "\n"}).items():
            self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-q", "-m", "work on " + name)
        self.g("push", "-q", "-u", "origin", name)
        self.g("checkout", "-q", "main")
        return self.g("rev-parse", "refs/heads/" + name)

    def on_main(self, files: dict) -> None:
        """A squash merge: the same content lands on main as a new commit."""
        for rel, text in files.items():
            self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-q", "-m", "squash")
        self.g("push", "-q", "origin", "main")

    def pr(self, n: int, head: str, base: str, state: str, sha: str = "") -> None:
        item = {"number": n, "state": state, "headRefName": head, "baseRefName": base,
                "headRefOid": sha or self.g("rev-parse", "refs/heads/" + head), "mergedAt": None}
        self.fx["lists"].setdefault("head:" + head, []).append(item)
        self.fx["lists"].setdefault("base:" + base, []).append(item)
        self.fx["views"][str(n)] = item
        self.save()

    def registry(self, tasks: dict) -> None:
        self.write("docs/project/registry.json", json.dumps(
            {"tasks": [{"id": k, "status": v} for k, v in tasks.items()]}))

    def run(self, *args: str):
        env = dict(os.environ, PATH=os.pathsep.join([str(self.stub), os.environ.get("PATH", "")]),
                   GH_STUB_FIXTURE=str(self.stub / "fixture.json"), GH_STUB_LOG=str(self.log), PYTHONUTF8="1")
        env.pop("DELIVERY_FORGE_BIN", None)
        p = subprocess.run([sys.executable, str(self.work / "scripts/delivery/cleanup.py"), *args, "--json"],
                           cwd=self.work, env=env, capture_output=True, text=True)
        try:
            rows = json.loads(p.stdout)
        except ValueError:
            rows = []
        return p, rows

    def calls(self) -> list[list[str]]:
        if not self.log.exists():
            return []
        return [json.loads(x) for x in self.log.read_text(encoding="utf-8").splitlines() if x]

    def closes(self) -> list[list[str]]:
        return [c for c in self.calls() if c[:2] == ["pr", "close"]]

    def heads(self) -> set[str]:
        out = self.g("ls-remote", "--heads", "origin")
        return {line.split("\trefs/heads/")[1] for line in out.splitlines() if line}


def rows_of(rows: list, branch: str) -> list[dict]:
    return [r for r in rows if r["branch"] == branch]


class CleanupClose(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="dl448-"))
        self.w = World(self.tmp)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def no_comment(self) -> None:
        for call in self.w.calls():
            self.assertFalse({"--comment", "-c", "--body", "-b"} & set(call), call)

    def test_open_pr_on_merged_head_closed_with_delete_branch(self):
        w = self.w
        w.branch("DL900-integration")
        w.branch("DL901-task", frm="DL900-integration")
        w.pr(10, "DL900-integration", "main", "MERGED")
        w.pr(11, "DL901-task", "DL900-integration", "OPEN")
        p, rows = w.run("--pr", "10", "--remote-only")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn(["pr", "close", "11", "--delete-branch"], w.closes())
        self.assertTrue(any(r["status"] == "pr #11 closed" for r in rows_of(rows, "DL901-task")), rows)
        self.assertNotIn("DL901-task", w.heads())
        self.assertNotIn("DL900-integration", w.heads())
        self.no_comment()

    def test_close_error_keeps_pr_and_branch(self):
        w = self.w
        w.branch("DL900-integration")
        w.branch("DL901-task", frm="DL900-integration")
        w.pr(10, "DL900-integration", "main", "MERGED")
        w.pr(11, "DL901-task", "DL900-integration", "OPEN")
        w.fx["close_errors"] = [11]
        w.save()
        p, rows = w.run("--pr", "10", "--remote-only")
        self.assertIn("DL901-task", w.heads())
        self.assertTrue(any(r["status"] == "kept" and "not closed" in r["detail"]
                            for r in rows_of(rows, "DL901-task")), rows)

    def test_built_integration_not_on_main_keeps_prs(self):
        w = self.w
        w.registry({"DL910": "Dropped", "DL911": "Waiting"})
        w.branch("DL910-integration", files={"a.txt": "new\n"})
        w.branch("DL911-a", frm="DL910-integration")
        w.pr(21, "DL911-a", "DL910-integration", "OPEN")
        p, rows = w.run("--sweep", "--remote-only")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertEqual(w.closes(), [])
        self.assertIn("DL910-integration", w.heads())
        self.assertTrue(any("1 file(s) not on main" in r["detail"] for r in rows_of(rows, "DL910-integration")), rows)

    def test_squash_merged_integration_closes_prs(self):
        w = self.w
        w.registry({"DL920": "Live", "DL921": "Waiting"})
        w.branch("DL920-integration", files={"b.txt": "done\n"})
        w.branch("DL921-a", frm="DL920-integration", files={"b.txt": "done\n", "c.txt": "c\n"})
        w.on_main({"b.txt": "done\n", "README.md": "changed later\n"})
        w.pr(22, "DL921-a", "DL920-integration", "OPEN")
        p, rows = w.run("--sweep", "--remote-only")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn(["pr", "close", "22", "--delete-branch"], w.closes())
        self.assertNotIn("DL920-integration", w.heads())
        self.no_comment()

    def test_dropped_task_swept(self):
        w = self.w
        w.registry({"DL930": "Dropped", "DL931": "Dropped"})
        w.branch("DL930-x")
        w.branch("DL931-y")
        w.pr(31, "DL930-x", "main", "OPEN")
        p, rows = w.run("--sweep", "--remote-only")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn(["pr", "close", "31", "--delete-branch"], w.closes())
        self.assertNotIn("DL931-y", w.heads())
        self.assertTrue(any(r["status"] == "deleted" for r in rows_of(rows, "DL931-y")), rows)
        self.no_comment()

    def test_live_task_swept_unless_open_pr(self):
        w = self.w
        w.registry({"DL940": "Live", "DL941": "Live", "DL942": "Waiting"})
        w.branch("DL940-z")
        w.branch("DL941-w")
        w.branch("DL942-v")
        w.pr(41, "DL941-w", "main", "OPEN")
        p, rows = w.run("--sweep", "--remote-only")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        heads = w.heads()
        self.assertNotIn("DL940-z", heads)
        self.assertIn("DL941-w", heads)
        self.assertIn("DL942-v", heads)
        self.assertEqual(w.closes(), [])

    def test_keep_list_never_deleted(self):
        w = self.w
        w.registry({"DL950": "Live", "DL960": "Dropped", "DL970": "Live"})
        w.branch("ci-pass-records")
        w.branch("DL950-keepme")
        w.branch("DL960-linked")
        w.branch("DL970-gone")
        w.write(".delivery/config.json", json.dumps({"cleanup": {"keep_branches": ["DL95*-keep*"]}}))
        w.write("docs/project/page.html", '<a href="https://github.com/o/r/tree/DL960-linked/docs">x</a>')
        p, rows = w.run("--sweep", "--remote-only")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        heads = w.heads()
        for name in ("main", "ci-pass-records", "DL950-keepme", "DL960-linked"):
            self.assertIn(name, heads)
        self.assertNotIn("DL970-gone", heads)
        self.assertTrue(any("keep list" in r["detail"] for r in rows_of(rows, "DL950-keepme")), rows)
        self.assertTrue(any("artifact" in r["detail"] for r in rows_of(rows, "DL960-linked")), rows)

    def test_missing_registry_does_nothing(self):
        w = self.w
        w.branch("DL980-a")
        w.pr(81, "DL980-a", "main", "OPEN")
        before = w.heads()
        p, rows = w.run("--sweep", "--remote-only")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertIn("no project record", p.stderr)
        self.assertEqual(w.heads(), before)
        self.assertEqual(w.closes(), [])

    def test_dry_run_mutates_nothing(self):
        w = self.w
        w.registry({"DL930": "Dropped", "DL940": "Live"})
        w.branch("DL900-integration")
        w.branch("DL901-task", frm="DL900-integration")
        w.branch("DL930-x")
        w.branch("DL940-z")
        w.pr(10, "DL900-integration", "main", "MERGED")
        w.pr(11, "DL901-task", "DL900-integration", "OPEN")
        w.pr(31, "DL930-x", "main", "OPEN")
        before = w.heads()
        p, rows = w.run("--pr", "10", "--remote-only", "--dry-run")
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout)
        self.assertEqual(w.closes(), [])
        self.assertEqual(w.heads(), before)
        statuses = {r["status"] for r in rows}
        self.assertIn("would close pr #11", statuses)
        self.assertIn("would close pr #31", statuses)
        self.assertTrue(any(r["status"] == "would delete" for r in rows_of(rows, "DL940-z")), rows)


if __name__ == "__main__":
    unittest.main()
