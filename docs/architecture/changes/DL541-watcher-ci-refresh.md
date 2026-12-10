---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL541
---
R5.350: delivery_wake.py refreshes the record's CI runs with no model when a watched run starts or finishes, and every 5 minutes (wake.ci_refresh_min) while a stored run is queued or running; the one progress-branch writer then writes the new md and html.
