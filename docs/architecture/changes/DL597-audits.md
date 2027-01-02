---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
---
DL597: new skill `dead-code-audit` and script `scripts/dead_code_audit.py`. It finds code no shipped entry point reaches, code only tests call, files nothing connects, and suppressions that hide them. It covers Go, Rust, .NET, TypeScript and Python, uses pinned installed tools only, and marks a finding suspected when dynamic use may explain it. The `baseline` command moved into `audit_common.py`.
