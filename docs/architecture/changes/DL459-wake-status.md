---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL459
---
`scripts/delivery_wake.py` writes `.delivery/state/wake-status.txt` and `wake-status.log` after every check. New `hooks/watcher-pane.tsx` (a modules entry in `hooks/hooks.json`, `types/index.d.ts`, `types` in `plugin.json`): a Watcher side pane with the latest checks and a `/delivery-watcher` toggle command, only in a project with `.delivery/`.
