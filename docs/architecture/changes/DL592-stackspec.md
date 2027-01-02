---
spec: claude/plugins/project-setup/references/stackspec.md
plugin: claude/plugins/project-setup/.claude-plugin/plugin.json
change: minor
---
§12 and §13.1 item 11: the CI secret scan of one push or pull request MUST examine the commits it added, and full history MUST be scanned in CI every night and when the scanner's configuration changes. A range scan MUST fail closed to full history, and a red nightly scan MUST be as visible as other nightly failures.
