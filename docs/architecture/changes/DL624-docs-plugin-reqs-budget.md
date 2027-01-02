---
plugin: claude/plugins/docs/.claude-plugin/plugin.json
change: minor
---
DL624: new `spec_get.py` prints one requirement or section by ID. `docs_check.py` warns for a requirement no test names (Q1), for a context budget breach (B1 to B4) and for a major change note with no owner approval record (A1). `docs.json` takes `context_budget` and `owner_approval`. The README says why `tests/` and the design-system templates stay in the install.
