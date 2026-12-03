"""DL442: the brief template carries a mandatory step zero and the registry-ID rule (D399, D402)."""
import re
import unittest
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "references" / "agent-brief-template.md"


class StepZeroTests(unittest.TestCase):
    def setUp(self):
        self.text = TEMPLATE.read_text(encoding="utf-8")
        self.prompt = re.search(r"````\n(.*?)````", self.text, re.S).group(1)

    def test_step_zero_is_inside_the_prompt_before_the_work(self):
        self.assertIn("STEP ZERO", self.prompt)
        self.assertLess(self.prompt.index("STEP ZERO"),
                        self.prompt.index("<What to build"))

    def test_step_zero_pins_its_key_phrases(self):
        for phrase in ("scripts/delivery/agent_setup.sh", "push it", "draft PR",
                       "Push after every step", "After 2 failed pushes",
                       "exact error text", "sandbox tools (not the code)",
                       "instead of retrying"):
            self.assertIn(phrase, self.prompt)

    def test_registry_id_rule(self):
        for phrase in ("docs/project/registry.json", "task-add",
                       "Never invent them or count them by hand"):
            self.assertIn(phrase, self.text)


if __name__ == "__main__":
    unittest.main()
