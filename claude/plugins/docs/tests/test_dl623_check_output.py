"""DL623: docs_check groups and caps its output; the home page is in the stale check; generated files use LF."""
import contextlib
import io
import json
import unittest
from _helpers import *  # noqa
import docs_check as C
import docs_index as I

GOOD = spec(body="# T\n\n```mermaid\nflowchart LR\n a-->b\n```\n")


def proj(extra=None):
    d = project({"docs/features/import/spec.md": GOOD, **(extra or {})})
    I.build(d)
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "base")
    return d


def run_main(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        rc = C.main(argv)
    return rc, out.getvalue()


class CheckOutputTests(unittest.TestCase):
    def broken(self, n):
        return proj({"docs/architecture/many.md": "# Many\n\n" + "".join(f"[x{i}](gone{i}.md)\n\n" for i in range(n))})

    def test_groups_are_capped_with_a_count_and_a_file(self):
        d = self.broken(12)
        rc, out = run_main(["--root", str(d), "--base", "main", "--no-reference"])
        self.assertEqual(rc, 1)
        self.assertEqual(out.count("K1 docs/architecture/many.md"), 5)
        self.assertIn("... 7 more error(s) K1", out)
        self.assertIn("docs/_site/check-report.txt", out)
        report = (d / "docs/_site/check-report.txt").read_bytes().decode()
        self.assertEqual(report.count("K1 docs/architecture/many.md"), 12)
        self.assertNotIn("\r", report)
        self.assertIn("12 error(s)", out)

    def test_full_prints_everything(self):
        d = self.broken(12)
        rc, out = run_main(["--root", str(d), "--base", "main", "--no-reference", "--full"])
        self.assertEqual(out.count("K1 docs/architecture/many.md"), 12)
        self.assertNotIn("more error(s)", out)
        self.assertFalse((d / "docs/_site/check-report.txt").exists())

    def test_json_is_complete(self):
        d = self.broken(12)
        rc, out = run_main(["--root", str(d), "--base", "main", "--no-reference", "--json"])
        self.assertEqual(len([x for x in json.loads(out) if x["code"] == "K1"]), 12)

    def test_small_output_has_no_cap_line(self):
        d = self.broken(3)
        rc, out = run_main(["--root", str(d), "--base", "main", "--no-reference"])
        self.assertNotIn("capped", out)
        self.assertFalse((d / "docs/_site/check-report.txt").exists())

    def test_render_text_orders_errors_first(self):
        res = [C.f(C.WARN, "D1", "a", "w"), C.f(C.ERR, "K1", "b", "e")]
        shown, full, capped = C.render_text(res)
        self.assertTrue(shown[0].startswith("ERROR"))
        self.assertFalse(capped)


class HomePageTests(unittest.TestCase):
    def test_fresh_build_is_not_stale(self):
        d = proj()
        self.assertEqual(I.stale_generated(d), [])

    def test_edited_home_page_is_stale(self):
        d = proj()
        home = d / "docs/index.html"
        home.write_bytes(home.read_bytes().replace(b"<h1>Documentation</h1>", b"<h1>Docs</h1>"))
        self.assertEqual(I.stale_generated(d), ["docs/index.html"])
        res = C.check_generated(d, C.D.load_config(d), False)
        self.assertIn(("G1", "docs/index.html"), [(x["code"], x["path"]) for x in res])

    def test_missing_home_page_is_stale(self):
        d = proj()
        (d / "docs/index.html").unlink()
        self.assertEqual(I.stale_generated(d), ["docs/index.html"])

    def test_stale_mark_alone_does_not_fail(self):
        d = proj()
        home = d / "docs/index.html"
        text = home.read_text(encoding="utf-8")
        self.assertIn("</td></tr>", text)
        home.write_text(text.replace("</td></tr>", ' <span class="stale">stale</span></td></tr>', 1), encoding="utf-8", newline="\n")
        self.assertEqual(I.stale_generated(d), [])

    def test_crlf_does_not_fail_the_check(self):
        d = proj()
        for rel in ("docs/index.html", "docs/llms.txt"):
            p = d / rel
            p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(I.stale_generated(d), [])

    def test_generated_files_are_written_with_lf(self):
        d = proj()
        for rel in ("docs/index.html", "docs/llms.txt", "docs/features/index.md", "docs/architecture/decisions.md",
                    "docs/docs-map.json", "docs/_site/search-index.js"):
            self.assertNotIn(b"\r", (d / rel).read_bytes(), rel)

    def test_write_lf_strips_cr(self):
        d = project({})
        I.write_lf(d / "x.txt", "a\r\nb\n")
        self.assertEqual((d / "x.txt").read_bytes(), b"a\nb\n")


if __name__ == "__main__":
    unittest.main()
