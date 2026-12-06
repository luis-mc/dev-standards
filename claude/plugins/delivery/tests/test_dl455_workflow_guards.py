"""DL455 (D409): the doctor check `workflow-guards` and the ci.same_tree_allow / ci.draft_guard_allow config keys."""
import glob
import os
import tempfile
import unittest

from _helpers import make_root  # noqa: F401 - puts the plugin scripts on sys.path
import delivery_config as C
import delivery_doctor as D

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PR_GUARDED = """name: CI
on:
  pull_request:
    types: [opened, synchronize, reopened, ready_for_review]
jobs:
  test:
    if: ${{ !github.event.pull_request.draft }}
    runs-on: ubuntu-latest
    steps:
      - run: make test
"""

PR_GATE_JOB = """name: CI
on: [pull_request]
jobs:
  gate:
    if: github.event.pull_request.draft == false
    runs-on: ubuntu-latest
    steps:
      - run: true
  test:
    needs: gate
    runs-on: ubuntu-latest
    steps:
      - run: make test
"""

PR_UNGUARDED = """name: CI
on:
  pull_request:
jobs:
  gate:
    if: github.event.pull_request.draft == false
    runs-on: ubuntu-latest
    steps:
      - run: true
  lint:
    runs-on: ubuntu-latest
    steps:
      - run: make lint
  report:
    needs: gate
    if: ${{ always() }}
    runs-on: ubuntu-latest
    steps:
      - run: echo done
"""

PUSH_GATED = """name: CI
on:
  push:
    branches: [main]
jobs:
  decide:
    runs-on: ubuntu-latest
    steps:
      - run: python3 scripts/delivery/same_tree_pass.py
  test:
    needs: decide
    runs-on: ubuntu-latest
    steps:
      - run: make test
"""

PUSH_UNGATED = """name: Build
on:
  push:
    branches:
      - main
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      # same_tree_pass.py in a comment is not a gate
      - run: make build
"""

PUSH_OTHER = """name: Tags
on:
  push:
    tags: ['v*']
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - run: make build
"""


def root_with(files):
    root = tempfile.mkdtemp(prefix="dl455-")
    os.makedirs(os.path.join(root, ".github", "workflows"))
    for name, text in files.items():
        with open(os.path.join(root, ".github", "workflows", name), "w", encoding="utf-8") as f:
            f.write(text)
    return root


class WorkflowGuards(unittest.TestCase):
    def run_check(self, files, cfg=None):
        return D.check_workflow_guards(root_with(files), cfg or {})

    def test_guarded_pull_request_passes(self):
        ok, detail, _ = self.run_check({"ci.yml": PR_GUARDED, "gate.yml": PR_GATE_JOB})
        self.assertTrue(ok, detail)

    def test_unguarded_pull_request_fails(self):
        ok, detail, items = self.run_check({"ci.yml": PR_UNGUARDED})
        self.assertFalse(ok)
        self.assertIn("ci.yml: pull_request trigger runs on drafts", detail)
        self.assertIn("lint, report", detail)
        self.assertNotIn("gate,", detail)
        self.assertIn("Fix:", detail)
        self.assertEqual(items[0]["status"], "fail")

    def test_draft_guard_allow(self):
        ok, detail, _ = self.run_check({"ci.yml": PR_UNGUARDED}, {"ci": {"draft_guard_allow": ["ci.yml"]}})
        self.assertTrue(ok, detail)

    def test_closed_only_pull_request_is_exempt(self):
        text = PR_UNGUARDED.replace("  pull_request:\n", "  pull_request:\n    types: [closed]\n")
        ok, detail, _ = self.run_check({"cleanup.yml": text})
        self.assertTrue(ok, detail)

    def test_push_to_main_with_gate_passes(self):
        ok, detail, _ = self.run_check({"ci.yml": PUSH_GATED, "tags.yml": PUSH_OTHER})
        self.assertTrue(ok, detail)

    def test_push_to_main_without_gate_fails(self):
        ok, detail, _ = self.run_check({"build.yml": PUSH_UNGATED})
        self.assertFalse(ok)
        self.assertIn("build.yml: push to main runs without the same-tree gate", detail)
        self.assertIn("ci.same_tree_allow", detail)

    def test_push_without_branch_filter_counts(self):
        ok, _, _ = self.run_check({"build.yml": "on: push\njobs:\n  b:\n    runs-on: x\n    steps:\n      - run: make\n"})
        self.assertFalse(ok)

    def test_allowlisted_file_passes(self):
        ok, detail, _ = self.run_check({"build.yml": PUSH_UNGATED}, {"ci": {"same_tree_allow": ["build.yml"]}})
        self.assertTrue(ok, detail)

    def test_default_allowlist_has_publish_workflows(self):
        self.assertEqual(C.same_tree_allow({}), ["package.yml", "release.yml"])
        ok, detail, _ = self.run_check({"release.yml": PUSH_UNGATED})
        self.assertTrue(ok, detail)

    def test_two_problems_give_two_lines(self):
        _, _, items = self.run_check({"a.yml": PR_UNGUARDED, "b.yml": PUSH_UNGATED})
        self.assertEqual(len(items), 2)

    def test_no_workflows_dir_skips_with_reason(self):
        ok, detail, _ = D.check_workflow_guards(tempfile.mkdtemp(prefix="dl455-"), {})
        self.assertTrue(ok)
        self.assertIn("skipped: no .github/workflows", detail)

    def test_check_is_registered(self):
        self.assertIn("workflow-guards", dict(D.CHECKS))

    def test_templates_pass(self):
        files = sorted(glob.glob(os.path.join(PLUGIN, "adapters", "github-actions", "*", "workflows", "*.y*ml")))
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path):
                with open(path, encoding="utf-8") as f:
                    self.assertEqual(D.workflow_guard_findings(f.read(), os.path.basename(path), {}), [])


class Config(unittest.TestCase):
    def test_bad_value_is_a_clear_error(self):
        for key in ("same_tree_allow", "draft_guard_allow"):
            errors, _ = C.validate_config({"ci": {key: "release.yml"}})
            self.assertTrue(any(("ci.%s: expected a list of workflow file names" % key) in e for e in errors), errors)

    def test_good_value_is_valid_and_read(self):
        cfg = {"ci": {"same_tree_allow": ["release.yml"], "draft_guard_allow": ["x.yml"]}}
        errors, warnings = C.validate_config(cfg)
        self.assertEqual(errors, [])
        self.assertFalse([w for w in warnings if "allow" in w])
        self.assertEqual(C.same_tree_allow(cfg), ["release.yml"])
        self.assertEqual(C.draft_guard_allow(cfg), ["x.yml"])
        self.assertEqual(C.draft_guard_allow({}), [])


if __name__ == "__main__":
    unittest.main()
