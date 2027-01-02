---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: minor
---
DL616: one dispatcher per hook event (`hook_dispatch.py`), an async shell recorder behind a builtin input filter, and no dead `Workflow` matcher (DL-145). Every refusal and Stop block is logged, and `delivery_report.py` lists refusals per rule, repeats, tokens sent again and rules that never fired; the hook state file is written atomically (DL-143). The `delivery` block takes typed `where`, `pc_bound` and `ui` fields (DL-144). New `delivery_launch_plan.py` prints the siblings, caps, cloud or PC, measured eta and a ready block before a launch (DL-147). Rule text names plugin files by absolute path (DL-146).
