---
plugin: claude/plugins/audits/.claude-plugin/plugin.json
change: minor
task: DL604
---
The audit scripts work on a repository of 10,000 files. Dead-code reachability uses a work list, not recursion. When the file cap is hit, the dead-code, security and CI reports say so at the top, every dead-code finding is suspected, and `--max-files` raises the cap. cargo and Go tools are found in `CARGO_HOME/bin`, `~/.cargo/bin`, `GOBIN`, `GOPATH/bin` and `~/go/bin` when not on PATH. `.delivery` folders are not scanned.
