---
plugin: claude/plugins/project-setup/.claude-plugin/plugin.json
change: minor
task: DL459
---
The `claude-setup` asset `statusline.sh` has a new segment 5 that shows the delivery watcher's latest check from `.delivery/state/wake-status.txt` (green ok, yellow news, red when the file is older than 15 minutes).
