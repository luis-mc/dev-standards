"""DL524: the other-service branch points to a generic ci-checks.md."""
import os
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "claude-setup")


def read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


class CiChecks(unittest.TestCase):
    def test_steps_are_tool_free(self):
        text = read("references/ci-checks.md")
        for word in ("docs_check.py --strict", "spec_check.py", "required for merges"):
            self.assertIn(word, text)
        self.assertNotIn("github", text.lower())

    def test_offers_and_skill_point_to_it(self):
        self.assertIn("references/ci-checks.md", read("references/offers.md"))
        self.assertIn("--service other", read("references/offers.md"))
        self.assertIn("references/ci-checks.md", read("SKILL.md"))


if __name__ == "__main__":
    unittest.main()
