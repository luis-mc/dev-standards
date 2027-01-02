---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: minor
---
DL618: new `delivery_cost.py` (tokens per task and release from the session logs, a list-price estimate, stored in the ledger under `costs` with `--write`, report only) and `delivery_tamper.py` (warns on deleted tests, new skips, fewer assertions and gate edits). `.delivery/risk.json` picks the watcher's merge mode by risk and is off by default. New `references/list-prices.json`; the ledger schema knows `costs`.
