---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: patch
---
DL-86: an affected e2e run also runs every spec file that `e2e_map` does not name, so a spec missing from the map is no longer skipped; the gate prints those specs and the doctor warns of them (`gate.e2e_map`).
