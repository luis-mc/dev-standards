---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: patch
---
The progress branch has one writer at a time: the version hash ignores the generator stamp, an older generator skips a newer page, a lock in the worktree's git dir serializes writers, and the publisher module passes `--defer-to-watcher`.
