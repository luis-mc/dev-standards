---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
---
DL593: the `security-audit` skill is rebuilt as a mix. `scripts/security_audit.py` runs the installed scanners and built-in rules (`rules/security.json`) and prints a compact list with stable IDs. The skill judges only that list, then does one capped discovery pass. With the user's agreement it writes `.audit/security-rules.json` (a confirmed discovery becomes a rule) and `.audit/security-baseline.json` (reviewed findings). Shared helpers are in `scripts/audit_common.py`. The skill is much shorter.
