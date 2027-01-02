---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: minor
---
DL591: the rust CI template drops `cargo check` (clippy covers the same targets) and the rust gate loses its `typecheck` step. `sqlx-cli` is built once from a pinned, checksum-verified source and its binary is cached, instead of `cargo install` each run. `ci_tool.py` crate entries accept `cargo_args`, and `tools_pin.py crate` accepts `--bin` and `--cargo-args`. The ts workflows restore the pnpm store on pull requests without saving it.
