---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
task: DS330
---
docs_setup.py init no longer creates docs/archive/, and migrate leaves app design specs and research in place with a finding to delete them instead of moving them to docs/archive/ (D364). design_system.py and the TypeScript guard templates accept a deleted version that approvals.json marks `retired`; an existing docs/archive/ still passes.
