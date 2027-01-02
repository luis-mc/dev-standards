---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
---
The CI secret scan of a push or pull request reads only the commits it added: `secret_scan_range.py` gives the range and falls back to full history for a new branch, a force push, a zero or missing base or a shallow clone. The new `secret-scan-full.yml` scans full history every night, and a `.gitleaks.toml` change makes its own run scan full history; the doctor check `secret-scan` fails when it is missing.
