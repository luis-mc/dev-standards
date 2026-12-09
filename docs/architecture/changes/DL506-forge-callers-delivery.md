---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL506
---

forge.py gains pr_head_name and runs_on_branch (DL506); the delivery templates session_guard.py and agent_ci.py use them.
