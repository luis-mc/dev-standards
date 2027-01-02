"""DL624: spec_get, Q1 (a requirement no test names), the context budget (B1-B4) and the owner approval record (A1)."""
import contextlib
import io
import unittest
from _helpers import *  # noqa
import docs_budget as BG
import docs_check as C
import docs_index as I
import docs_lib as D
import docs_reqs as RQ
import spec_get as SG

REQS = """# T

## 5. Functional requirements

**R5.1** — Proven by a table row.

**R5.2** — Named only in a test file.

**R5.3** — Has a continuation
that runs on two lines.

**R5.4** — Nothing names it.

- **R5.10** — Ten, named by the test too.

- **R5.5** — (retired) gone.

## 9. How it is proven

| Requirement | Test |
|---|---|
| R5.1 | `tests/test_it.py` |
"""
TEST_SRC = "# proves R5.2 and R5.10\n"


def proj(spec_body=REQS, files=None):
    d = project({"docs/features/import/spec.md": spec(code="[src/**]", body=spec_body), "tests/test_it.py": TEST_SRC, **(files or {})})
    I.build(d)
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "base")
    return d


def cli(mod, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = mod.main(argv)
    return rc, out.getvalue(), err.getvalue()


class SpecGetTests(unittest.TestCase):
    def setUp(self):
        self.d = proj()

    def test_prints_one_requirement_with_its_continuation(self):
        rc, out, _ = cli(SG, ["--root", str(self.d), "import", "R5.3"])
        self.assertEqual(rc, 0)
        self.assertIn("R5.3** — Has a continuation\nthat runs on two lines.", out)
        self.assertNotIn("R5.4", out)

    def test_r5_1_does_not_print_r5_10(self):
        rc, out, _ = cli(SG, ["--root", str(self.d), "import", "R5.1"])
        self.assertEqual(rc, 0)
        self.assertIn("Proven by a table row.", out)
        self.assertNotIn("Ten", out)

    def test_not_found_exits_1(self):
        rc, _out, err = cli(SG, ["--root", str(self.d), "R99.99"])
        self.assertEqual((rc, "not found" in err), (1, True))

    def test_several_specs_and_no_name_exits_2(self):
        w(self.d, "docs/features/other/spec.md", spec(fid="other", body=REQS))
        rc, out, err = cli(SG, ["--root", str(self.d), "R5.1"])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("import, other", err)
        rc, out, _ = cli(SG, ["--root", str(self.d), "other", "R5.1"])
        self.assertEqual(rc, 0)

    def test_section(self):
        rc, out, _ = cli(SG, ["--root", str(self.d), "import", "§9"])
        self.assertEqual(rc, 0)
        self.assertIn("How it is proven", out)
        self.assertIn("tests/test_it.py", out)
        self.assertNotIn("Functional requirements", out)

    def test_max_lines_caps(self):
        rc, out, _ = cli(SG, ["--root", str(self.d), "import", "§5", "--max-lines", "3"])
        self.assertIn("more line(s)", out)

    def test_shipped_specs_are_found(self):
        rc, out, _ = cli(SG, ["--root", str(self.d), "DOCSPEC", "R2.5"])
        self.assertEqual(rc, 0)
        self.assertIn("generated files are", out)

    def test_delivery_table_row(self):
        defs = RQ.definitions("## Rules\n\n| DL-12 | The agent test rule. |\n| DL-13 | Next. |\n")
        self.assertEqual([x["id"] for x in defs], ["DL-12", "DL-13"])
        self.assertEqual(defs[0]["text"], "| DL-12 | The agent test rule. |")


class Q1Tests(unittest.TestCase):
    def q1(self, d):
        return sorted(x["message"].split()[0] for x in C.check_requirement_tests(d) if x["code"] == "Q1")

    def test_unnamed_requirements_warn(self):
        d = proj()
        # R5.1 row, R5.2 and R5.10 named in the test file, R5.5 retired. R5.3 and R5.4 are unnamed.
        self.assertEqual(self.q1(d), ["R5.3", "R5.4"])
        res = C.run_checks(d, "main", reference=False)
        q = [x for x in res if x["code"] == "Q1"]
        self.assertTrue(q and all(x["severity"] == "warning" for x in q))
        self.assertEqual(C.main(["--root", str(d), "--base", "main", "--no-reference"]), 0)

    def test_row_with_a_missing_test_path_does_not_count(self):
        d = proj(REQS.replace("| R5.1 | `tests/test_it.py` |", "| R5.1 | `tests/test_it.py` |\n| R5.4 | `tests/missing.py` |"))
        self.assertIn("R5.4", self.q1(d))

    def test_range_in_a_proof_row(self):
        d = proj(REQS.replace("| R5.1 | `tests/test_it.py` |", "| R5.1 to R5.4 | `tests/test_it.py` |"))
        self.assertEqual(self.q1(d), [])

    def test_test_under_code_glob_counts(self):
        d = proj(files={"src/tests/test_x.py": "# R5.3 and R5.4\n"})
        self.assertEqual(self.q1(d), [])

    def test_prefix_id_is_not_a_match(self):
        d = proj(files={"src/tests/test_x.py": "# R5.30 R5.4.1\n"})
        self.assertEqual(self.q1(d), ["R5.3", "R5.4"])

    def test_ids_in(self):
        self.assertEqual(RQ.ids_in("R5.1 R5.10, (R5.2) R5.3.1 xR5.4 DL-12."), {"R5.1", "R5.10", "R5.2", "DL-12"})


class BudgetTests(unittest.TestCase):
    def codes(self, d, cfg=None):
        return sorted(x[1] for x in BG.check_context(d, {**D.load_config(d), **(cfg or {})}, lambda *a: a))

    def test_clean_project(self):
        self.assertEqual(self.codes(project({})), [])

    def test_agent_file_lines(self):
        d = project({"CLAUDE.md": "x\n" * 30})
        self.assertEqual(self.codes(d, {"context_budget": {"agent_file_lines": 20}}), ["B1"])
        self.assertEqual(self.codes(d), [])

    def test_skill_lines_and_descriptions(self):
        sk = "---\nname: a\ndescription: >\n  one two\n  three\n---\n" + "line\n" * 40
        d = project({"skills/a/SKILL.md": sk, "skills/b/SKILL.md": "---\nname: b\ndescription: " + "y" * 50 + "\n---\n"})
        cfg = {"context_budget": {"skill_lines": 30, "skill_description_chars": 40}}
        self.assertEqual(self.codes(d, cfg), ["B2", "B3"])
        self.assertEqual(BG.skill_description(sk), "one two three")

    def test_injected_text_follows_imports(self):
        d = project({"CLAUDE.md": "See @AGENTS.md and @docs/extra.md\n", "AGENTS.md": "a" * 100, "docs/extra.md": "b" * 100})
        self.assertEqual(BG.injected_files(d), ["CLAUDE.md", "AGENTS.md", "docs/extra.md"])
        self.assertEqual(self.codes(d, {"context_budget": {"injected_chars": 150}}), ["B4"])

    def test_breach_is_a_warning_in_docs_check(self):
        d = proj(files={"CLAUDE.md": "x\n" * 30})
        w(d, "docs/docs.json", r(d, "docs/docs.json").replace("{", '{"context_budget": {"agent_file_lines": 5},', 1))
        res = C.run_checks(d, "main", reference=False)
        self.assertEqual([x["severity"] for x in res if x["code"] == "B1"], ["warning"])


class ApprovalTests(unittest.TestCase):
    NOTE = "---\nspec: docs/features/import/spec.md\nchange: major\n{extra}---\nA breaking change.\n"

    def a1(self, d):
        return [x for x in C.run_checks(d, "main", reference=False) if x["code"] == "A1"]

    def test_major_without_approval_warns(self):
        d = proj(files={"docs/features/import/changes/T1.md": self.NOTE.format(extra="")})
        res = self.a1(d)
        self.assertEqual([x["severity"] for x in res], ["warning"])
        self.assertIn("approved_by", res[0]["message"])
        self.assertEqual(C.main(["--root", str(d), "--base", "main", "--no-reference"]), 0)

    def test_approved_major_is_clean(self):
        extra = "approved_by: owner\napproved_on: 2026-10-30\nevidence: chat, 30 Oct\n"
        d = proj(files={"docs/features/import/changes/T1.md": self.NOTE.format(extra=extra)})
        self.assertEqual(self.a1(d), [])

    def test_bad_date_warns(self):
        extra = "approved_by: owner\napproved_on: yesterday\nevidence: chat\n"
        d = proj(files={"docs/features/import/changes/T1.md": self.NOTE.format(extra=extra)})
        self.assertEqual(len(self.a1(d)), 1)

    def test_minor_needs_no_approval(self):
        d = proj(files={"docs/architecture/changes/T2.md": self.NOTE.format(extra="").replace("major", "minor")})
        self.assertEqual(self.a1(d), [])

    def test_error_mode(self):
        d = proj(files={"docs/features/import/changes/T1.md": self.NOTE.format(extra="")})
        w(d, "docs/docs.json", r(d, "docs/docs.json").replace("{", '{"owner_approval": "error",', 1))
        self.assertEqual([x["severity"] for x in self.a1(d)], ["error"])
        self.assertEqual(C.main(["--root", str(d), "--base", "main", "--no-reference"]), 1)


if __name__ == "__main__":
    unittest.main()
