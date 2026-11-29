"""D358, ARTIFACTSPEC R5.67: repository-wide decisions in <record_dir>/content/project/decisions.json.

Same row format as a feature's decisions.json, written by export-content and edit-content with `project`
as the owner. Decision IDs are one series across the record: the project file's IDs rise and leave gaps, and
a feature's series steps over the IDs the project file holds. Full Progress and decisions.md list them.
"""
import json
import sys
import unittest

from test_dl228_record_messages import RecordCase, SCRIPT


def dec(did, q="Q?", status="decided"):
    out = {"id": did, "question": q, "status": status, "asked": "2026-11-20",
           "options": [{"label": "A", "summary": "first"}, {"label": "B", "summary": "second"}],
           "chosen": "A" if status == "decided" else None, "decided": "2026-11-21" if status == "decided" else None}
    return out


class ProjectDecisions(RecordCase):
    def put(self, name, decisions):
        d = self.root / ("export-" + name)
        if not d.exists():
            self.ok("export-content", name, "--to", str(d))
        (d / "decisions.json").write_text(json.dumps({"decisions": decisions}), encoding="utf-8")
        return d

    def check(self):
        import subprocess
        from test_dl228_record_messages import ENV
        r = subprocess.run([sys.executable, str(SCRIPT), "check"], cwd=str(self.root), capture_output=True, text=True, env=ENV)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def record(self):
        return self.root / "docs" / "artifacts"

    def test_edit_content_writes_the_project_file(self):
        self.ok("edit-content", "alpha", "--from", str(self.put("alpha", [dec("D1"), dec("D2")])))
        self.ok("edit-content", "project", "--from", str(self.put("project", [dec("D3", "Whole repo?")])))
        data = json.loads((self.record() / "content" / "project" / "decisions.json").read_text("utf-8"))
        self.assertEqual([d["id"] for d in data["decisions"]], ["D3"])
        self.check()
        man = json.loads((self.record() / "manifest.json").read_text("utf-8"))
        fp = (self.record() / man["full_progress_artifact"]["file"]).read_text("utf-8")
        self.assertIn("Project decisions", fp)
        self.assertIn('data-decision="D3"', fp)

    def test_export_content_project_round_trips(self):
        self.ok("edit-content", "project", "--from", str(self.put("project", [dec("D1")])))
        d = self.root / "again"
        self.ok("export-content", "project", "--to", str(d))
        self.assertEqual(json.loads((d / "decisions.json").read_text("utf-8"))["decisions"][0]["id"], "D1")

    def test_one_series_a_feature_steps_over_project_ids(self):
        self.ok("edit-content", "alpha", "--from", str(self.put("alpha", [dec("D1")])))
        self.ok("edit-content", "project", "--from", str(self.put("project", [dec("D2")])))
        code, out, err = self.run_cmd("edit-content", "alpha", "--from", str(self.put("alpha", [dec("D1"), dec("D2")])))
        self.assertEqual(code, 1, out + err)
        self.assertIn("D3", err)
        self.ok("edit-content", "alpha", "--from", str(self.put("alpha", [dec("D1"), dec("D3")])))
        self.check()

    def test_a_project_id_used_by_a_feature_is_refused(self):
        self.ok("edit-content", "alpha", "--from", str(self.put("alpha", [dec("D1"), dec("D2")])))
        code, out, err = self.run_cmd("edit-content", "project", "--from", str(self.put("project", [dec("D2")])))
        self.assertEqual(code, 1, out + err)
        self.assertIn("R5.67", out + err)
        self.assertFalse((self.record() / "content" / "project" / "decisions.json").exists())

    def test_project_ids_rise_and_decisions_stay(self):
        code, out, err = self.run_cmd("edit-content", "project", "--from", str(self.put("project", [dec("D5"), dec("D4")])))
        self.assertEqual(code, 1, out + err)
        self.ok("edit-content", "project", "--from", str(self.put("project", [dec("D4"), dec("D9")])))
        code, out, err = self.run_cmd("edit-content", "project", "--from", str(self.put("project", [dec("D4")])))
        self.assertEqual(code, 1, out + err)
        self.assertIn("never removed", err)

    def test_project_folder_holds_decisions_only(self):
        d = self.put("project", [dec("D1")])
        (d / "notes.html").write_text("<p>x</p>", encoding="utf-8")
        code, out, err = self.run_cmd("edit-content", "project", "--from", str(d))
        self.assertEqual(code, 1, out + err)

    def test_decisions_md_lists_project_decisions(self):
        self.ok("edit-content", "project", "--from", str(self.put("project", [dec("D7", "Whole repo?")])))
        sys.path.insert(0, str(SCRIPT.parent))
        import docs_index as I
        rows = I.collect_decisions(self.root, {"record_dir": "docs/artifacts"})
        self.assertIn(("project", "D7"), [(r["scope"], r["id"]) for r in rows])
        md = I.decisions_md(rows)
        self.assertIn("| project | D7 | Whole repo? |", md)


if __name__ == "__main__":
    unittest.main()
