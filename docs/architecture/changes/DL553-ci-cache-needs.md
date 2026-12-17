---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
---
DL553: the shipped go and ts ci.yml and package.yml turn the setup-go and setup-node cache off on pull requests and keep it on push and manual runs (D455). test_dl147_workflow_needs.py reports a `needs:` entry whose outputs and artifacts the job never uses, unless the line says `# needs-use: allow <reason>`.
