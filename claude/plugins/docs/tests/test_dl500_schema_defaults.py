"""DL500: docs.json and the record manifest declare every key and its default in a schema file, and the
declared default equals the value the code uses."""
import json
import os
import re
import tempfile
import unittest
from pathlib import Path

from _helpers import SCRIPTS

import artifact_hourly as AH
import artifact_queue as AQ
import docs_fold as DF
import docs_lib as DL
import pr_links as PRL
import project_artifacts as PA

REF = SCRIPTS.parent / "references"
DOCS_CFG = json.loads((REF / "docs-config-schema.json").read_text(encoding="utf-8"))
MANIFEST = json.loads((REF / "manifest-schema.json").read_text(encoding="utf-8"))

# `m.get(...)` reads that are not the manifest (a task, an entry) are not scanned: only these receivers are.
MANIFEST_READS = re.compile(r"\b(?:rec\.manifest|manifest|self\.manifest)\.get\(\s*['\"]([a-z_]+)['\"]")
# Keys read from the manifest by helpers that take it as `m`.
M_READS = re.compile(r"\bm\.get\(\s*['\"]([a-z_]+)['\"]")


def mdef(key):
    node = MANIFEST["properties"]
    for part in key.split("."):
        node = node[part] if part in node else node["properties"][part]
    assert "default" in node, "%s: no default in manifest-schema.json" % key
    return node["default"]


class DocsSchemaDefaults(unittest.TestCase):
    def test_docs_json_defaults_match_code(self):
        props = DOCS_CFG["properties"]
        for k, v in DL.DEFAULTS.items():
            self.assertIn(k, props, k)
            if k == "docspec":
                self.assertIn("docspec.md", props[k]["x-default-from"])    # moves with each DOCSPEC release
                self.assertTrue(DL.shipped_docspec_version())
                continue
            self.assertEqual(v, props[k]["default"], k)
        self.assertEqual([], props["code_roots"]["default"])
        self.assertEqual([], props["generated_reference"]["default"])

    def test_docs_json_every_key_has_a_default(self):
        for k, v in DOCS_CFG["properties"].items():
            self.assertIn("default", v, k)
        for name, node in DOCS_CFG["$defs"].items():
            for k, v in node["properties"].items():
                self.assertIn("default", v, "%s.%s" % (name, k))

    def test_artifacts_json_and_change_notes_defaults_match_code(self):
        d = DOCS_CFG["$defs"]
        self.assertEqual(AQ.DEFAULT_RECORD_REL, d["artifacts_config"]["properties"]["record_dir"]["default"])
        root = Path(tempfile.mkdtemp(prefix="dl500-"))
        (root / "cfg.json").write_text("{}", encoding="utf-8")
        cfg = DF.notes_config(root, "cfg.json")
        for k, v in d["change_notes_config"]["properties"].items():
            if k in cfg:
                self.assertEqual(cfg[k], v["default"], k)
        self.assertFalse(cfg.get("plugin_notes_required", False))
        self.assertEqual([], cfg.get("plugin_note_exempt", []))

    def test_manifest_required_and_defaults(self):
        self.assertEqual(["spec", "project", "updated"], MANIFEST["required"])
        for k in ("spec", "project", "updated"):
            self.assertNotIn("default", MANIFEST["properties"][k])
        self.assertEqual("Europe/Lisbon", mdef("timezone"))
        self.assertEqual(PA.DEFAULT_TIMEZONE, mdef("timezone"))
        self.assertEqual(PA.WINDOWS_ZONES[mdef("timezone")], mdef("windows_timezone"))
        self.assertEqual(mdef("timezone").split("/")[-1].replace("_", " "), mdef("timezone_label"))
        self.assertEqual(["provider"], MANIFEST["properties"]["pr_links"]["required"])
        self.assertNotIn("default", MANIFEST["properties"]["pr_links"]["properties"]["provider"])
        self.assertEqual(["key", "title", "file", "prefix", "apps", "updated"],
                         MANIFEST["properties"]["feature_artifacts"]["items"]["required"])

    def test_manifest_defaults_match_code(self):
        self.assertEqual(PA.FP_NAME, mdef("full_progress_artifact.key"))
        self.assertEqual(PRL.DEFAULT_HOSTS["github"], mdef("pr_links.host"))
        self.assertEqual("main", mdef("default_branch"))
        self.assertEqual("Live", mdef("merged_status"))
        self.assertEqual("default", mdef("design"))
        s = PA.progress_settings({}, "/work/<repo>")
        self.assertIs(s["enabled"], mdef("progress_branch.enabled"))
        self.assertEqual(PA.PROGRESS_BRANCH, mdef("progress_branch.branch"))
        want = os.path.normpath(os.path.join("/work/<repo>", mdef("progress_branch.clone_dir")))
        self.assertEqual(want, s["clone_dir"])
        self.assertEqual([], PA.retired_features({}))
        self.assertEqual([], mdef("retired_features"))
        self.assertEqual(AH.SETTLE_DEFAULT, 60)

    def test_manifest_keys_read_by_scripts_have_a_schema_entry(self):
        """Best effort: `manifest.get("key")` in the plugin scripts."""
        props = MANIFEST["properties"]
        missing = []
        for name in ("project_artifacts.py", "hook_stop_artifacts.py", "artifact_hourly.py", "publish_hourly.py",
                     "artifact_queue.py", "artifact_promote.py", "artifact_retire.py", "ledger_links.py",
                     "progress_branch.py", "pr_links.py"):
            p = SCRIPTS / name
            if not p.exists():
                continue
            text = p.read_text(encoding="utf-8")
            for m in MANIFEST_READS.finditer(text):
                if m.group(1) not in props:
                    missing.append("%s: %s" % (name, m.group(1)))
        self.assertEqual([], sorted(set(missing)), "manifest keys read in code with no schema entry")

    def test_docs_json_keys_read_by_scripts_have_a_schema_entry(self):
        props = DOCS_CFG["properties"]
        missing = []
        for name in ("docs_check.py", "docs_lib.py", "docs_index.py", "docs_setup.py", "docs_work.py"):
            text = (SCRIPTS / name).read_text(encoding="utf-8")
            for m in re.finditer(r"\bcfg\.get\(\s*['\"]([a-z_]+)['\"]", text):
                if m.group(1) not in props:
                    missing.append("%s: %s" % (name, m.group(1)))
        self.assertEqual([], sorted(set(missing)), "docs.json keys read in code with no schema entry")


if __name__ == "__main__":
    unittest.main()
