---
plugin: claude/plugins/project-setup/.claude-plugin/plugin.json
change: patch
---
claude-setup: the `.delivery/config.json` key list in `references/rules-and-delivery.md` now matches the shipped template. It drops `eta_table`, `heavy_commands`, `outbound_deny`, `long_pole_globs` and `update_state_files`, and says the template's `tz` is `Europe/Lisbon` (D435), not UTC.
