---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
task: DL455
---
delivery_doctor.py adds the check workflow-guards (D409, DELIVERYSPEC DL-134): it fails when a pull_request workflow has a job with no draft guard, or a push to the default branch runs without same_tree_pass.py or ci_skip_check.py. delivery_config.py reads and validates the new lists ci.same_tree_allow (default package.yml, release.yml) and ci.draft_guard_allow.
