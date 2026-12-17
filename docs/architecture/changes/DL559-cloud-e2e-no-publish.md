---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: patch
---
DL-88: the pre-push e2e check also names `branch_gate.py --e2e-only --no-publish` for a session that cannot publish (a cloud proxy); `--e2e-only` whose specs passed now exits 0 when only the publish fails, since the check reads the local result.
