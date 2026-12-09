---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL522
---

New template script ci_output.py writes step outputs and job summaries to the file the adapter's output_env and summary_env name; area_select.py, affected_targets.py, carry_plan.py, changed_areas.py, ci_rerun_first.py, rust_scope.py and rust_ci.py use it (DL522).
