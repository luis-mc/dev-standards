"""DL540: every file the delivery plugin ships passes the pre-commit secret pattern scan.

A project runs the pattern layer of its pre-commit hook over what the installer writes,
with no allowlist, no bypass and no `secret-scan:ignore` marker. So this scans every
shipped file (templates/ and adapters/, `.github/` actions included) with:

- the shipped hook's own pattern (read from the hook, so the two cannot drift), and
- the same pattern matched case-insensitively (`grep -Ein`), the older hook shape a
  project may still run: it reads `name_pass: f"..."` as a password assignment.

Only the line shapes the hook itself skips are skipped: comment lines, a
`${{ secrets.NAME }}` / `${{ github.token }}` value and the throwaway CI DSN.
Markdown is skipped too, as the hook does.
"""
import functools
import re
import unittest

import _helpers  # noqa: F401
from test_dl204_install_secret_scan import hook_patterns, PLUGIN

SHIPPED = [PLUGIN / "templates", PLUGIN / "adapters"]
COMMENT = re.compile(r"\s*(//|#|\*)")


@functools.lru_cache(maxsize=None)
def patterns():
    pat, doc, ci = hook_patterns()
    return [("hook", pat), ("hook -i", re.compile(pat.pattern, re.I))], doc, ci


def scan_line(line):
    """The names of the patterns that flag `line` (empty when it is clean)."""
    pats, doc, ci = patterns()
    if COMMENT.match(line) or doc.search(line) or ci.search(line):
        return []
    return [name for name, rx in pats if rx.search(line)]


def shipped_offenders():
    bad = []
    for root in SHIPPED:
        for p in sorted(root.rglob("*")):
            if not p.is_file() or "__pycache__" in p.parts or p.suffix == ".md":
                continue
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for n, line in enumerate(text.splitlines(), 1):
                hit = scan_line(line)
                if hit:
                    bad.append("%s:%d [%s]: %s" % (p.relative_to(PLUGIN).as_posix(), n, ",".join(hit), line.strip()))
    return bad


class ShippedScanTests(unittest.TestCase):
    def test_every_shipped_file_is_clean(self):
        self.assertEqual(shipped_offenders(), [])

    def test_scan_covers_github_actions_and_scripts(self):
        files = {p.relative_to(PLUGIN).as_posix() for r in SHIPPED for p in r.rglob("*") if p.is_file()}
        self.assertIn("adapters/github-actions/shared/actions/rerun-narrow/action.yml", files)
        self.assertIn("templates/shared/scripts/delivery/same_tree_pass.py", files)

    def test_no_file_uses_the_ignore_marker(self):
        for root in SHIPPED:
            for p in root.rglob("*"):
                if p.is_file() and p.suffix != ".md" and "__pycache__" not in p.parts:
                    try:
                        text = p.read_text(encoding="utf-8")
                    except (UnicodeDecodeError, OSError):
                        continue
                    self.assertNotIn("secret-scan:" + "ignore", text, p)


class PatternTests(unittest.TestCase):
    def test_the_two_defect_shapes_are_caught(self):
        self.assertEqual(scan_line("        GH_" + "TOKEN: ${{ inputs.github-token }}"), ["hook", "hook -i"])
        self.assertEqual(scan_line('    print(f"same_tree_' + 'pass: could not write {t}")'), ["hook -i"])

    def test_the_new_shapes_are_clean(self):
        for line in [
            "        RERUN_GH_AUTH: ${{ inputs.github-token }}  # rerun_step.py hands it to gh (DL540)",
            '    print(f"same-tree check: could not write {t}")',
            '        os.environ["GH_' + 'TOKEN"] = auth',
            "        GH_" + "TOKEN: ${{ github.token }}",
        ]:
            with self.subTest(line=line):
                self.assertEqual(scan_line(line), [])


if __name__ == "__main__":
    unittest.main()
