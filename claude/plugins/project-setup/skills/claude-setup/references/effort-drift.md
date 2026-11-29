# claude-setup: the alias-drift warning and model profiles

Part of the `claude-setup` skill. Read it when you plan or explain `hooks/effort_drift.py`, or edit a skill's `model:` or `effort:`.

## The alias-drift warning

Per-model effort is saved under the model's canonical ID. The `opus` and
`sonnet` aliases move to new IDs over time. The new model then has no saved
effort and runs at its default without any notice. `hooks/effort_drift.py` is a
`SessionStart` hook that warns about this.

**What it reads.** Claude Code passes a SessionStart hook a JSON object on
stdin with `source` and, optionally, `model`, the active model identifier
(documented at https://code.claude.com/docs/en/hooks, "SessionStart input").
The field can be missing, for example after `/clear`. The docs also say there
is no `$CLAUDE_MODEL` variable and that `$ANTHROPIC_MODEL` does not follow
`/model`, so `model` from stdin is the only reliable source of the session's
model.

**What it checks.** It checks the model when its ID names Opus or Sonnet, the
two models this skill saves an effort for. Other models never warn. The hook
looks for `modelSettings.<ID>.effortLevel` in `~/.claude/settings.json`, the
project's `.claude/settings.json` and `.claude/settings.local.json`. An entry in
any of them counts. A `[1m]`-style suffix is ignored.

**Fallback.** When `model` is absent, it checks the IDs in the
`ANTHROPIC_DEFAULT_OPUS_MODEL` and `ANTHROPIC_DEFAULT_SONNET_MODEL` variables,
when they are set. With no `model` and no variables, there is nothing to
compare, and the hook stays silent.

**What it cannot detect.** A model switched with `/model` after the session
started (it runs at session start only). An alias that moved when none of the
inputs above carry the new ID. An effort overridden by
`CLAUDE_CODE_EFFORT_LEVEL`, `--effort` or `/effort`: it only tests that an
entry exists, not that it applies. A saved entry that holds a value the user
no longer wants.

**Output.** It prints a `systemMessage` JSON object, which Claude Code shows
to the user, and exits 0. Plain stdout would go to Claude's context instead,
which is not wanted here. It never blocks, and it swallows its own errors. The
message tells the user to re-run `/luismc-project-setup:claude-setup`.

**Disable.** Set `CLAUDE_SETUP_EFFORT_DRIFT` to `off` in the settings `env`
block or the shell, or delete the `SessionStart` entry that runs it. Deleting
only the entry does not last: the next run of this skill adds it back. To keep
it off, set the variable.

## Per-skill model profiles

`assets/model-profiles.json` is the single source of truth for which model and
effort each skill in this marketplace runs at. It has four groups: `judgment`
(Opus, medium: specs, audits, stack setup, auth, writing a feature artifact),
`mechanical` (Sonnet, medium: the other artifacts skills), `haiku` (Haiku, medium:
spec-check, project-artifact-check, task-add, task-status-update, docs-index,
docs-note, docs-check) and `setup` (Sonnet, medium: this skill). Every profile is medium, the
owner's default for both models. Every skill's `model:` and `effort:`
frontmatter must match its group. This skill's own frontmatter does.
`claude/plugins/project-setup/tests/test_model_profiles.py` enforces that, so change the JSON first and the
skill files after. The file is not copied to a target, and nothing here applies
it to a user's settings.
