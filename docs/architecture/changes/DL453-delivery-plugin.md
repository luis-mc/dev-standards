---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL453
---
New `same_tree_pass.py`, the first step of the `decide` job in every `ci.yml` template: a default-branch push passes when its tree equals the merged pull-request head and every run on that head is green, and prints `same tree as PR #N at <sha>`. Any doubt or error runs the full CI. `delivery_doctor.py` has a new check `same-tree`.
