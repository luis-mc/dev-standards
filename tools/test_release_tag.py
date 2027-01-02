#!/usr/bin/env python3
"""Tests for tools/release_tag.py on a scratch repository. Run: python3 -I tools/test_release_tag.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_tag as rt  # noqa: E402

TOOL = Path(__file__).resolve().parent / "release_tag.py"


def sh(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=fx", "-c", "user.email=fx@example.invalid", *args],
                          cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def manifest(root, plugin, version):
    p = Path(root) / "claude" / "plugins" / plugin / ".claude-plugin"
    p.mkdir(parents=True, exist_ok=True)
    (p / "plugin.json").write_text(json.dumps({"name": "luismc-" + plugin, "version": version}))


def commit(root, message):
    sh(root, "add", "-A")
    sh(root, "commit", "-q", "-m", message)


class ReleaseTagTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = self._tmp.name
        sh(self.root, "init", "-q", "-b", "main")
        manifest(self.root, "docs", "1.0.0")
        manifest(self.root, "audits", "2.0.0")
        commit(self.root, "start")

    def tearDown(self):
        self._tmp.cleanup()

    def fold(self, docs="1.1.0"):
        manifest(self.root, "docs", docs)
        commit(self.root, "Release RELEASE-12: fold change notes")

    def test_plain_commit_gets_no_tag(self):
        self.assertEqual(rt.plan("HEAD", self.root), [])
        self.assertEqual(rt.main(["--repo", self.root]), 0)
        self.assertEqual(sh(self.root, "tag"), "")

    def test_fold_commit_tags_release_and_changed_plugin_only(self):
        self.fold()
        tags = [t for t, _ in rt.plan("HEAD", self.root)]
        self.assertEqual(tags, ["release-12", "luismc-docs-v1.1.0"])

    def test_fold_without_version_change_tags_only_the_release(self):
        manifest(self.root, "docs", "1.0.0")
        (Path(self.root) / "x.txt").write_text("x")
        commit(self.root, "Release RELEASE-13: fold change notes")
        self.assertEqual([t for t, _ in rt.plan("HEAD", self.root)], ["release-13"])

    def test_writes_annotated_tags_at_the_fold_commit(self):
        self.fold()
        self.assertEqual(rt.main(["--repo", self.root]), 0)
        head = sh(self.root, "rev-parse", "HEAD")
        self.assertEqual(sh(self.root, "rev-parse", "release-12^{commit}"), head)
        self.assertEqual(sh(self.root, "cat-file", "-t", "release-12"), "tag")
        self.assertIn("luismc-docs-v1.1.0", sh(self.root, "tag").split())

    def test_second_run_changes_nothing(self):
        self.fold()
        rt.main(["--repo", self.root])
        before = sh(self.root, "tag")
        self.assertEqual(rt.main(["--repo", self.root]), 0)
        self.assertEqual(sh(self.root, "tag"), before)

    def test_tag_elsewhere_is_never_moved(self):
        sh(self.root, "tag", "release-12")
        self.fold()
        old = sh(self.root, "rev-parse", "release-12")
        self.assertEqual(rt.main(["--repo", self.root]), 1)
        self.assertEqual(sh(self.root, "rev-parse", "release-12"), old)

    def test_dry_run_writes_nothing(self):
        self.fold()
        self.assertEqual(rt.main(["--repo", self.root, "--dry-run"]), 0)
        self.assertEqual(sh(self.root, "tag"), "")

    def test_push_sends_the_new_tags_only(self):
        remote = tempfile.TemporaryDirectory()
        try:
            sh(remote.name, "init", "-q", "--bare")
            sh(self.root, "remote", "add", "origin", remote.name)
            self.fold()
            self.assertEqual(rt.main(["--repo", self.root, "--push"]), 0)
            self.assertEqual(set(sh(remote.name, "tag").split()), {"release-12", "luismc-docs-v1.1.0"})
        finally:
            remote.cleanup()

    def test_first_commit_has_no_parent(self):
        sh(self.root, "checkout", "-q", "--orphan", "fresh")
        manifest(self.root, "docs", "3.0.0")
        commit(self.root, "Release RELEASE-1: fold change notes")
        self.assertIn("release-1", [t for t, _ in rt.plan("HEAD", self.root)])

    def test_cli_runs(self):
        self.fold()
        p = subprocess.run([sys.executable, str(TOOL), "--repo", self.root, "--dry-run"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn("release-12", p.stdout)


if __name__ == "__main__":
    unittest.main()
