---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
spec: claude/plugins/delivery/references/deliveryspec.md
change: minor
---
DL615: the hooks start faster and refuse less. `hooks/entry.sh` tests for `.delivery/` and picks the interpreter with bash builtins, so a project that did not opt in pays near zero (DL-140). The launch rules check task launches only. A refused launch lists every fault at once, state rules first, and a missing model or effort is filled through `updatedInput` (DL-141). The wake starts from an async `asyncRewake` hook, the pane module marks its session, and a missing wake is a note, not a Stop block (DL-142).
