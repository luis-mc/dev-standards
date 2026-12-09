---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL504
---
delivery_watch.py, delivery_wake.py and ci_runs.py call the neutral forge functions; forge.py adds a via() seam and six read functions.
