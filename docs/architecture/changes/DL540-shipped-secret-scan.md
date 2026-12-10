---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL540
---

Shipped files no longer trip the pre-commit secret pattern scan: the rerun-narrow action passes its token as `RERUN_GH_AUTH`, `same_tree_pass.py` prints `same-tree check:` lines, and a test scans every template and adapter file (R5.341 of the delivery spec).
