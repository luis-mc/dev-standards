"""DL504: the watcher, the wake script and the CI runs collector read the host through the neutral forge
functions. A fake adapter that answers in the neutral shapes gives the result the raw gh output gave."""
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import _helpers  # noqa: F401
import forge
import delivery_wake as DW
import delivery_watch as W
import ci_runs as R
from _helpers import make_root

FIX = Path(__file__).resolve().parent / "fixtures" / "ci_runs"
SHA = "c" * 40


class NeutralShapes(unittest.TestCase):
    def test_watch_current_head_and_cancel(self):
        root = make_root({"ledger_retention_days": 0})
        calls = []
        sh = mock.Mock()
        sh.run = lambda argv, cwd=None, timeout=120: (calls.append(list(argv)) or (0, "", ""))
        w = W.Watcher(root, sh=sh, now=lambda: datetime(2026, 10, 14, tzinfo=timezone.utc), out=lambda *_: None,
                      ci_runs=False, repo="o/r")
        pr = {"number": 7, "state": "open", "draft": False, "head_ref": "b", "head_sha": SHA,
              "base_ref": "main", "merge_state": None, "ready_at": None, "url": None}
        with mock.patch.object(forge, "pr_get", return_value=pr):
            self.assertEqual(w.current_head({"pr": 7}), (SHA, "OPEN"))
        with mock.patch.object(forge, "pr_get", return_value=dict(pr, state="merged")):
            self.assertEqual(w.current_head({"pr": 7}), (SHA, "MERGED"))
        self.assertEqual(w._cancel_run(9), 0)
        self.assertEqual(calls[-1][1:], ["run", "cancel", "9", "--repo", "o/r"])
        self.assertEqual(w._rerun_run(9, failed_only=True)[0], 0)
        self.assertEqual(calls[-1][1:], ["run", "rerun", "9", "--failed", "--repo", "o/r"])

    def test_wake_ci_news_from_neutral_shapes(self):
        wake = DW.Wake.__new__(DW.Wake)
        wake.state = {"told": {}}
        wake.root = "."
        prs = [{"number": 5, "head_ref": "DL9-x", "head_sha": SHA, "draft": False}]
        runs = [{"name": "ci", "status": "completed", "conclusion": "success"},
                {"name": "lint", "status": "completed", "conclusion": "failure"}]
        with mock.patch.object(forge, "prs_open", return_value=prs), \
                mock.patch.object(forge, "run_names_for", return_value=runs):
            news = wake.ci()
        self.assertEqual(news, ["CI red: lint PR #5 DL9-x " + SHA[:9]])

    def test_ci_runs_collector_with_neutral_adapter(self):
        runs = json.loads((FIX / "runs.json").read_text())["workflow_runs"]
        jobs = json.loads((FIX / "jobs.json").read_text())
        col = R.Collector(make_root({"ci": {"fallback": {"after_min": 10}}}), repo="o/r",
                          now=lambda: datetime(2026, 11, 4, 15, tzinfo=timezone.utc),
                          slot_log=str(FIX / "slot-log.jsonl"), claims=lambda sha: [])
        with mock.patch.object(forge, "repo_get", return_value={"default_branch": "main"}), \
                mock.patch.object(forge, "runs_recent", return_value=runs), \
                mock.patch.object(forge, "run_jobs", side_effect=lambda repo, i: (jobs.get(str(i)) or {}).get("jobs", [])):
            doc = col.collect()
        self.assertEqual([e["run_id"] for e in doc["finished"]], [102, 101, 103, 104, 105])


if __name__ == "__main__":
    unittest.main()
