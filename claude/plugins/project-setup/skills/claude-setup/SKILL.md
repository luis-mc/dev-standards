---
description: Apply the Claude Code config (status line, settings, model split, rules, the luismc plugins) to a project or ~/.claude/. One-time setup. Use on /luismc-project-setup:claude-setup.
model: sonnet
effort: medium
disable-model-invocation: true
---

# Claude setup

Plan first, then apply. A script does the work. You ask, show the plan, run it, report. Do not edit these files by hand.

`S=${CLAUDE_PLUGIN_ROOT}/scripts/claude_setup.py`

1. **Ask** in one AskUserQuestion batch: target (`project` recommended, `user`, `both`); put the model split in the user settings too (`--split-user`); effort for Opus and for Sonnet (`medium` recommended, `high`); effort of the code subagents (`medium`, `high`). Ask every run.
2. **Plan:** `python3 $S plan --target <t> [--split-user] --effort-opus <e> --effort-sonnet <e> --effort-subagent <e>`. Show the counts, each `conflict` as `key: current -> policy`, the `changes` lists, what lands outside the repo (`~/.claude/`, keybindings), and the `followups`. Print one line per step. Ask once: apply all, a named subset, or cancel. A conflict is replaced only when the owner says so: pass `--replace model,subagent_model,keybindings,rules,guide` for those.
3. **Apply:** same arguments with `apply`. Run the `followups` the owner agreed to (plugin installs, delivery config, docs init). A failed command is reported, and the rest goes on.
4. **Verify:** same arguments with `verify`. Exit 1 lists the failed checks: fix them, then verify again.
5. **Offers** (CI, branch protection, audits, plugin update, docs Stop hook): read `references/offers.md`. Read `references/report.md` for the closing table.
6. **Report** under **Done**, **Left for you**, **What you can do now**. Say what was already set, what was declined, and that the owner runs `/reload-plugins` and commits on a branch named `<task>-integration` (plugins never commit).

Safe to run again (the CI checks for another service are in `references/ci-checks.md`): a second run changes only what is missing. `CLAUDE.md` is never overwritten. Rules live at project level only.

Reasons and rules behind each piece: `references/policy.md`, `references/settings.md`, `references/plugins.md`, `references/rules-and-delivery.md`, `references/effort-drift.md`. Read one only when you must explain or change a piece.
