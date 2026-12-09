"""DL508 (D391 stage 3, piece C5): artifact_prune, carry_plan and ci_rerun_first ask the neutral forge
functions. A fake adapter that returns neutral shapes gives the result the host's own output gave."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

DELIVERY = Path(__file__).resolve().parents[1] / "templates" / "shared" / "scripts" / "delivery"
sys.path.insert(0, str(DELIVERY))


def load(name):
    spec = importlib.util.spec_from_file_location(name, DELIVERY / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


import forge  # noqa: E402

P = load("artifact_prune")
CP = load("carry_plan")
RF = load("ci_rerun_first")


def host_says(*docs):
    """A forge.run stand-in that prints the host's own JSON, one document per page."""
    def fake(args, **options):
        return subprocess.CompletedProcess(args, 0, "\n".join(json.dumps(d) for d in docs), "")
    return fake


RAW_ARTIFACTS = [
    {"total_count": 3, "artifacts": [
        {"id": 5, "name": "web", "size_in_bytes": 10, "expired": False, "created_at": "2026-01-02T00:00:00Z",
         "workflow_run": {"id": 50, "head_sha": "aaa"}},
        {"id": 4, "name": "web", "size_in_bytes": 20, "expired": False, "created_at": "2026-01-01T00:00:00Z",
         "workflow_run": {"id": 40, "head_sha": "bbb"}}]},
    {"total_count": 3, "artifacts": [
        {"id": 3, "name": "api", "size_in_bytes": 30, "expired": False, "created_at": "2026-01-01T00:00:00Z"}]},
]
NEUTRAL_ARTIFACTS = [
    {"id": 5, "name": "web", "size": 10, "expired": False, "created_at": "2026-01-02T00:00:00Z",
     "run_id": 50, "head_sha": "aaa"},
    {"id": 4, "name": "web", "size": 20, "expired": False, "created_at": "2026-01-01T00:00:00Z",
     "run_id": 40, "head_sha": "bbb"},
    {"id": 3, "name": "api", "size": 30, "expired": False, "created_at": "2026-01-01T00:00:00Z",
     "run_id": None, "head_sha": None},
]
RAW_RUNS = {"workflow_runs": [
    {"id": 7, "head_sha": "old", "status": "completed", "conclusion": "success",
     "created_at": "2026-11-10T10:00:00Z", "updated_at": "2026-11-10T10:05:00Z", "html_url": "http://r/7",
     "pull_requests": [{"number": 3}]},
    {"id": 8, "head_sha": "x", "status": "completed", "conclusion": "failure",
     "created_at": "2026-11-10T11:00:00Z", "pull_requests": []}]}
RAW_JOBS = {"jobs": [{"name": "unit", "conclusion": "success", "id": 1, "steps": []},
                     {"name": "e2e", "conclusion": "failure"}]}


class ForgeFunctions(unittest.TestCase):
    def test_artifacts_repo_maps_the_host_pages(self):
        with mock.patch.object(forge, "run", host_says(*RAW_ARTIFACTS)):
            self.assertEqual(forge.artifacts_repo("o/r"), NEUTRAL_ARTIFACTS)

    def test_workflow_runs_and_jobs_map_the_host_output(self):
        with mock.patch.object(forge, "run", host_says(RAW_RUNS)) as run:
            runs = forge.workflow_runs("o/r", "ci.yml", branch="b", event="pull_request", status="completed")
        self.assertEqual(runs[0], {"id": 7, "head_sha": "old", "status": "completed", "conclusion": "success",
                                   "created_at": "2026-11-10T10:00:00Z", "updated_at": "2026-11-10T10:05:00Z",
                                   "url": "http://r/7", "pr_numbers": [3]})
        self.assertEqual(runs[1]["pr_numbers"], [])
        with mock.patch.object(forge, "run", host_says(RAW_JOBS)):
            self.assertEqual(forge.run_job_results("o/r", 7),
                             [{"name": "unit", "conclusion": "success"}, {"name": "e2e", "conclusion": "failure"}])

    def test_a_failed_call_is_a_forge_error_with_the_host_text(self):
        bad = lambda args, **o: subprocess.CompletedProcess(args, 1, "", "HTTP 404 Not Found")
        with mock.patch.object(forge, "run", bad):
            with self.assertRaises(forge.ForgeError) as ctx:
                forge.artifact_delete_in("o/r", 9)
        self.assertIn("404", ctx.exception.stderr)


class ArtifactPrune(unittest.TestCase):
    def test_a_fake_adapter_gives_the_same_plan(self):
        deleted = []
        env = {"GITHUB_REPOSITORY": "o/r", "GH_TOKEN": "t", "ARTIFACT_PRUNE_PAUSE": "0"}
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, env), \
                mock.patch.object(P.forge, "artifacts_repo", lambda repo, timeout=None: NEUTRAL_ARTIFACTS), \
                mock.patch.object(P.forge, "artifact_delete_in",
                                  lambda repo, ident, timeout=None: deleted.append(ident)), \
                contextlib.redirect_stdout(out):
            code = P.main(["--json", "--config", str(Path(d) / "none.json")])
        report = json.loads(out.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(deleted, [4])
        rows = {r["name"]: r for r in report["artifacts"]}
        self.assertEqual((rows["web"]["kept"], rows["web"]["deleted"], rows["web"]["bytes_freed"]), ([5], [4], 20))
        self.assertEqual(rows["api"]["kept"], [3])

    def test_not_found_on_delete_is_gone(self):
        err = forge.ForgeError("x", 1, "", "HTTP 404 Not Found")
        with mock.patch.object(P.forge, "artifact_delete_in", side_effect=err):
            self.assertEqual(P.delete_artifact("o/r", 4), "gone")


class CarryPlan(unittest.TestCase):
    def test_a_fake_adapter_gives_the_same_runs_jobs_and_merged_pr(self):
        neutral_runs = [{"id": 7, "head_sha": "old", "status": "completed", "url": "http://r/7", "pr_numbers": [3]},
                        {"id": 8, "head_sha": "x", "status": "completed", "url": "http://r/8", "pr_numbers": [4]},
                        {"id": 9, "head_sha": "y", "status": "completed", "url": "", "pr_numbers": []}]
        with mock.patch.object(CP.forge, "workflow_runs", lambda *a, **k: neutral_runs):
            self.assertEqual([r["id"] for r in CP.pr_runs("o/r", "ci.yml", 3, "b")], [7, 9])
        with mock.patch.object(CP.forge, "run_job_results", lambda *a, **k: [{"name": "unit", "conclusion": "success"}]):
            self.assertEqual(CP.jobs_of_run("o/r", 7), [{"name": "unit", "conclusion": "success"}])
        prs = [{"number": 1, "head_ref": "a", "merge_sha": "zzz", "merged_at": None},
               {"number": 2, "head_ref": "b", "merge_sha": "m1", "merged_at": "2026-11-27T10:00:00Z"}]
        with mock.patch.object(CP.forge, "commit_prs", lambda *a, **k: prs):
            self.assertEqual(CP.merged_pr("o/r", "m1")["head_ref"], "b")
            self.assertIsNone(CP.merged_pr("o/r", "other"))

    def test_the_run_url_of_a_proof_is_the_neutral_url(self):
        defs = {"unit": {"name": "unit"}}
        heads = CP.group_heads([{"id": 7, "head_sha": "old", "status": "completed", "url": "http://r/7"}], "new")
        proofs = CP.find_proofs(heads, ["unit"], defs, lambda rid: [{"name": "unit", "conclusion": "success"}])
        self.assertEqual(proofs["unit"]["run_url"], "http://r/7")

    def test_a_failure_of_the_host_is_undecided(self):
        with mock.patch.object(CP.forge, "pr_in", side_effect=forge.ForgeError("boom", 1)):
            with self.assertRaises(CP.Undecided):
                CP.ask(CP.forge.pr_in, "o/r", 3)


class CiRerunFirst(unittest.TestCase):
    def test_a_fake_adapter_gives_the_same_decision(self):
        runs = [{"id": 7, "head_sha": "a" * 40, "created_at": "2026-11-10T10:00:00Z"}]
        jobs = [{"name": "lint, types, boundaries", "conclusion": "failure"},
                {"name": "integration tests (pg)", "conclusion": "success"},
                {"name": "web E2E shard 1", "conclusion": "success"}]
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "c.json"
            cfg.write_text('{"rerun_first": true}')
            args = RF.argparse.Namespace(repo="o/r", workflow="ci.yml", branch="b", sha="b" * 40,
                                         event="pull_request", only="", selected=None, config=str(cfg))
            with mock.patch.object(RF.forge, "workflow_runs", lambda *a, **k: runs), \
                    mock.patch.object(RF.forge, "run_job_results", lambda *a, **k: jobs):
                rerun, first, held, _ = RF.decide(args)
        self.assertEqual((rerun, first, sorted(held)), (True, ["verify"], ["e2e-shard", "integration"]))

    def test_the_status_goes_to_the_neutral_function(self):
        with mock.patch.object(RF.forge, "commit_status_set") as post:
            RF.post_status("o/r", "s" * 40, "pending", "held  jobs", "")
        self.assertEqual(post.call_args[0][:5], ("o/r", "s" * 40, "pending", "rerun-first/held", "held jobs"))


if __name__ == "__main__":
    unittest.main()
