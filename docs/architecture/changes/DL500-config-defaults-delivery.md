---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL500
---

Every key of `.delivery/config.json` declares its default in `references/config-schema.json`. `tz` defaults to `Europe/Lisbon`. The keys `eta_table`, `outbound_deny` and `registry_open` are removed from the schema and the template config. The schema gains entries for the keys the code already read: `check_interval_min`, `watcher.check_interval_min`, `watcher.lost_after_min`, `release_branches`, `ci_watch.cancel_on_red`, `full_progress.settle_sec`. `ci.cloud.repo` and `install_state_files[].product` and `.path` are required.
