---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: patch
---

The security-audit skill now runs scripts/security_audit.py first and judges its output; before, the script shipped but the skill did not call it (DL602). The CI audit skill points to dead-code-audit (DL601). A test checks that each audit skill runs its script.
