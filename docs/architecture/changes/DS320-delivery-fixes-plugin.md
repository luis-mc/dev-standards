---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DS320
---
`change_notes.py check` refuses a version edit on every branch, release and integration branches too. Only the fold commit on the default branch may change a version. Review fixes from DS312 in the README, CONTRACT.md and the watcher.
