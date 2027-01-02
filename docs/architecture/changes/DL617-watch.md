---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: minor
---
DL617: the wake writes green news (CI green, train green) with `wake: false` in auto merge mode, and batches QUIET and NO PUSH news for `wake.batch_min` minutes. An overdue task whose Expected is a default is extended by code from the measured p75; real late tasks give one OVERDUE line for the group. The four shipped `ci.yml` templates drop the `pull_request` `paths` and `paths-ignore` filters, as DL-116 says; the push filter stays.
