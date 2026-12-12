---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
---
DL547: delivery_wake.py --read-events never replays old events; a session with no mark starts at the newest event, and claimed or day-old events are skipped.
