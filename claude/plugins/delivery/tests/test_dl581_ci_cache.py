"""DL581: the hosted-only composite cache action and its wiring in the rust and ts templates."""
import re
import unittest
from pathlib import Path

import yaml

PLUGIN = Path(__file__).resolve().parent.parent
GH = PLUGIN / "adapters" / "github-actions"
ACTION = GH / "shared" / "actions" / "ci-cache" / "action.yml"


def steps(track, name="ci.yml"):
    doc = yaml.safe_load((GH / track / "workflows" / name).read_text(encoding="utf-8"))
    for job_id, job in doc["jobs"].items():
        for st in job.get("steps", []):
            yield job_id, st


class Action(unittest.TestCase):
    def setUp(self):
        self.doc = yaml.safe_load(ACTION.read_text(encoding="utf-8"))
        self.text = ACTION.read_text(encoding="utf-8")

    def test_every_step_is_hosted_only(self):
        for st in self.doc["runs"]["steps"]:
            self.assertIn("runner.environment == 'github-hosted'", st["if"], st.get("name"))

    def test_cache_paths_have_no_dotdot_or_runner_name(self):
        for st in self.doc["runs"]["steps"]:
            self.assertNotIn("..", str(st.get("with", {}).get("path", "")))
            self.assertNotIn("runner.name", str(st.get("with", {})))
        self.assertIn("runner.workspace", self.text)

    def test_rust_key_has_lockfile_manifest_toolchain(self):
        self.assertRegex(self.text, r"hashFiles\('\*\*/Cargo\.lock', '\*\*/Cargo\.toml', 'rust-toolchain\.toml'\)")

    def test_restore_by_prefix(self):
        self.assertEqual(self.text.count("restore-keys:"), 2)


class Wiring(unittest.TestCase):
    def uses(self, track, name="ci.yml"):
        return [(j, s) for j, s in steps(track, name) if str(s.get("uses", "")).endswith("actions/ci-cache")]

    def test_rust_jobs_use_it_on_hosted_only(self):
        found = self.uses("rust")
        self.assertEqual({j for j, _ in found}, {"verify", "integration"})
        for _, s in found:
            self.assertIn("runner.environment == 'github-hosted'", s["if"])
            self.assertEqual(s["with"]["kind"], "rust")

    def test_rust_package_uses_it(self):
        self.assertEqual(len(self.uses("rust", "package.yml")), 1)

    def test_ts_jobs_use_it_on_hosted_only(self):
        found = self.uses("ts")
        self.assertEqual({j for j, _ in found}, {"verify", "integration"})
        for _, s in found:
            self.assertIn("runner.environment == 'github-hosted'", s["if"])
            self.assertEqual(s["with"]["kind"], "node")

    def test_timeouts_default_to_the_old_values(self):
        for track in ("rust", "ts"):
            text = (GH / track / "workflows" / "ci.yml").read_text(encoding="utf-8")
            self.assertIn("vars.CI_TIMEOUT_MIN_VERIFY || '15'", text)
            self.assertIn("vars.CI_TIMEOUT_MIN_INTEGRATION || '30'", text)

    def test_no_third_party_rust_cache_left(self):
        for name in ("ci.yml", "package.yml"):
            self.assertNotIn("Swatinem", (GH / "rust" / "workflows" / name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
