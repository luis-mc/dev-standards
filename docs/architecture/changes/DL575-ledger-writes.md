---
spec: claude/plugins/delivery/references/deliveryspec.md
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
---
D467, D468: far fewer ledger writes. Unchanged writes are skipped, answered owner questions older than the retention days are dropped, the watcher beats in its own small file, and one agent pass makes one write.
