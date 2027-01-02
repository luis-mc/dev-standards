---
spec: claude/plugins/delivery/references/deliveryspec.md
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
---
DL-33: the wake watcher no longer moves a late task to Needs you. Its OVERDUE line asks for a real status or a new Expected. An agent that ends NOT READY still sets Needs you, now with a reason.
