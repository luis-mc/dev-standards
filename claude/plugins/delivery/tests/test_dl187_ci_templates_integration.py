"""DL187: the rust and ts ci.yml integration jobs migrate and run their test targets."""
import re
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "templates"
RUST = (BASE.parent / "adapters" / "github-actions" / "rust" / "workflows" / "ci.yml").read_text(encoding="utf-8")
TS = (BASE.parent / "adapters" / "github-actions" / "ts" / "workflows" / "ci.yml").read_text(encoding="utf-8")


def integration(text, key="integration"):
    start = text.index("\n  %s:\n" % key)
    m = re.search(r"\n  [a-z][\w-]*:\n", text[start + 5:])
    return text[start:start + 5 + m.start()] if m else text[start:]


class RustSteps(unittest.TestCase):
    def test_migrations_only_where_they_exist(self):
        job = integration(RUST)
        self.assertIn("apps/*/migrations", job)
        self.assertIn("nothing to migrate", job)
        self.assertIn('sqlx migrate run --source "$d"', job)
        self.assertNotIn("\n          sqlx migrate run\n", job)

    def test_test_targets_conditional(self):
        job = integration(RUST)
        self.assertIn("cargo metadata", job)
        for name in ("integration", "route_coverage"):
            # DS287 (R5.92): the narrow-rerun step may add clauses after the targets test
            self.assertRegex(job, r"if: \$\{\{ steps\.targets\.outputs\.%s == 'true'(?: && [^}]+)? \}\}" % name)
            self.assertIn("cargo test --locked --test %s" % name, job)

    def test_ts_unchanged_steps(self):
        job = integration(TS)
        self.assertIn("pnpm turbo migrate", job)
        self.assertIn("pnpm vitest run --project integration", job)


if __name__ == "__main__":
    unittest.main()
