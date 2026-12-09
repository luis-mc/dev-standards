---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL507
---
join, cleanup, delivery_log and ci_skip_check call neutral forge functions instead of gh and refs/pull/N/head; forge.py gains small read and write functions (DL507).
