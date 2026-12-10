---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL536
---

The status line's "waiting on you" reads a Waiting task's `waits_on` first: `owner` counts, `work` and `project` do not; a row without it still matches a basis that names the owner (R5.331 of the delivery spec).
