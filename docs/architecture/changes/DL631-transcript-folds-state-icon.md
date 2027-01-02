---
plugin: claude/plugins/transcript-folds/.claude-plugin/plugin.json
change: patch
task: DL631
---
The plugin no longer writes the per-call `counts` and `outcomes` state after each shell and edit call: nothing read them, and the render hooks work from the props of the call they draw. The unused `bandPieces` is removed. The state now has the four keys that are read (two switches, the tally and the root), and a test holds it there. The plugin has an icon. No version is edited.
