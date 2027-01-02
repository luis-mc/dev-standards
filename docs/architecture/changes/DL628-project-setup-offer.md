---
plugin: claude/plugins/project-setup/.claude-plugin/plugin.json
change: minor
task: DL628
---
`scripts/plugin_update_offer.py` offers the project update only when a file that `claude-setup` writes would change (it stamps file hashes, not plugin versions) and lists the changed files, hook files first. New `presets/hardened-settings.json` asset and `harden plan|apply --yes|decline` commands: a sandbox with `failIfUnavailable`, a network allow list and deny rules for secret files, offered and asked, never applied on its own. No version is edited.
