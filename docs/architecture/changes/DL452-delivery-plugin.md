---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL452
---
fast_guards.py adds the pre-push guard docs-index-fresh: when a push changes a docs/ file, it runs the docs plugin's `docs_index.py check` on the pushed tree and fails when `docs_index.py build` would change a generated doc. The agent brief template makes `docs_index.py build`, then `docs_check.py --strict`, the last step before every push.
