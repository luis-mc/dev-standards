---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: patch
---
DL-32: `agent-check` clears a stall when the check finds the agent alive (newer `--last-event-at`, or a `--note` without the new `--stalled` flag), and the Stop hook no longer blocks on a stall older than that check (D460).
