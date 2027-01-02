"""DL622: two branches that each add or change tasks merge with no hand work.

The merge is by meaning (record_merge.py), the result does not depend on which side is which, the file format is
unchanged, and the git merge driver is installed only by `install-merge-driver`."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
SCRIPT = SCRIPTS / "project_artifacts.py"
sys.path.insert(0, str(SCRIPTS))
import record_merge as RM  # noqa: E402

GIT = ["git", "-c", "user.email=a@b", "-c", "user.name=n", "-c", "commit.gpgsign=false"]


def row(tid, **kw):
    base = {"id": tid, "owner": "project", "app": "", "status": "To do", "item": "I " + tid, "detail": "d",
            "expected": "", "changed": "2027-01-01T10:00+00:00"}
    base.update(kw)
    return base


def reg(*rows, updated="2027-01-01T10:00+00:00"):
    return {"spec": "ARTIFACTSPEC 1.0.0", "updated": updated, "tasks": list(rows)}


class MergeByMeaning(unittest.TestCase):
    def both_ways(self, b, o, t):
        a, notes = RM.merge_registry(b, o, t)
        c, _ = RM.merge_registry(b, t, o)
        self.assertEqual(a, c, "the result depends on which side is which")
        return a, notes

    def test_each_side_adds_a_row(self):
        b = reg(row("DM1"))
        o = reg(row("DM1"), row("DM2", item="ours"), updated="2027-01-02T10:00+00:00")
        t = reg(row("DM1"), row("DM3", item="theirs"), updated="2027-01-03T10:00+00:00")
        out, notes = self.both_ways(b, o, t)
        self.assertEqual([r["id"] for r in out["tasks"]], ["DM1", "DM2", "DM3"])
        self.assertEqual(out["updated"], "2027-01-03T10:00+00:00")
        self.assertEqual(notes, [])

    def test_a_row_changed_on_each_side_in_a_different_field_keeps_both(self):
        b = reg(row("DM1"))
        o = reg(row("DM1", status="Live", changed="2027-01-02T10:00+00:00"))
        t = reg(row("DM1", detail="new words", changed="2027-01-02T11:00+00:00"))
        out, _ = self.both_ways(b, o, t)
        r = out["tasks"][0]
        self.assertEqual((r["status"], r["detail"], r["changed"]), ("Live", "new words", "2027-01-02T11:00+00:00"))

    def test_the_same_field_changed_on_both_sides_takes_the_later_row(self):
        b = reg(row("DM1"))
        o = reg(row("DM1", status="Live", changed="2027-01-02T10:00+00:00"))
        t = reg(row("DM1", status="Dropped", changed="2027-01-02T12:00+00:00"))
        out, _ = self.both_ways(b, o, t)
        self.assertEqual(out["tasks"][0]["status"], "Dropped")

    def test_the_same_id_taken_by_two_rows_renumbers_the_later_one(self):
        b = reg(row("DM1"))
        o = reg(row("DM1"), row("DM2", item="ours", changed="2027-01-02T10:00+00:00"))
        t = reg(row("DM1"), row("DM2", item="theirs", changed="2027-01-02T11:00+00:00"),
                row("DM3", item="follows theirs", rides="DM2", changed="2027-01-02T11:05+00:00"))
        out, notes = self.both_ways(b, o, t)
        ids = {r["id"]: r for r in out["tasks"]}
        self.assertEqual(sorted(ids), ["DM1", "DM2", "DM3", "DM4"])
        self.assertEqual(ids["DM2"]["item"], "ours")
        self.assertEqual(ids["DM4"]["item"], "theirs")
        self.assertEqual(ids["DM3"]["rides"], "DM4")                          # the row that pointed at it follows
        self.assertEqual(len(notes), 1)

    def test_a_row_removed_on_one_side_and_left_alone_on_the_other_is_removed(self):
        b = reg(row("DM1"), row("DM2"))
        out, _ = self.both_ways(b, reg(row("DM1")), reg(row("DM1"), row("DM2")))
        self.assertEqual([r["id"] for r in out["tasks"]], ["DM1"])

    def test_rows_are_stored_in_id_order_and_a_missing_base_works(self):
        out, _ = self.both_ways({}, reg(row("DM10"), row("DM2")), reg(row("DM3")))
        self.assertEqual([r["id"] for r in out["tasks"]], ["DM2", "DM3", "DM10"])

    def test_manifest_lists_of_entries_merge_by_key(self):
        def m(feats, updated):
            return {"spec": "s", "updated": updated, "project_prefixes": ["DM"], "feature_artifacts": feats}
        f1 = {"key": "a", "title": "Feature: A", "updated": "2027-01-01T10:00+00:00"}
        b = m([f1], "2027-01-01T10:00+00:00")
        o = m([dict(f1, updated="2027-01-02T10:00+00:00"), {"key": "c", "title": "Feature: C"}], "2027-01-02T10:00+00:00")
        t = m([dict(f1, updated="2027-01-03T10:00+00:00"), {"key": "b", "title": "Feature: B"}], "2027-01-03T10:00+00:00")
        t["project_prefixes"] = ["DM", "ZZ"]
        a, _ = RM.merge_manifest(b, o, t)
        c, _ = RM.merge_manifest(b, t, o)
        self.assertEqual(a, c)
        self.assertEqual([f["key"] for f in a["feature_artifacts"]], ["a", "b", "c"])
        self.assertEqual(a["feature_artifacts"][0]["updated"], "2027-01-03T10:00+00:00")
        self.assertEqual(a["project_prefixes"], ["DM", "ZZ"])
        self.assertEqual(a["updated"], "2027-01-03T10:00+00:00")

    def test_history_keeps_each_entry_once_newest_first(self):
        b = [{"date": "01 Jan 10:00", "change": "x"}]
        o = [{"date": "02 Jan 10:00", "change": "o"}] + b
        t = [{"date": "03 Jan 10:00", "change": "t"}] + b
        a, _ = RM.merge_history(b, o, t)
        c, _ = RM.merge_history(b, t, o)
        self.assertEqual(a, c)
        self.assertEqual([e["change"] for e in a], ["t", "o", "x"])

    def test_a_page_keeps_our_text_and_says_to_render(self):
        text, notes = RM.merge_texts("docs/project/feature-a.html", "b", "ours", "theirs")
        self.assertEqual(text, "ours")
        self.assertTrue(notes)

    def test_the_output_keeps_the_file_format(self):
        text, _ = RM.merge_texts("docs/project/registry.json", json.dumps(reg(row("DM1"))),
                                 json.dumps(reg(row("DM1"), row("DM2"))), json.dumps(reg(row("DM1"), row("DM3"))))
        self.assertEqual(text, json.dumps(json.loads(text), indent=2, ensure_ascii=False) + "\n")
        self.assertNotIn("\r", text)

    def test_a_file_that_is_not_json_is_an_error_not_a_guess(self):
        with self.assertRaises(RM.MergeError):
            RM.merge_texts("docs/project/registry.json", "{}", "{not json", "{}")


def run(cwd, *args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], cwd=str(cwd), capture_output=True, text=True)


def git(cwd, *args, check=True):
    return subprocess.run([*GIT, *args], cwd=str(cwd), capture_output=True, text=True, check=check)


class GitMerge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve() / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "i")
        (self.root / ".gitignore").write_text(".claude/\n")
        for c in (["init", "--project", "Demo", "--project-prefix", "DM", "--progress-branch", "no"],
                  ["feature-new", "--key", "site", "--title", "Feature: Site", "--prefix", "ST", "--apps", "demo"]):
            self.ok(run(self.root, *c))
        for n in range(3):
            self.ok(run(self.root, "task-add", "--owner", "site", "--item", "Base %d" % n, "--detail", "d",
                        "--expected", "05 Jan", "--status", "To do"))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "record")

    def tearDown(self):
        self.tmp.cleanup()

    def ok(self, r):
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def branch(self, name, *commands):
        git(self.root, "checkout", "-q", "-b", name, "main")
        for c in commands:
            self.ok(run(self.root, *c))
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", name)

    def add(self, item):
        return ["task-add", "--owner", "site", "--item", item, "--detail", "d", "--expected", "06 Jan", "--status", "To do"]

    def ids(self):
        return [t["id"] for t in json.loads((self.root / "docs/project/registry.json").read_text())["tasks"]]

    def test_without_the_driver_the_record_conflicts(self):
        self.branch("one", self.add("one"))
        self.branch("two", self.add("two"))
        m = git(self.root, "merge", "--no-edit", "one", check=False)
        self.assertNotEqual(m.returncode, 0, "this test needs a real conflict to mean anything")

    def test_nothing_installs_the_driver_by_itself(self):
        self.assertFalse((self.root / ".gitattributes").exists())
        cfg = git(self.root, "config", "--local", "--get-regexp", "^merge\\.", check=False)
        self.assertEqual(cfg.stdout.strip(), "")

    def test_with_the_driver_two_branches_merge_clean_and_render(self):
        self.ok(run(self.root, "install-merge-driver"))
        self.assertIn("merge=luismc-record", (self.root / ".gitattributes").read_text())
        git(self.root, "add", ".gitattributes")
        git(self.root, "commit", "-q", "-m", "attrs")
        self.branch("one", self.add("one"), ["set-task-status", "ST1", "Live"])
        self.branch("two", self.add("two"), ["set-task-status", "ST2", "Live"])
        m = git(self.root, "merge", "--no-edit", "one", check=False)
        self.assertEqual(m.returncode, 0, m.stdout + m.stderr)
        self.assertEqual(self.ids(), ["ST1", "ST2", "ST3", "ST4", "ST5"])
        tasks = {t["id"]: t for t in json.loads((self.root / "docs/project/registry.json").read_text())["tasks"]}
        self.assertEqual((tasks["ST1"]["status"], tasks["ST2"]["status"]), ("Live", "Live"))
        self.ok(run(self.root, "render"))
        self.ok(run(self.root, "check"))
        for p in (self.root / "docs/project").rglob("*"):
            if p.is_file():
                self.assertNotIn(b"\r", p.read_bytes(), p.name)
                self.assertNotIn(b"<<<<<<<", p.read_bytes(), p.name)

    def test_the_result_is_the_same_whichever_branch_is_merged_into_which(self):
        self.ok(run(self.root, "install-merge-driver"))
        git(self.root, "add", ".gitattributes")
        git(self.root, "commit", "-q", "-m", "attrs")
        self.branch("one", self.add("one"))
        self.branch("two", self.add("two"))
        git(self.root, "checkout", "-q", "one")
        self.assertEqual(git(self.root, "merge", "--no-edit", "two", check=False).returncode, 0)
        first = (self.root / "docs/project/registry.json").read_bytes()
        git(self.root, "checkout", "-q", "-f", "two")
        self.assertEqual(git(self.root, "merge", "--no-edit", "one", check=False).returncode, 0)
        self.assertEqual((self.root / "docs/project/registry.json").read_bytes(), first)

    def test_resolve_merges_the_files_a_plain_merge_left_unmerged(self):
        self.branch("one", self.add("one"))
        self.branch("two", self.add("two"))
        m = git(self.root, "merge", "--no-edit", "one", check=False)
        self.assertNotEqual(m.returncode, 0)
        r = self.ok(run(self.root, "record-merge", "--resolve"))
        self.assertIn("render", r.stdout)
        self.assertEqual(self.ids(), ["ST1", "ST2", "ST3", "ST4", "ST5"])
        self.assertNotIn("<<<<<<<", (self.root / "docs/project/registry.json").read_text())
        self.assertNotIn("<<<<<<<", (self.root / "docs/project/manifest.json").read_text())
        git(self.root, "add", "-A")
        self.ok(run(self.root, "render"))
        self.ok(run(self.root, "check"))

    def test_remove_takes_the_driver_out_again(self):
        self.ok(run(self.root, "install-merge-driver"))
        self.ok(run(self.root, "install-merge-driver", "--remove"))
        self.assertFalse((self.root / ".gitattributes").exists())
        cfg = git(self.root, "config", "--local", "--get-regexp", "^merge\\.", check=False)
        self.assertEqual(cfg.stdout.strip(), "")


class Publisher(unittest.TestCase):
    def test_the_publisher_asks_the_script_for_the_record_folder(self):
        ts = (SCRIPTS.parent / "hooks" / "full-progress-publisher.ts").read_text(encoding="utf-8")
        code = [ln for ln in ts.splitlines() if "docs/project" in ln and not ln.lstrip().startswith("//")]
        self.assertEqual(len(code), 1, code)                      # the default, named in one place
        self.assertIn("DEFAULT_RECORD = 'docs/project'", code[0])
        self.assertIn("py($, ['path'])", ts)
        self.assertIn("await resolveRecord($)", ts)
        self.assertNotIn("'docs/project/registry.json'", ts)
        self.assertNotIn("'docs/project/manifest.json'", ts)


if __name__ == "__main__":
    unittest.main()
