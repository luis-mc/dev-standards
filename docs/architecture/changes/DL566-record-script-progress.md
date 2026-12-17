---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
---
DL566: delivery_wake.py finds the record script through the plugin cache, says once when it finds none, polls the record every 10 seconds between ticks, and retries a failed progress-branch push after one minute (at once on a changed record).
