"""DL500: every key of .delivery/config.json declares its default in config-schema.json, and the
declared default equals the value the code uses."""
import json
import re
import sys
import unittest
from pathlib import Path

from _helpers import SCRIPTS  # noqa: F401  (puts scripts/ on sys.path)

import delivery_config as C
import delivery_wake as W
import delivery_watch as WATCH
import hook_post_tool as POST
import hooklib as H

PLUGIN = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((PLUGIN / "references" / "config-schema.json").read_text(encoding="utf-8"))
PROPS = SCHEMA["properties"]
DOCS_SCRIPTS = PLUGIN.parent / "docs" / "scripts"
SHARED = PLUGIN / "templates" / "shared" / "scripts" / "delivery"

# Keys with no sensible default: the schema marks them required where they appear.
NO_DEFAULT_OK = {"ci.cloud.repo", "install_state_files[].product", "install_state_files[].path", "runners[].name"}
# Reads of a `cfg` that is not .delivery/config.json (docs.json, the manifest, gate.json).
OTHER_FILES = {"record_dir", "enabled", "repos", "default_branch", "cleanup"}
# Keys that are objects holding named children, or free maps: they carry no default of their own.
CONTAINERS = {"ci.jobs", "ci.hosted.runner"}


def prop(path):
    node = {"properties": PROPS}
    for k in path.split("."):
        node = node["properties"][k]
    return node


def default(path):
    node = prop(path)
    assert "default" in node, "%s: no default in config-schema.json" % path
    return node["default"]


def leaves(node, path=""):
    """(path, schema) of every leaf key: no `properties` and no `additionalProperties` schema."""
    if "properties" in node:
        for k, v in node["properties"].items():
            yield from leaves(v, "%s.%s" % (path, k) if path else k)
    elif node.get("type") == "array" and isinstance(node.get("items"), dict) and "properties" in node["items"]:
        yield path, node
        yield from leaves(node["items"], path + "[]")
    elif "additionalProperties" in node and isinstance(node["additionalProperties"], dict) and node.get("type") == "object" \
            and path in CONTAINERS:
        return
    else:
        yield path, node


class SchemaDefaults(unittest.TestCase):
    def test_every_leaf_declares_a_default(self):
        missing = [p for p, n in leaves({"properties": PROPS})
                   if "default" not in n and p not in NO_DEFAULT_OK and not p.startswith("ci.jobs")]
        self.assertEqual([], missing, "keys with no `default` in config-schema.json")

    def test_dead_keys_are_gone(self):
        for k in ("eta_table", "outbound_deny", "registry_open"):
            self.assertNotIn(k, PROPS)

    def test_tz_is_lisbon_everywhere(self):
        self.assertEqual("Europe/Lisbon", default("tz"))
        self.assertEqual(default("tz"), H.DEFAULTS["tz"])

    def test_required_keys_are_marked(self):
        self.assertEqual(["repo"], prop("ci.cloud")["required"])
        self.assertEqual(["product", "path"], PROPS["install_state_files"]["items"]["required"])
        self.assertNotIn("default", prop("ci.cloud.repo"))

    def test_schema_defaults_match_code(self):
        d = H.DEFAULTS
        for k in ("work_root", "brief_markers", "min_question_chars", "question_window_min", "question_batch_sec",
                  "send_deny", "no_attribution", "train_label_re", "gate_markers", "md_allow", "join_push_min",
                  "check_min", "watcher_min", "install_stale_min", "pr_proven_jobs", "checks_off", "min_free_gb"):
            self.assertEqual(d[k] if d[k] is not None else "", default(k), k)
        for k in ("cloud", "local", "total"):
            self.assertEqual(d["caps"][k], default("caps." + k), k)
        for k, v in C.ENFORCEMENT_DEFAULTS.items():
            self.assertEqual(v, default("enforcement." + k), k)
        for k, v in C.WATCHER_DEFAULTS.items():
            self.assertEqual(v, default("watcher." + k), k)
        for k, v in C.RUNNER_PLAN_DEFAULTS.items():
            self.assertEqual(v, default("runner_plan." + k), k)
        for opt in C.CI_OPTIONS:
            for k, v in C.LIMIT_DEFAULTS.items():
                self.assertEqual(v, default("ci.limits.%s.%s" % (opt, k)), (opt, k))
            self.assertIsNone(default("ci.limits.%s.integration_workers" % opt))
        self.assertEqual(C.DEFAULT_SHARD_TABLE, default("ci.shard_table"))
        self.assertEqual(C.WORKFLOW_GUARD_DEFAULTS["same_tree_allow"], default("ci.same_tree_allow"))
        self.assertEqual(C.WORKFLOW_GUARD_DEFAULTS["draft_guard_allow"], default("ci.draft_guard_allow"))
        self.assertEqual(list(C.INFRA_RETRY_PATTERNS), default("watcher.infra_retry_patterns"))
        self.assertEqual(C.ci_workflows({}), default("watcher.ci_workflows"))
        self.assertEqual(C.merge_result({}), default("watcher.merge_result"))
        self.assertEqual(C.ci_cloud({})["results_prefix"], default("ci.cloud.results_prefix"))
        self.assertEqual(C.ci_cloud({})["shard_timeout_min"], default("ci.cloud.shard_timeout_min"))
        self.assertEqual(C.ci_cloud({})["branches"], default("ci.cloud.branches"))
        self.assertEqual(C.ci_cloud({})["status_token_env"], default("ci.cloud.status_token_env"))
        self.assertEqual(W.DEFAULT_EVERY_S, default("wake.every_s"))
        self.assertEqual(W.DEFAULT_QUIET_MIN, default("wake.quiet_min"))
        self.assertEqual(W.DEFAULT_CLOUD_CHECK_MIN, default("wake.cloud_check_min"))
        self.assertEqual(W.DEFAULT_BATCH_MIN, default("wake.batch_min"))   # DL617
        self.assertEqual(list(W.DEFAULT_KINDS), default("wake.kinds"))
        self.assertEqual(list(W.DEFAULT_IGNORE), default("wake.ignore_branches"))
        self.assertEqual(WATCH.DEFAULT_INTERVAL, default("watch_interval"))
        self.assertEqual(WATCH.DEFAULT_INTERVAL, default("watcher_interval_s"))
        self.assertEqual(WATCH.DEFAULT_CHECK_MIN, default("check_interval_min"))
        self.assertEqual(WATCH.DEFAULT_CHECK_MIN, default("watcher.check_interval_min"))
        self.assertEqual(WATCH.DEFAULT_LOST_AFTER_MIN, default("watcher.lost_after_min"))
        self.assertEqual(POST.DEFAULT_TRAIN_RE, default("join_branch_re"))
        self.assertEqual(POST.DEFAULT_TRAIN_RE, default("train_branch_re"))
        self.assertEqual(C.enforcement({})["block_ceiling"], default("stop_repeat_limit"))
        # constants that live in the shipped CI templates and the docs plugin
        sys.path.insert(0, str(SHARED))
        sys.path.insert(0, str(DOCS_SCRIPTS))
        import ci_fallback as FB
        import artifact_hourly as AH
        self.assertEqual(FB.DEFAULT_RECORDS_BRANCH, default("ci.fallback.records_branch"))
        self.assertEqual(AH.SETTLE_DEFAULT, default("full_progress.settle_sec"))

    def test_nullable_and_empty_defaults(self):
        for p in ("ci.fallback.after_min", "ci.fallback.after_min_if_offline", "ci.fallback.cloud_ci_sessions",
                  "ci.fallback.max_shards_per_day", "ci.fallback.max_minutes_per_month",
                  "ci.cloud.max_sessions_per_day", "ci.hosted.monthly_minutes_cap", "ci.options.linux"):
            self.assertIsNone(default(p), p)
        for p in ("cleanup_command", "smoke_command", "watcher.release_fold_config", "stack.package_manager"):
            self.assertEqual("", default(p), p)

    def test_config_keys_read_by_scripts_have_a_schema_entry(self):
        """Best effort: `cfg.get("key")` and `_section(cfg, "sec").get("key")` in the plugin scripts."""
        files = ["hooklib.py", "delivery_watch.py", "delivery_config.py", "delivery_wake.py", "delivery_doctor.py",
                 "delivery_ledger.py", "hook_pre_tool.py", "hook_post_tool.py", "hook_stop.py",
                 "hook_session_start.py", "hook_design_edit.py"]
        top = re.compile(r"\b(?:self\.)?cfg\.get\(\s*['\"]([a-z_]+)['\"]")
        sec = re.compile(r"_section\(\s*(?:self\.)?cfg,\s*['\"]([a-z_]+)['\"]\)\.get\(\s*['\"]([a-z_]+)['\"]")
        missing = []
        for name in files:
            text = (SCRIPTS / name).read_text(encoding="utf-8")
            for m in top.finditer(text):
                if m.group(1) not in PROPS and m.group(1) not in OTHER_FILES:
                    missing.append("%s: %s" % (name, m.group(1)))
            for m in sec.finditer(text):
                s, k = m.groups()
                if k not in PROPS.get(s, {}).get("properties", {}):
                    missing.append("%s: %s.%s" % (name, s, k))
        self.assertEqual([], sorted(set(missing)), "config keys read in code with no schema entry")


if __name__ == "__main__":
    unittest.main()
