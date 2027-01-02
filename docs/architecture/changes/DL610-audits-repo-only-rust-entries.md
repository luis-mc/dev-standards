---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: patch
task: DL610
---
`scripts/dead_code_audit.py` keeps only tool results whose file is inside the repository, so third-party crates from the cargo registry no longer fill the list. Rust functions with a test attribute (`#[test]`, `#[tokio::test]` and the like) and the methods of a zbus `#[interface]` impl count as entry points.
