---
plugin: claude/plugins/project-setup/.claude-plugin/plugin.json
change: minor
---
The user-level questions_stop.py hook skips a project with a .delivery/ folder, so only the delivery Stop hook checks the question rules there (D371, R5.27).
