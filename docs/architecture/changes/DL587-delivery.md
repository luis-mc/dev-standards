---
spec: claude/plugins/delivery/references/deliveryspec.md
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
---
DL-136 to DL-138: the watcher writes Built and Live on the release, cargo and rider tasks from the ledger and git, in one locked call; it no longer sets Needs you; the Stop hook warns once about rows that drift from the ledger and git and names `delivery_progress.py sync`.
