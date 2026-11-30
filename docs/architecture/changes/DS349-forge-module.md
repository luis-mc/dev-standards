---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DS349
---
New module `forge.py` (in `scripts/` and in the project copy `templates/shared/scripts/delivery/`) is the one place that starts `gh`. `DELIVERY_FORGE_BIN` names the program (default `gh`). The delivery scripts call it instead of starting `gh` themselves; arguments, timeouts and error handling are unchanged (D391 to D395, stage 1).
