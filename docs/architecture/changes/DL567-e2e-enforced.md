---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: patch
---
D462: under `local_gate: smoke`, a UI change whose specs cannot be named runs the whole e2e suite instead of skipping it. `join.py` skips a branch whose required e2e did not pass for its head and names the command to run.
