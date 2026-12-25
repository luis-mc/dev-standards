---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
---
D465: `update` no longer adds the template Go unit step to `gate.json` when a project step already runs the Go tests. The Go template's unit step drops its flat `-timeout 10s`, which limited a whole package binary and failed slow packages.
