"""DL618: tokens and list-price estimate from session logs, the test tamper check (warn only), merge mode by risk."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from _helpers import make_root, SCRIPTS  # noqa: F401  (puts scripts/ on sys.path)
import delivery_config as C
import delivery_cost as K
import delivery_ledger as L
import delivery_tamper as TP
import delivery_watch as W

PRICES = {"cache_write_5m_x": 1.25, "cache_write_1h_x": 2.0, "cache_read_x": 0.1, "default": "sonnet",
          "families": {"opus": {"input": 10.0, "output": 50.0}, "sonnet": {"input": 2.0, "output": 10.0}}}


def line(mid, session, branch, model="claude-sonnet-5-5", inp=1000, out=500, w5=0, w1=0, rd=0):
    cc = {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}
    return json.dumps({"type": "assistant", "sessionId": session, "gitBranch": branch,
                       "message": {"id": mid, "model": model, "usage": {
                           "input_tokens": inp, "output_tokens": out, "cache_creation_input_tokens": w5 + w1,
                           "cache_read_input_tokens": rd, "cache_creation": cc}}})


class CostTests(unittest.TestCase):
    def setUp(self):
        self.root = make_root()
        self.logs = Path(tempfile.mkdtemp(prefix="dl618-logs-"))
        self.addCleanup(shutil.rmtree, self.logs, True)
        self.addCleanup(shutil.rmtree, str(self.root), True)

    def write(self, name, *lines):
        (self.logs / name).write_text("\n".join(lines) + "\n", encoding="utf-8")

    def test_a_message_repeated_per_content_block_counts_once(self):
        self.write("s1.jsonl", line("m1", "s1", "DL1-x"), line("m1", "s1", "DL1-x"), "not json", '{"type":"user"}')
        res = K.collect(self.root, [self.logs], PRICES)
        self.assertEqual(res["tasks"]["DL1"]["messages"], 1)
        self.assertEqual((res["tasks"]["DL1"]["input"], res["tasks"]["DL1"]["output"]), (1000, 500))

    def test_price_uses_cache_multipliers_per_family(self):
        self.write("s1.jsonl", line("m1", "s1", "DL1-x", inp=1_000_000, out=1_000_000, w5=1_000_000, w1=1_000_000, rd=1_000_000),
                   line("m2", "s1", "DL1-x", model="claude-opus-5-6", inp=1_000_000, out=0))
        res = K.collect(self.root, [self.logs], PRICES)
        # sonnet: 2 + 10 + 2*1.25 + 2*2 + 2*0.1 = 18.7 ; opus input only: 10
        self.assertAlmostEqual(res["tasks"]["DL1"]["usd"], 28.7, places=4)

    def test_attribution_by_ledger_session_then_branch_then_unattributed(self):
        led = L.empty_ledger()
        led["agents"] = [{"id": "a1", "task": "DL7", "session": "sess-agent", "state": "done"}]
        self.write("a.jsonl", line("m1", "sess-agent", "main"), line("m2", "sess-orch", "DL9-slug"), line("m3", "sess-orch", "main"))
        res = K.collect(self.root, [self.logs], PRICES, led)
        self.assertEqual(sorted(res["tasks"]), ["DL7", "DL9", "unattributed"])

    def test_release_adds_its_cargo(self):
        led = L.empty_ledger()
        led["trains"] = [{"id": "t1", "release_no": 5, "cargo": [{"task": "DL1"}, {"task": "DL2"}, {"task": "DL3"}]}]
        self.write("a.jsonl", line("m1", "s", "DL1-a"), line("m2", "s", "DL2-b"))
        res = K.collect(self.root, [self.logs], PRICES, led)
        rel = res["releases"]["RELEASE-5"]
        self.assertEqual((rel["input"], rel["tasks"]), (2000, ["DL1", "DL2"]))
        self.assertAlmostEqual(rel["usd"], res["tasks"]["DL1"]["usd"] * 2, places=4)

    def test_write_stores_costs_in_the_ledger_and_default_writes_nothing(self):
        self.write("a.jsonl", line("m1", "s", "DL1-a"))
        self.assertEqual(K.main(["--root", str(self.root), "--logs", str(self.logs)]), 0)
        self.assertNotIn("costs", L.load(self.root))
        self.assertEqual(K.main(["--root", str(self.root), "--logs", str(self.logs), "--write"]), 0)
        costs = L.load(self.root)["costs"]
        self.assertEqual(costs["tasks"]["DL1"]["messages"], 1)
        self.assertEqual(costs["estimate"], "list price, not a bill")

    def test_shipped_price_table_reads(self):
        p = K.load_prices()
        self.assertIn("sonnet", p["families"])
        self.assertEqual(K.family_of("claude-haiku-5-5", p), p["families"]["haiku"])
        self.assertEqual(K.family_of("mystery", p), p["families"][p["default"]])

    def test_no_logs_is_not_an_error(self):
        self.assertIn("no session log", K.render(K.collect(self.root, [self.logs / "none"], PRICES)))


def git(cwd, *a):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    return subprocess.run(["git", "-c", "init.defaultBranch=main", *a], cwd=cwd, capture_output=True, text=True,
                          env=env, check=True).stdout


class TamperTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="dl618-git-"))
        self.addCleanup(shutil.rmtree, str(self.dir), True)
        git(self.dir, "init", "-q")
        for rel, text in {
            "tests/test_a.py": "def t():\n    assert 1\n    assert 2\n    assert 3\n",
            "tests/test_b.py": "def t():\n    assert 1\n",
            "src/app.py": "x = 1\n",
            ".delivery/config.json": "{}\n",
            ".github/workflows/ci.yml": "on: push\n",
        }.items():
            self.put(rel, text)
        git(self.dir, "add", "-A")
        git(self.dir, "commit", "-qm", "base")
        git(self.dir, "branch", "base")
        git(self.dir, "checkout", "-qb", "feature")

    def put(self, rel, text):
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def run_check(self):
        git(self.dir, "add", "-A")
        git(self.dir, "commit", "-qm", "change")
        return TP.check(self.dir, "base", "HEAD")

    def kinds(self, found):
        return sorted((f["kind"], f["path"]) for f in found)

    def test_clean_change_has_no_finding(self):
        self.put("src/app.py", "x = 2\n")
        self.put("tests/test_a.py", "def t():\n    assert 1\n    assert 2\n    assert 3\n    assert 4\n")
        self.assertEqual(self.run_check(), [])

    def test_deleted_test_new_skip_fewer_assertions_and_gate_edits(self):
        os.remove(self.dir / "tests" / "test_b.py")
        self.put("tests/test_a.py", "import unittest\n@unittest.skip('later')\ndef t():\n    assert 1\n")
        self.put(".delivery/config.json", '{"enforcement": {"mode": "warn"}}\n')
        self.put(".github/workflows/ci.yml", "on: pull_request\n")
        self.assertEqual(self.kinds(self.run_check()), sorted([
            ("gate", ".delivery/config.json"), ("gate", ".github/workflows/ci.yml"),
            ("assertions", "tests/test_a.py"), ("deleted", "tests/test_b.py"), ("skip", "tests/test_a.py")]))

    def test_a_new_test_file_and_a_new_workflow_are_not_findings(self):
        self.put("tests/test_new.py", "def t():\n    assert 1\n")
        self.put(".github/workflows/extra.yml", "on: push\n")
        self.assertEqual(self.run_check(), [])

    def test_it_only_warns(self):
        os.remove(self.dir / "tests" / "test_b.py")
        git(self.dir, "add", "-A")
        git(self.dir, "commit", "-qm", "c")
        self.assertEqual(TP.main(["--root", str(self.dir), "--base", "base"]), 0)

    def test_bad_root_is_the_only_failure(self):
        self.assertEqual(TP.main(["--root", str(self.dir / "nope")]), 2)


class RiskTests(unittest.TestCase):
    RISK = {"enabled": True,
            "high": {"paths": ["claude/plugins/*/scripts/**", ".github/**"], "files_over": 20, "lines_over": 1000},
            "low": {"paths": ["docs/**", "**/*.md"]}}

    def test_off_by_default(self):
        root = make_root()
        self.addCleanup(shutil.rmtree, str(root), True)
        self.assertEqual(C.load_risk(root), {})
        (root / ".delivery" / "risk.json").write_text(json.dumps(dict(self.RISK, enabled=False)))
        self.assertEqual(C.load_risk(root), {})
        self.assertEqual(C.risk_merge_mode({}, {}, ["claude/plugins/x/scripts/a.py"], 5000), "auto")
        (root / ".delivery" / "risk.json").write_text(json.dumps(self.RISK))
        self.assertTrue(C.load_risk(root))

    def test_levels(self):
        r = self.RISK
        self.assertEqual(C.risk_level(r, ["claude/plugins/delivery/scripts/a.py"]), "high")
        self.assertEqual(C.risk_level(r, ["a/%d.txt" % i for i in range(21)]), "high")
        self.assertEqual(C.risk_level(r, ["a.txt"], 1001), "high")
        self.assertEqual(C.risk_level(r, ["docs/a/b.md", "README.md"]), "low")
        self.assertEqual(C.risk_level(r, ["docs/a.md", "src/x.py"]), "normal")
        self.assertEqual(C.risk_level(r, []), "normal")

    def test_mode_by_risk(self):
        r, auto, manual = self.RISK, {}, {"watcher": {"merge_mode": "manual"}}
        self.assertEqual(C.risk_merge_mode(auto, r, [".github/workflows/x.yml"]), "manual")
        self.assertEqual(C.risk_merge_mode(manual, r, ["docs/a.md"]), "auto")
        self.assertEqual(C.risk_merge_mode(manual, r, ["src/x.py"]), "manual")     # normal: the config decides
        self.assertEqual(C.risk_merge_mode(auto, r, ["src/x.py"]), "auto")
        r2 = dict(r, high={"paths": ["src/**"], "merge_mode": "auto"})
        self.assertEqual(C.risk_merge_mode(auto, r2, ["src/x.py"]), "auto")

    def watcher(self, root, cfg, files):
        w = W.Watcher.__new__(W.Watcher)
        w.root, w.cfg, w.flags = root, cfg, C.watcher_flags(cfg)
        w.out = lambda *_: None
        w.changed_size = lambda head: (files, 10)
        return w

    def test_watcher_follows_config_when_risk_is_off_and_risk_when_on(self):
        root = make_root()
        self.addCleanup(shutil.rmtree, str(root), True)
        w = self.watcher(root, {}, [".github/workflows/x.yml"])
        self.assertTrue(w.may_merge({"id": "t"}, "abc"))                 # no risk.json: unchanged
        (root / ".delivery" / "risk.json").write_text(json.dumps(self.RISK))
        self.assertFalse(w.may_merge({"id": "t"}, "abc"))                # high risk: the owner merges
        w = self.watcher(root, {"watcher": {"merge_mode": "manual"}}, ["docs/a.md"])
        self.assertTrue(w.may_merge({"id": "t"}, "abc"))                 # low risk in a manual project
        w = self.watcher(root, {"watcher": {"merge_on_green": False}}, ["docs/a.md"])
        self.assertFalse(w.may_merge({"id": "t"}, "abc"))                # an explicit off stays off


if __name__ == "__main__":
    unittest.main()
