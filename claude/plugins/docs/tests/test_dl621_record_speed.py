"""DL621: a status change, render and refresh on a large record do each piece of work once. The output stays the same.

Covers: the release duplicate check by count, the DOM index, the content read kept per command, the record-state
findings cache, the git answers asked once, and LF in every file the record writes."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SCRIPT = SCRIPTS / "project_artifacts.py"
GIT = ["git", "-c", "user.email=a@b", "-c", "user.name=n"]


def load_module():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("pa621", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run(cwd, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(cwd), capture_output=True, text=True)


class SpeedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name).resolve() / "repo"
        cls.root.mkdir()
        subprocess.run([*GIT, "init", "-q", "-b", "main"], cwd=cls.root, check=True)
        subprocess.run([*GIT, "commit", "-q", "--allow-empty", "-m", "i"], cwd=cls.root, check=True)
        (cls.root / ".gitignore").write_text(".claude/\n")
        for c in (["init", "--project", "Demo", "--project-prefix", "DM", "--progress-branch", "no"],
                  ["feature-new", "--key", "site", "--title", "Feature: Site", "--prefix", "ST", "--apps", "demo"],
                  ["task-add", "--owner", "site", "--item", "First", "--detail", "d", "--expected", "05 Jan ~10:00",
                   "--status", "Running", "--no-release", "background watcher for the session"]):
            r = run(cls.root, *c)
            assert r.returncode == 0, (c, r.stderr)
        reg_path = cls.root / "docs" / "project" / "registry.json"
        reg = json.loads(reg_path.read_text())
        first = reg["tasks"][0]
        for n in range(2, 260):                       # a record of a few hundred rows
            row = dict(first, id="ST%d" % n, status="Live", expected="02 Jan", item="Row %d" % n)
            row.pop("no_release", None)
            row.pop("expected_basis", None)
            row.pop("started", None)
            reg["tasks"].append(row)
        reg_path.write_text(json.dumps(reg, indent=2) + "\n")
        r = run(cls.root, "render")
        assert r.returncode == 0, r.stderr

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def record_files(self):
        d = self.root / "docs" / "project"
        return {p.relative_to(d).as_posix(): p.read_bytes() for p in sorted(d.rglob("*")) if p.is_file()}

    def test_release_count_matches_the_scan(self):
        pa = load_module()
        a = {"id": "DM1", "release": 3, "status": "Running"}
        b = {"id": "DM2", "release": 3, "status": "Running"}
        c = {"id": "DM3", "release": 4, "status": "Running"}
        d = {"id": "DM4", "status": "Running"}
        by_id = {t["id"]: t for t in (a, b, c, d)}
        counts = pa.release_counts(by_id)
        for task in (a, b, c, d, {"id": "DM9", "release": 3}):
            self.assertEqual(pa.release_problems(task, by_id), pa.release_problems(task, by_id, counts), task)

    def test_dom_index_matches_a_plain_walk(self):
        sys.path.insert(0, str(SCRIPTS))
        import render_artifacts as R
        html = ('<main><section id="s0"><h2><span class="a b">1</span></h2><p class="x">t</p><br>'
                '<div><p class="x">u</p><span class="a">v</span></div></section><p>w</p></main>')
        root = R.parse_dom(html)

        def walk(node):
            for child in node.children:
                if child.tag != "#text":
                    yield child
                    yield from walk(child)
        plain = list(walk(root))
        self.assertEqual([id(n) for n in R.elements(root)], [id(n) for n in plain])
        self.assertEqual([id(n) for n in R.find_all(root, "p")], [id(n) for n in plain if n.tag == "p"])
        self.assertEqual([id(n) for n in R.find_all(root, "p", "x")],
                         [id(n) for n in plain if n.tag == "p" and R.has_class(n, "x")])
        self.assertEqual([id(n) for n in R.find_all(root, None, "a")],
                         [id(n) for n in plain if R.has_class(n, "a")])
        self.assertIs(R.find(root, "div"), next(n for n in plain if n.tag == "div"))
        self.assertIsNone(R.find(root, "table"))
        sub = R.find(root, "section")
        self.assertEqual([id(n) for n in R.elements(sub)], [id(n) for n in walk(sub)])

    def test_content_is_read_once_and_a_change_is_seen(self):
        sys.path.insert(0, str(SCRIPTS))
        import render_artifacts as R
        rec_dir = str(self.root / "docs" / "project")
        R.clear_caches()
        a = R.load_content(rec_dir, "site")
        a["meta"]["title"] = "changed by the caller"                     # a caller's edit never reaches the next reader
        b = R.load_content(rec_dir, "site")
        self.assertNotEqual(b["meta"]["title"], "changed by the caller")
        meta = self.root / "docs" / "project" / "content" / "site" / "meta.json"
        before = meta.read_text()
        try:
            data = json.loads(before)
            data["hero"] = "Other words."
            meta.write_text(json.dumps(data, indent=2))
            self.assertEqual(R.load_content(rec_dir, "site")["meta"]["hero"], "Other words.")
        finally:
            meta.write_text(before)
            R.clear_caches()

    def test_a_status_change_checks_each_page_a_bounded_number_of_times(self):
        pa = load_module()
        calls = []
        real = pa.R.check_html

        def counting(*a, **k):
            calls.append(a[1])
            return real(*a, **k)
        pa.R.check_html = counting
        cwd = os.getcwd()
        try:
            os.chdir(str(self.root))
            (self.root / ".claude" / "artifacts-publish" / "findings-cache.json").unlink(missing_ok=True)
            code = pa.main(["set-task-status", "ST1", "Running", "--expected", "06 Jan ~10:00", "--no-release", "background watcher for the session"])
        finally:
            os.chdir(cwd)
            pa.R.check_html = real
        self.assertEqual(code, 0)
        # two pages: each is checked once before and once after the change (it was five to six times)
        self.assertLessEqual(len(calls), 4, calls)

    def test_findings_cache_hits_for_the_same_state_and_misses_after_a_change(self):
        cache = self.root / ".claude" / "artifacts-publish" / "findings-cache.json"
        cache.unlink(missing_ok=True)
        self.assertEqual(run(self.root, "render").returncode, 0)
        self.assertTrue(cache.is_file())
        first = self.record_files()
        key_before = set(json.loads(cache.read_text())["entries"])
        r = run(self.root, "render")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.record_files(), first)                      # the second run changes nothing
        self.assertTrue(key_before <= set(json.loads(cache.read_text())["entries"]))
        # a change to the record is never answered from the cache: an invalid row is found by the check
        reg_path = self.root / "docs" / "project" / "registry.json"
        good = reg_path.read_text()
        try:
            reg = json.loads(good)
            reg["tasks"][-1]["detail"] = "x" * 700
            reg_path.write_text(json.dumps(reg, indent=2) + "\n")
            r = run(self.root, "check")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("detail is longer", r.stdout + r.stderr)
        finally:
            reg_path.write_text(good)

    def test_a_broken_cache_file_is_ignored(self):
        cache = self.root / ".claude" / "artifacts-publish" / "findings-cache.json"
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text("{not json")
        r = run(self.root, "render")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIsInstance(json.loads(cache.read_text())["entries"], dict)

    def test_no_file_the_record_writes_has_a_carriage_return(self):
        r = run(self.root, "set-task-status", "ST1", "Running", "--expected", "07 Jan ~10:00", "--no-release", "background watcher for the session")
        self.assertEqual(r.returncode, 0, r.stderr)
        for name, data in self.record_files().items():
            self.assertNotIn(b"\r", data, name)
        for p in (self.root / ".claude").rglob("*"):
            if p.is_file() and p.suffix in (".json", ".html"):
                self.assertNotIn(b"\r", p.read_bytes(), str(p))

    def test_git_shape_is_asked_once(self):
        pa = load_module()
        calls = []
        real = pa.subprocess.run

        def counting(cmd, *a, **k):
            calls.append(cmd)
            return real(cmd, *a, **k)
        pa.subprocess.run = counting
        try:
            for _ in range(3):
                pa.git_out(self.root, "rev-parse", "--git-dir")
        finally:
            pa.subprocess.run = real
        self.assertEqual(len([c for c in calls if "rev-parse" in c]), 1)


if __name__ == "__main__":
    unittest.main()
