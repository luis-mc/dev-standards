---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
task: DL626
---
All audit scripts take `--fail-on` and `--sarif` for CI gates. The security audit checks the agent's own hooks, skills, servers and CI agent jobs, and adds rules for f-string SQL, path traversal, SSRF, open redirect, unverified JWT decode and `pull_request_target`. It runs zizmor, actionlint and osv-scanner when installed. `audit_tools.py` is an opt-in installer that checks a pinned sha256. Dead-code findings are grouped under the one dead root, and CI severity is capped by the time a fix saves. A Bearer value in a line no longer crashes the redaction. No version is edited.
