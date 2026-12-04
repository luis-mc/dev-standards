"""DL450 (D405, D406): ledger rows of Live or Dropped tasks close; doctor check stale-prs-branches; SessionStart flag."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

from _helpers import make_root, L
import delivery_doctor as D
import hook_session_start as S

FAKE_GH = r'''
import json, os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_GH_LOG"], "a") as f:
    f.write(" ".join(args) + "\n")
data = json.load(open(os.environ["FAKE_GH_DATA"]))
path = args[1] if len(args) > 1 and args[0] == "api" else ""
if path == "repos/{owner}/{repo}":
    print(data.get("default", "main"))
elif path.startswith("repos/{owner}/{repo}/pulls"):
    print("\n".join(data.get("prs", []) if "page=1" in path else []))
elif path.startswith("repos/{owner}/{repo}/branches"):
    print("\n".join(data.get("branches", []) if "page=1" in path else []))
else:
    sys.exit(1)
'''


def registry(root, rows):
    d = Path(root) / "docs" / "project"
    d.mkdir(parents=True, exist_ok=True)
    (d / "registry.json").write_text(json.dumps({"tasks": rows}))


def run(root, *argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = L.main(["--root", str(root)] + list(argv))
    return rc, out.getvalue()


def ledger(root):
    return json.loads((Path(root) / ".delivery" / "ledger.json").read_text())


def add_agents(root, *rows):
    L.update(root, lambda led: led["agents"].extend(rows))


REG = [{"id": "T1", "status": "Live"}, {"id": "T2", "status": "Dropped"}, {"id": "T3", "status": "Running"}]


class LedgerRows(unittest.TestCase):
    def setUp(self):
        self.root = make_root()
        registry(self.root, REG)
        old = L.iso(L.datetime.now(L.timezone.utc) - timedelta(hours=3))
        add_agents(self.root, {"id": "a1", "task": "T1", "state": "running", "started": old},
                   {"id": "a2", "task": "T2", "state": "running", "started": old},
                   {"id": "a3", "task": "T3", "state": "running", "started": old})

    def test_live_and_dropped_close_running_stays(self):
        rc, _ = run(self.root, "agent-check", "T3")
        self.assertEqual(rc, 0)
        rows = {a["task"]: a for a in ledger(self.root)["agents"]}
        self.assertEqual((rows["T1"]["state"], rows["T1"]["done_by"], rows["T1"]["needs_check"]), ("done", "task-live", False))
        self.assertTrue(rows["T1"]["done_at"])
        self.assertEqual((rows["T2"]["state"], rows["T2"]["done_by"]), ("done", "task-dropped"))
        self.assertEqual(rows["T3"]["state"], "running")
        self.assertNotIn("done_by", rows["T3"])
        refs = [e["ref"] for e in ledger(self.root)["events"] if e["kind"] == "agent.closed_by_record"]
        self.assertEqual(sorted(refs), ["T1", "T2"])

    def test_check_of_live_row_says_closed(self):
        rc, out = run(self.root, "agent-check", "T1")
        self.assertEqual(rc, 0)
        self.assertIn("already closed", out)

    def test_missing_registry_changes_nothing(self):
        os.remove(Path(self.root) / "docs" / "project" / "registry.json")
        run(self.root, "agent-check", "T3")
        self.assertTrue(all(a["state"] == "running" for a in ledger(self.root)["agents"]))
        self.assertFalse(any(e["kind"] == "agent.closed_by_record" for e in ledger(self.root)["events"]))

    def test_reopen_still_works(self):
        run(self.root, "agent-check", "T3")
        rc, out = run(self.root, "agent-check", "T1", "--reopen", "T1")
        self.assertEqual(rc, 0)
        self.assertIn("reopened", out)
        run(self.root, "agent-check", "T1")
        row = [a for a in ledger(self.root)["agents"] if a["task"] == "T1"][0]
        self.assertEqual(row["state"], "running")

    def test_session_summary_treats_rows_as_done(self):
        led = L.load(self.root)
        with fake_gh(self.root, {"prs": [], "branches": []}):
            text = "\n".join(S.summary(self.root, {"check_min": 0}, led, S.H.now()))
        self.assertIn("needing a check: T3", text)
        self.assertIn("1 running", text)
        self.assertIn("Closed by the project record", text)
        self.assertEqual({a["task"]: a["state"] for a in ledger(self.root)["agents"]},
                         {"T1": "done", "T2": "done", "T3": "running"})


@contextlib.contextmanager
def fake_gh(root, data):
    d = tempfile.mkdtemp(prefix="fakegh-")
    script = Path(d) / "gh.py"
    script.write_text(FAKE_GH)
    (Path(d) / "data.json").write_text(json.dumps(data))
    log = Path(d) / "log.txt"
    log.write_text("")
    old = {k: os.environ.get(k) for k in ("DELIVERY_GH", "FAKE_GH_DATA", "FAKE_GH_LOG")}
    os.environ.update(DELIVERY_GH=str(script), FAKE_GH_DATA=str(Path(d) / "data.json"), FAKE_GH_LOG=str(log))
    try:
        yield log
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


DATA = {"default": "main",
        "prs": ["T1-old", "T3-new", "T2-gone", "release-x"],
        "branches": ["main", "ci-pass-records", "T1-old", "T1-keep", "T2-gone", "T2x-archive", "T3-new", "T1"]}


class Doctor(unittest.TestCase):
    def test_warn_with_counts(self):
        root = make_root()
        registry(root, REG)
        with fake_gh(root, DATA):
            ok, detail = D.check_stale_prs_branches(root, {})
        self.assertTrue(ok)
        self.assertTrue(detail.startswith("WARN 2 open PRs and 5 branches"), detail)
        self.assertIn("cleanup.py --sweep", detail)
        rows = {r["check"]: r for r in D.run_checks(str(root))}
        self.assertIn("stale-prs-branches", rows)

    def test_ok_with_zero(self):
        root = make_root()
        registry(root, REG)
        with fake_gh(root, {"prs": ["T3-a"], "branches": ["main", "T3-a"]}):
            ok, detail = D.check_stale_prs_branches(root, {})
        self.assertTrue(ok)
        self.assertFalse(detail.startswith("WARN"))

    def test_keep_list_never_counted(self):
        root = make_root({"cleanup": {"keep_branches": ["T1-keep", "T2*"]}})
        registry(root, REG)
        with fake_gh(root, dict(DATA, default="T1")):
            counts = D.stale_counts(str(root))
        # kept: main is not the default here but T1 is; T1-keep exact; T2* glob; ci-pass-records always
        self.assertEqual(counts, {"prs": 1, "branches": 1})

    def test_skipped_without_registry_or_gh(self):
        root = make_root()
        ok, detail = D.check_stale_prs_branches(root, {})
        self.assertTrue(ok)
        self.assertIn("skipped", detail)
        registry(root, REG)
        old = os.environ.get("DELIVERY_GH")
        os.environ["DELIVERY_GH"] = os.path.join(tempfile.mkdtemp(), "no-such-gh")
        try:
            ok, detail = D.check_stale_prs_branches(root, {})
        finally:
            if old is None:
                os.environ.pop("DELIVERY_GH", None)
            else:
                os.environ["DELIVERY_GH"] = old
        self.assertTrue(ok)
        self.assertIn("skipped", detail)


class SessionFlag(unittest.TestCase):
    def test_line_and_cache(self):
        root = make_root()
        registry(root, REG)
        led = L.empty_ledger()
        with fake_gh(root, DATA) as log:
            text = "\n".join(S.summary(root, {"check_min": 60}, led, S.H.now()))
            self.assertIn("Stale: 2 open PRs and 5 branches belong to Live or Dropped tasks; run cleanup.py --sweep", text)
            calls = len(log.read_text().splitlines())
            self.assertGreater(calls, 0)
            cache = json.loads((Path(root) / ".delivery" / "stale-cache.json").read_text())
            self.assertEqual((cache["prs"], cache["branches"]), (2, 5))
            text = "\n".join(S.summary(root, {"check_min": 60}, led, S.H.now()))
            self.assertIn("Stale: 2 open PRs", text)
            self.assertEqual(len(log.read_text().splitlines()), calls)   # the cache was used
            # an old cache is refreshed
            text = "\n".join(S.summary(root, {"check_min": 60}, led, S.H.now() + timedelta(minutes=61)))
            self.assertGreater(len(log.read_text().splitlines()), calls)

    def test_no_line_at_zero(self):
        root = make_root()
        registry(root, REG)
        with fake_gh(root, {"prs": [], "branches": ["main"]}):
            text = "\n".join(S.summary(root, {"check_min": 60}, L.empty_ledger(), S.H.now()))
        self.assertNotIn("Stale:", text)

    def test_hook_never_fails(self):
        root = make_root()
        (Path(root) / ".delivery" / "stale-cache.json").write_text("{bad")
        self.assertEqual(S.stale_flag_line(str(root), S.H.now()), "")


if __name__ == "__main__":
    unittest.main()
