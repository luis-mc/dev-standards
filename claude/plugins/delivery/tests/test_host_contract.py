"""DL490: the host contract. The GitHub adapter covers every operation, answers in neutral
names, the three copies of forge.py are equal, and the adapter descriptor and ci.service key exist."""
import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import _helpers  # noqa: F401
import forge
import forge_contract

PLUGIN = Path(__file__).resolve().parents[1]
REPO = PLUGIN.parents[2]
COPIES = (PLUGIN / "scripts" / "forge.py",
          PLUGIN / "templates" / "shared" / "scripts" / "delivery" / "forge.py",
          REPO / "claude" / "plugins" / "docs" / "scripts" / "forge.py")


def done(out="", code=0, err=""):
    return subprocess.CompletedProcess([], code, out, err)


def fake(out):
    return mock.patch.object(forge, "run", return_value=done(json.dumps(out)))


class Coverage(unittest.TestCase):
    def test_github_adapter_covers_every_operation(self):
        self.assertEqual(forge_contract.missing(forge.GitHubForge()), [])
        self.assertEqual(forge_contract.missing(forge), [])

    def test_operations_match_the_contract(self):
        self.assertEqual(set(forge.OPERATIONS), set(forge_contract.CONTRACT))
        self.assertEqual(forge_contract.main(), 0)

    def test_an_adapter_missing_one_is_reported(self):
        class Partial:
            pass
        part = Partial()
        for op in forge.OPERATIONS:
            if op != "pr_merge":
                setattr(part, op, lambda *a, **k: None)
        self.assertEqual(forge_contract.missing(part), ["pr_merge"])

    def test_reference_lists_every_operation(self):
        text = (PLUGIN / "references" / "host-contract.md").read_text(encoding="utf-8")
        for op in forge.OPERATIONS:
            self.assertIn("`%s(" % op, text, op)


class Neutral(unittest.TestCase):
    def test_pr_get_uses_neutral_names(self):
        raw = {"number": 7, "state": "OPEN", "isDraft": True, "headRefName": "b", "headRefOid": "abc",
               "baseRefName": "main", "mergeStateStatus": "BEHIND", "url": "u"}
        with fake(raw) as run:
            pr = forge.pr_get(7)
        self.assertEqual(tuple(pr), forge_contract.PR_FIELDS)
        self.assertEqual((pr["state"], pr["draft"], pr["head_sha"], pr["merge_state"], pr["ready_at"]),
                         ("open", True, "abc", "behind", None))
        self.assertEqual(run.call_args[0][0][:3], ["pr", "view", "7"])

    def test_checks_for_neutral_and_empty_conclusion_is_none(self):
        raw = [{"databaseId": 5, "displayTitle": "ci", "workflowName": "ci.yml", "event": "push",
                "status": "in_progress", "conclusion": "", "createdAt": "t", "headSha": "s"}]
        with fake(raw):
            out = forge.checks_for("s")
        self.assertEqual(tuple(out[0]), forge_contract.CHECK_FIELDS)
        self.assertIsNone(out[0]["conclusion"])
        self.assertEqual(out[0]["id"], 5)

    def test_pr_open_returns_number_and_url(self):
        with mock.patch.object(forge, "run", return_value=done("https://x/o/r/pull/42\n")) as run:
            self.assertEqual(forge.pr_open("b", "main", "t", "body", draft=True),
                             {"number": 42, "url": "https://x/o/r/pull/42"})
        self.assertIn("--draft", run.call_args[0][0])

    def test_merge_results(self):
        with mock.patch.object(forge, "run", return_value=done()):
            self.assertEqual(forge.pr_merge(1, "s"), "merged")
        with mock.patch.object(forge, "run", return_value=done("", 1, "Head branch was modified")):
            self.assertEqual(forge.pr_merge(1, "s"), "head_moved")
        with mock.patch.object(forge, "run", return_value=done("", 1, "boom")):
            with self.assertRaises(forge.ForgeError):
                forge.pr_merge(1, "s")

    def test_head_ref_quota_variables_and_rules(self):
        self.assertEqual(forge.pr_head_ref(9), "refs/pull/9/head")
        with fake({"resources": {"core": {"remaining": 4, "limit": 5, "reset": 6}}}):
            self.assertEqual(forge.quota(), {"remaining": 4, "limit": 5, "reset": 6})
        with mock.patch.object(forge, "run", return_value=done("", 1)):
            self.assertIsNone(forge.variables_get("X"))
            self.assertIsNone(forge.release_view("v1"))
        rules = [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "ci"}]}}]
        with fake(rules):
            self.assertEqual(forge.rules_get("main"), {"required_checks": ["ci"]})
        with fake([]):
            self.assertIsNone(forge.rules_get("main"))

    def test_pr_behind(self):
        pr = {"number": 1, "state": "OPEN", "baseRefName": "main", "headRefOid": "s"}
        with mock.patch.object(forge, "json", side_effect=[pr, {"behind_by": 3}]):
            self.assertEqual(forge.pr_behind(1), 3)

    def test_old_interface_is_unchanged(self):
        for name in ("run", "json", "command", "args_of", "api_get_args", "program", "which", "available"):
            self.assertTrue(callable(getattr(forge, name)))


class Copies(unittest.TestCase):
    def test_three_copies_are_equal(self):
        first = COPIES[0].read_bytes()
        for other in COPIES[1:]:
            self.assertTrue(other.exists(), other)
            self.assertEqual(first, other.read_bytes(), str(other))


class Descriptor(unittest.TestCase):
    def test_adapter_json_has_the_contract_keys(self):
        data = json.loads((PLUGIN / "adapters" / "github-actions" / "adapter.json").read_text(encoding="utf-8"))
        for key in ("workflow_dir", "ci_file", "output_env", "summary_env", "pr_ref", "merge_subject_re",
                    "required_check_source"):
            self.assertIn(key, data)
        self.assertEqual(data["service"], "github-actions")

    def test_ci_service_key_declares_its_default(self):
        schema = json.loads((PLUGIN / "references" / "config-schema.json").read_text(encoding="utf-8"))
        svc = schema["properties"]["ci"]["properties"]["service"]
        self.assertEqual(svc["default"], "github-actions")
        self.assertTrue((PLUGIN / "adapters" / svc["default"] / "adapter.json").exists())


if __name__ == "__main__":
    unittest.main()
