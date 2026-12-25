# claude-setup: rule files, delivery config and memory map

Part of the `claude-setup` skill. Read it in step 2, for each target, after the questions Stop hook.

### `rules/agents-and-integration.md` — add if missing; when it differs, the user chooses

`.claude/rules/agents-and-integration.md` (project; `~/.claude/rules/` only when the target is not a project, see "Rules live at one level" in `SKILL.md`). Claude Code loads every
`.md` under `rules/` as instructions alongside `CLAUDE.md`. The agent and
integration behaviour lives here, not in `CLAUDE.md`, because a rule file
reaches projects whose `CLAUDE.md` already exists and must not be touched. Like
the statusline, this file is plugin-owned policy, so a missing file is written
without asking. When the target already has the file and it differs from the
template (after the placeholder is filled), do not replace it silently. Ask
once per target, with AskUserQuestion, in the step 3 round:
**overwrite** (take the shipped file whole), **merge** (take the shipped text
for every rule line whose `check:` tag ID is in the template, keep the local
lines that carry no shipped tag ID, and list what changed), or **keep** (leave
the file; report that it differs). The user chooses; there is no default. A
file identical to the template needs no question.

The template points to `docs/guides/agent-delivery-details.md` for the
CI-gate path, join, CI scope, watching CI and cleanup. Copy
`assets/docs/guides/agent-delivery-details.md` to the target's
`docs/guides/` when it is missing; when it differs, ask the same
overwrite / merge / keep question. For the user target there is no `docs/`, so
skip the guide and say so in the step 5 report.

The template contains the placeholder `{{SUBAGENT_EFFORT}}`. When writing the
file, substitute the Sonnet effort chosen in step 1 (`medium` or `high`) for
every occurrence. Do not copy the file by hand: run `python3 <plugin>/scripts/render_rules.py --effort <medium|high> --out <target>/.claude/rules/agents-and-integration.md`, which fills the placeholder and refuses a file that still holds a marker. The placeholder never reaches a target. The file tells the
main loop to pass `effort` on each Agent call that launches an implementation
subagent. This is needed on top of the settings entry. The docs do not say a
`modelSettings` entry applies to subagents, but they do document the Agent
call's `effort` parameter.

**Remove the old file.** Earlier versions of this skill wrote
`rules/model-delegation.md`. When a target holds that file, delete it, so the
two rule files never contradict each other. Queue it in the change plan as a
**removal**, and list it under "removed" in the step 3 summary. Only that exact
file name is removed, and only from a target being applied.

**The `scripts/delivery/*` paths.** The rule and the guide
`docs/guides/agent-delivery-details.md` cite the scripts under
`scripts/delivery/`. Those scripts exist only where `delivery_ci_install.py`
installed them. This skill does not install them. In a repo
without them, the cited lines are guidance for tooling that has not been
generated yet. Say so in the step 5 report when the
project target has no `scripts/delivery/` directory.

### `rules/clarifying-questions.md` — user level only

`~/.claude/rules/clarifying-questions.md`, only when the target is not a project.
The delivery plugin's `rules/clarifying-questions.md` is the one copy; this
skill carries none (D368). A user-level target has no delivery hook, so it needs
the file. On that target, copy it from the installed delivery plugin on every
install and every re-run, with no question asked.

Find the installed `luismc-delivery` plugin root: the `installPath` of its
entry in `~/.claude/plugins/installed_plugins.json`, or the path that
`claude plugin list` shows for it. Copy `<luismc-delivery>/rules/clarifying-questions.md`
from there. When that plugin is not installed, skip the file and tell the owner
in the step 5 report: the rule arrives once `luismc-delivery` is installed and
this skill runs again.

For a project target, write no copy: the delivery plugin injects the rule every
session. If the project already has `.claude/rules/clarifying-questions.md` and
its text, with line endings normalised and surrounding whitespace stripped,
equals the delivery plugin's file, delete it from the working tree and leave the deletion
uncommitted (the same way docs R10.6 removes an old `project-artifacts.md`). An
edited copy stays; the step 5 report names it as drift for the owner.

The rule tells Claude to gather every clarifying question it needs and ask
them all at once, in the questions interface, instead of guessing or asking a
few per turn. A local edit is drift, and the fix belongs in the delivery
plugin's source. No placeholders.

### `rules/delivery-timing.md` — overwrite unconditionally

`.claude/rules/delivery-timing.md` (project; user level only when the target is not a project). Plugin-owned like the two rule files above. Write it on every run, with
no question asked and no placeholders. It carries the ETA and train-timing rules (ETA =
real start + typical duration with the dependency named; the next train is joined
during CI and pushed at green; waits are gaps; trains leave when green at any
hour; agent ETAs are setup + work + checks). Every rule line in the three rule
files ends with `<!-- check: <DL id or Q id> -->` naming the DELIVERYSPEC id that
enforces it, or `<!-- advice -->`. `claude/plugins/delivery/tests/test_rule_tags.py` fails on an id the
spec does not define.

### `.delivery/config.json` — project target, add if missing, NEVER overwrite

Per-project settings for the `luismc-delivery` plugin. The file belongs to delivery: the template is
`templates/shared/.delivery/config.json` in `luismc-delivery`, and `delivery_ci_install.py` writes it (this skill only calls the installer, DL172). Write it to `<repo>/.delivery/config.json` only when
the file is absent. An existing file is the owner's. Leave it exactly as it is
(report keys the template has that it lacks, and change nothing), except
`caps`: raise a value that is lower than the template's, after the summary shows
`current → new` (see "All plugins" in `references/plugins.md`). Keys: `caps`
(`cloud`, `local`, `total`), `work_root`, `tz`, `train_label_re`,
`release_branch_re`, `brief_markers`, `min_question_chars`, `no_attribution`,
`measure_globs`, `watcher_interval_s`, `enforcement`, `watcher`, `runner_plan`,
`runners`. Every key declares its default in the delivery `config-schema.json`.
The template writes no work root, `tz` `Europe/Lisbon` and no attribution rule. Strip every key that starts
with `_` (the template's `_doc` and `_example_windows_monorepo`) when writing.

Ask once in step 1 whether to fill the project's values. For a Windows monorepo,
the documented example is `work_root` `C:\\Work`, `tz` `Europe/Lisbon`, `caps`
50/3/53 (cloud/local/total; an existing smaller cap is raised to 50/3/53 on the next run, which the owner can decline), and `no_attribution` `true`, which makes the
`commit-msg` hook that the delivery installer writes refuse `Co-Authored-By` and AI
attribution trailers (DL-74). Without the answer, write the neutral defaults.

Add `.delivery/*` and `!.delivery/config.json` to the project's `.gitignore` in the
same change (the ledger, suite times and watcher state are per machine; the
config is shared policy and is committed). Append each line only when it is
not there; create the file when absent. The
`config.json` itself is local too: it is ignored with the folder, so the
template is the shared record.

### Retire the user-level `no-tomorrow.mjs` Stop hook

The delivery plugin's Stop hook ports `~/.claude/hooks/no-tomorrow.mjs` (DL-31),
so once `luismc-delivery` is enabled the old hook only duplicates it. When
`~/.claude/hooks/no-tomorrow.mjs` exists, or `~/.claude/settings.json` or
`~/.claude/settings.local.json` holds a `hooks.Stop` entry whose command names
`no-tomorrow.mjs`, report it, and queue **only the settings entry** as a
**removal**, shown in the step 3 summary for confirmation. Remove that one hook
entry (and its `Stop` matcher group when it becomes empty), keep every other
hook, and leave the `.mjs` file in place for the owner to delete. Do nothing
when the plugin is not enabled in the target being applied.

### Memory-to-rule map (DELIVERYSPEC D7) — report only

After a lesson is enforced under a DL or Q id, its memory note is redundant. This
skill only reports; it never edits or deletes a memory file. Read the target
project's memory folder, `~/.claude/projects/<project>/memory/*.md` (`<project>` is
the repo path with separators replaced by `-`, e.g. `C--GitHub-my-app`),
and for each file name the DL/Q ids from DELIVERYSPEC section 1 and decision D8
whose rule it states, judging by the note's content against each rule's text (the
spec's "Source" column only says "owner lesson", never a note's name). Show a table
in the step 3 summary:

| Memory file | Enforced by (DL / Q ids) | Delete? |
|---|---|---|
| `no-auto-merge.md` | DL-05, DL-06 | yes, after the plugin release |
| `some-other-note.md` | none | no, keep |

A file maps only when every rule in it has an id; a partly covered note is listed
with the covered ids and marked "keep (partly covered)". The orchestrator deletes
the mapped files after the plugin release. Skip the table when the folder is
absent and say so.
