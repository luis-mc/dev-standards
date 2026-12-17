---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: patch
---
DL-03: a failed run on the head keeps the train red until that same run is re-run and passes; a newer run of the workflow (a PR edit or reopen, often with every job skipped) no longer hides it, so the watcher no longer merges such a PR red.
