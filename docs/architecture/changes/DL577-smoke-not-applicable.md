---
spec: claude/plugins/delivery/references/deliveryspec.md
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
---
DL577: DL-18 can be not applicable. A repository with no production deploy sets `smoke` to `{"required": false, "reason": "..."}` in `.delivery/config.json`. Its Stop warning, watcher smoke step and `delivery_ledger.py smoke` then skip DL-18, the doctor prints the reason, and the config is refused without a reason. Unset, DL-18 works as before.
