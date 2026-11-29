---
spec: claude/plugins/delivery/references/deliveryspec.md
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
---
DL-133 (D362): with `watcher.release_fold` on (default off), the watcher folds the change notes on the default branch after each merge in a temporary clone and pushes one fold commit, never forced. A refused push is retried once on the new head; a failure pushes nothing, marks the release row's fold pending and is said once by the Stop hook.
