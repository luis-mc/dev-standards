---
plugin: claude/plugins/project-setup/.claude-plugin/plugin.json
change: minor
task: DS331
---
claude-setup no longer ships a copy of `clarifying-questions.md`. For a user-level target it copies the installed luismc-delivery plugin's file at install time, and skips it with a note when that plugin is not installed (D368).
