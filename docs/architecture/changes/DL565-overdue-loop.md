---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: patch
---
DL-33: the watcher checks the record every minute with no model. A Running or Waiting task 5 minutes past its Expected wakes the session once per Expected value (`OVERDUE <ID> expected <Expected>: set a new Expected ...`), and one still 10 minutes past moves to Needs you by `overdue-sweep` (D461, replaces the 60-minute grace).
