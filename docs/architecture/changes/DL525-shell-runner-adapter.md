---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
---
The delivery plugin gets `adapters/shell-runner/`, a reference host with no vendor: it answers the host contract from local files and git, and is plugged in only through `DELIVERY_FORGE_BIN` (DL525).
