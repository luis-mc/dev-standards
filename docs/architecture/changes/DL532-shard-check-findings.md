---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL532
---

`ci_run_times.py`, `shard_balance.py check` and `delivery_doctor.py` stop passing blind on unnamed shards: new `ci_report.sharded_jobs`, a skipped-run reason, doctor checks `shard-names` and `run-times-shape`. The default `ci_report.shard_ratio_max` is 1.35 (R5.36, R5.38 to R5.41 of the delivery-speed spec).
