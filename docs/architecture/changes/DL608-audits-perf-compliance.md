---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
task: DL608
---
The performance-audit and compliance-audit skills run a script first, like security-audit. `scripts/performance_audit.py` finds round trips in loops, unbounded queries, pools and calls with no bound, retries with no cap, foreign keys with no index and heavy assets, and measures nothing. `scripts/compliance_audit.py` collects evidence per control (data inventory, erasure, consent, audit trail, retention, encryption, access, processors) and never says a project complies. Both print stable IDs, say what was not checked, support a baseline and project rules, and use `audit_common.py`.
