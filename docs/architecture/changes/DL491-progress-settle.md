---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DL491
---
The Full Progress publisher writes the progress branch while a session is open, once the record has been still for the settle time, not only at turn end. It skips a run when one is busy or the record hash is unchanged. No model call.
