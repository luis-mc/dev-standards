---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL546
---
R5.361: the pre-push hook runs the new gate_push_check.py and refuses a task-branch push when the last gate result failed, is missing, or is for another head whose diff to the pushed head changes a file outside gate.json inert_paths.
