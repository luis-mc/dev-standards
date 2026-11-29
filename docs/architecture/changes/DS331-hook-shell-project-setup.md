---
plugin: claude/plugins/project-setup/.claude-plugin/plugin.json
change: patch
task: DS331
---
The SessionStart command hook in `hooks/hooks.json` declares `"shell": "bash"`, a field the hooks reference supports for plugin hooks (D352).
