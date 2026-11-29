---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DS329
---
D356: equal helper copies now import one definition. `cloud_shard.py`, `pass_records.py` and `run_suite.py` take `now_iso` from `delivery_common.utc_now`, and `delivery_eta.py` takes its time parser from `hooklib.parse_ts`. Copies that differ in behaviour stay as they are.
