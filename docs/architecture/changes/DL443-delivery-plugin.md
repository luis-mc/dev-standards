---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL443
---
The watcher marks a running cloud agent `lost` when its branch is not on origin after `watcher.lost_after_min` (default 15) minutes, logs `agent.head_mismatch` when origin's head does not build on the reported head, and logs `agent.needs_you` (and sets the task to Needs you when a project record exists) for a row that closed NOT READY or ended with no push.
