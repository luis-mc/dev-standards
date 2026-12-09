---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DL510
---

`delivery_watch.py`, `ci_watch.py`, `cancel_old_run.py`, `train_freeze.py` and `fallback_launch.py` call neutral `forge.py` functions instead of raw host arguments. `forge.py` gains twenty functions (R5.300, R5.310). The three copies stay equal.
