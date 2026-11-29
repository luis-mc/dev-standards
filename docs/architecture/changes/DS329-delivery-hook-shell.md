---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DS329
---
D352: every command hook in `hooks/hooks.json` declares `"shell": "bash"`, so Windows runs it through Git Bash and not PowerShell.
