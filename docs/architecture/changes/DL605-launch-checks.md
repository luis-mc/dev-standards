---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: minor
---
DL605, DL599: the launch checks are more exact. DL-36 and DL-89 skip read-only `Agent` calls. DL-11 ignores a sentence that forbids the branch gate and still refuses a brief that asks to run it. New DL-139 refuses a cloud create for repository work without `session_context.sources`. The recorder files a cloud launch under its `trig_` id, so `agent-eta` finds it. The brief reference notes routine updates, the run-once session id and where routine runs are listed.
