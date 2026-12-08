---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL477
---

The Watcher pane module now runs `delivery_wake.py --once` every 5 minutes, reads the wake events for its session and submits one prompt per cycle, so no session needs to re-arm a check.
