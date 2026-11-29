# claude-setup: settings.json

Part of the `claude-setup` skill. Read it in step 2, for each target, before you plan `settings.json`.

### `settings.json` — add whole if absent, field-level if present

If the file does not exist, copy the template as-is. For a user target, drop
the template's `enabledPlugins` and `permissions` blocks first (only a project target enables the
plugins and the PR allow rules). For a project target also drop the template's `hooks.Stop` entry: the
questions Stop hook is user level only. Then add the user-level pieces described in "The transcript-folds
pieces".

If it exists, queue only the keys that are **missing**. Never change a key that
already has a value. An existing entry may have been tuned on purpose, and
retuning someone's harness silently is the failure this step exists to avoid.
The keys, and what each is for:

| Key | Value | Why |
|---|---|---|
| `statusLine` | see path note below | points at the script from step 2 |
| `env.CLAUDE_CODE_AUTO_COMPACT_WINDOW` | `"350000"` | compacts early, so a request never re-reads a huge context (see "Token cost") |
| `outputStyle` | `"Caveman"` | terse replies, same technical content |
| `model` | `"sonnet"` | main loop runs on Sonnet; Opus by `/model` for planning only |
| `env.CLAUDE_CODE_SUBAGENT_MODEL` | `"sonnet"` | subagents write code on Sonnet |
| `modelSettings.<Opus ID>.effortLevel` | the step 1 answer, `"medium"` or `"high"` | the main loop's effort |
| `modelSettings.<Sonnet ID>.effortLevel` | the step 1 answer, `"medium"` or `"high"` | the Sonnet effort for the session itself (subagents: see the rule file in `references/rules-and-delivery.md`) |
| `effortLevel` | `"medium"` | the effort for sessions whose model has no `modelSettings` entry, such as cloud agents, which run Opus; the per-model entries beat it |
| `hooks.SessionStart` | the drift-hook entry, see path note below | runs `hooks/effort_drift.py` at session start |
| `hooks.Stop` | the questions-hook entry (user target only), see "The questions Stop hook" | runs `hooks/questions_stop.py` when Claude stops |
| `permissions.allow` | `Bash(gh pr create:*)`, `Bash(gh pr ready:*)`, `Bash(gh pr edit:*)`; project target only; add each one that is missing, keep every other entry, never add `gh pr merge` | the PR exception of DL-73: agents may open, ready and edit pull requests on the owner's repositories; auto mode otherwise refuses `gh pr create`; merging stays the owner's |
| `enabledPlugins."<plugin>@<marketplace>"` for each of the 6 plugins: `luismc-agents`, `luismc-audits`, `luismc-delivery`, `luismc-docs`, `luismc-project-setup`, `luismc-transcript-folds` | `true`, project target only (transcript-folds included); marketplace as found in `references/plugins.md`; the plugin list is read from `.claude-plugin/marketplace.json` (see "All plugins" in `references/plugins.md`) | turns on every plugin of the marketplace for the project (artifacts: ARTIFACTSPEC R10.1; delivery: DELIVERYSPEC D2, it supplies the hooks that enforce the rule tags) |
| `extraKnownMarketplaces.<marketplace>` | `{"source": <the marketplace source>}`, read at run time (see "Marketplace entry" in `references/plugins.md`), project target only, only when the key is missing; use the marketplace name and source found in `references/plugins.md` | lets the project's `claude plugin install --scope project` find the marketplace (see "Marketplace entry" in `references/plugins.md`) |

**The effort keys are written from the user's answer, not queued as missing.**
They are an explicit choice made this run. Write them into every target that
gets the model split (the same targets as `model` and
`CLAUDE_CODE_SUBAGENT_MODEL`), even when a different value already exists.
Tuning keys do not work this way. Show the existing value in the summary as
`current → chosen`. When it already equals the answer, there is nothing to
write. Merge into an existing `modelSettings` object and never drop its other
entries.

Key the entries by the model's **canonical ID**, not the alias. The docs do not
document alias keys such as `"opus"` for this setting. Use the IDs that the
`opus` and `sonnet` aliases resolve to at the time of the run (today
`claude-opus-5-5` and `claude-sonnet-5-5`). Take them from the running session's
model information or `/model`, not from memory. Consequence: when an alias later
moves to a new model, the old entry stops applying and the new model falls back
to its default effort. Re-running the skill adds the entry for the new ID.

If `CLAUDE_CODE_EFFORT_LEVEL` is set in the target's `env` block or in the shell
environment, it overrides both answers for every model. Queue it as a
**conflict**, like the model keys: show where it is set and its value, and let
the user choose in step 3 to remove it (from the `env` block; for the shell
environment, tell them where to unset it) or keep it.

**`model` and `env.CLAUDE_CODE_SUBAGENT_MODEL` are the exception to "never
change an existing value"** — they are policy, not tuning. If one already holds
a conforming value, leave it. Any Sonnet alias or ID (`sonnet`, `sonnet[1m]`,
`claude-sonnet-…`) satisfies `model` and the subagent key. If one holds a
non-conforming value (e.g. `model: "opus"` or `opus[1m]`), queue it as a **conflict**: show
the current and policy values and let the user choose per key in step 3 whether
to replace it. Never replace silently, never skip silently.

**`hooks` merges, it does not queue per key.** Add the template's
`SessionStart` entry when no hook with the identical `command` string is
already registered under `hooks.SessionStart`; if one is, there is nothing to
write. Keep every other event and every other `SessionStart` hook exactly as it
is, and never remove or reorder a hook. Create `hooks` and `hooks.SessionStart`
when they are absent.

**`enabledPlugins` merges, and writes one entry per plugin.** See "All plugins"
in `references/plugins.md` for the plugin list, the marketplace name, the install step and the full
configuration. For a project target, add `"<plugin>@<marketplace>": true` for
every plugin to `enabledPlugins` in the project's `.claude/settings.json`. The
settings template carries the placeholder `{{MARKETPLACE}}` in those keys; it
never reaches a target. Create `enabledPlugins` when it is absent. When a key
for the plugin is already there, with `true` or `false`, leave it exactly as it
is: a `false` is the owner's decision. When the project already names the plugin
under a different marketplace than the one found, queue it as a **conflict**
(the entry would enable nothing on this machine) and let the owner choose in
step 3. Keep every other entry, and never remove or reorder one. A user target
gets no plugin entry.

**The `statusLine` command differs per target and the template only carries the
project form.** Rewrite it for a user-level install:

```
project → bash "$CLAUDE_PROJECT_DIR/.claude/statusline.sh"
user    → bash "$HOME/.claude/statusline.sh"
```

`$CLAUDE_PROJECT_DIR` is set only for a project-scoped config. The project form
in `~/.claude/settings.json` gives a statusline that prints nothing, with no
error, in any directory that Claude does not treat as a project root.

**The drift hook's `command` differs per target the same way.** The template
carries the project form; rewrite both occurrences of the path for a user-level
install:

```
project → if command -v python3 2>/dev/null | grep -qv WindowsApps; then python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/effort_drift.py"; else python "$CLAUDE_PROJECT_DIR/.claude/hooks/effort_drift.py"; fi
user    → if command -v python3 2>/dev/null | grep -qv WindowsApps; then python3 "$HOME/.claude/hooks/effort_drift.py"; else python "$HOME/.claude/hooks/effort_drift.py"; fi
```

The `else python` fallback is for machines where `python3` is missing or is only
a stub (common on Windows). The identical-command check above compares the
rewritten string for the target. A hook that still has the old `python3 X || python X` form is
stale: replace it, because `||` runs the hook twice when it exits 2 and the block is lost.
