---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL508
---

forge.py gains repo_name, artifacts_repo, artifact_delete_in, workflow_runs, runs_with_status, run_job_results, prs_open_in, pr_in, commit_prs and commit_status_set (DL508); the delivery templates artifact_prune.py, carry_plan.py and ci_rerun_first.py use them.
