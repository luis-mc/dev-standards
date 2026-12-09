---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DL500
---

New `references/docs-config-schema.json` (docs.json, artifacts.json and the change-note config) and `references/manifest-schema.json` (the record manifest), each key with its default and the keys with no default marked required. `project_artifacts.py init` falls back to `Europe/Lisbon`, not UTC, when it cannot tell the machine's zone. Tests keep the schema defaults equal to the code constants.
