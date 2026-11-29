# claude-setup: all plugins and the transcript-folds pieces

Part of the `claude-setup` skill. Read it in step 2, on every run, after `references/settings.md`.

### All plugins — project target, every run

**Which plugins.** Read `.claude-plugin/marketplace.json` at the marketplace
root and take every name in `plugins[]`, so a plugin added later is not
forgotten. If the file cannot be read, use the six names in the table in
`references/settings.md`
and say so in the report. Today that is `luismc-agents`, `luismc-audits`,
`luismc-delivery`, `luismc-docs`, `luismc-project-setup` and
`luismc-transcript-folds`. `luismc-docs` also holds what `luismc-artifacts` and
`luismc-specs` once did (DS219). When the project's settings still enable either
old name, remove that key and say so in the report. Scope is the project: everything
is turned on in the target's `.claude/settings.json`, not at user level. That
includes `luismc-transcript-folds`. Only its two chords stay at user level (next
section).

**Marketplace name.** Looked up in this order:

1. The suffix after `@` of the entry whose key starts with
   `luismc-project-setup@` in the `enabledPlugins` of the user's
   `~/.claude/settings.json`. This skill is part of that plugin, so the entry is
   how the owner registered the marketplace on this machine.
2. Only when there is no such entry, the `name` in the marketplace file this
   plugin was installed from.
3. If neither can be read, ask the owner for the marketplace name.

**Marketplace entry.** When the project's `.claude/settings.json` has no
`extraKnownMarketplaces.<marketplace>` key, add it as
`{"source": <source>}`. Read `<source>` at run time, in this order (D353):

1. The `source` object of the `<marketplace>` entry in
   `~/.claude/plugins/known_marketplaces.json`, the installed marketplace
   entry on this machine.
2. Only when that file has no such entry, the source that
   `claude plugin marketplace list` prints for `<marketplace>`.
3. Only when neither can be read, the documented fallback:
   `{"source": "github", "repo": "luis-mc/dev-standards"}`. Say in the step 5
   report that the fallback was used.

Never overwrite an existing entry. Leave the user-level entry as it is. A machine
that does not know the marketplace yet still needs
`claude plugin marketplace add <repo>` once, with the `repo` of that source.

**Install.** For each plugin that is not installed on the machine (check with
`claude plugin list`), the change plan lists the command
`claude plugin install <name>@<marketplace> --scope project`. Only after the owner confirms it in
the step 3 summary, run it for each missing plugin. If the owner declines, turn
the plugins on only and print the commands for the owner to run. When a command
fails, report it and go on with the rest. Afterwards tell the owner to run
`/reload-plugins` (or restart) so the plugins load. The skill never touches git.

**Configure each plugin that needs a first-run setup.** Plan these in the
change plan, show them in step 3, and run them only after the owner confirms.
Each skips when the plugin is not installed yet; print the command instead.

- **Time zone data (R13.73).** When `.delivery/config.json` has a `tz` and
  `python -c "import zoneinfo; zoneinfo.ZoneInfo('<tz>')"` fails (Windows Python
  has no time zone data), plan `python -m pip install --user tzdata`. This is a
  checked step: run it only after the owner confirms it in step 3, like the
  plugin installs, then run the same `zoneinfo` check again and report the
  result. When the check still fails, say so and print the command for the owner.
  Skip it when the zone loads, or when the owner declines.
- **luismc-docs.** In a repo without `docs/docs.json`, run the docs plugin's
  `docs_setup.py init --apply` (it is under `scripts/` in the installed docs
  plugin). In a repo that already has docs, run `docs_setup.py migrate` without
  `--apply` and show its dry-run plan in the summary. Never apply `migrate`
  without the owner saying so.
- **luismc-docs record (once `luismc-artifacts`).** When `.claude/artifacts.json` is absent, create it with
  `{"record_dir": "docs/project"}`. When `docs/docs.json` exists it names the
  same `record_dir` (DOCSPEC R2.4: both files name the same folder). Do not
  change an existing `.claude/artifacts.json`; if its `record_dir` differs from
  `docs/docs.json`, report it.
- **luismc-delivery.** Write `.delivery/config.json` when absent by running
  `python3 <luismc-delivery>/scripts/delivery_ci_install.py install --only config,settings --root .`
  (the template is `templates/shared/.delivery/config.json` in `luismc-delivery`; DL172) (caps cloud 50, local 3, total 53,
  and `watcher.ci_workflows` `["ci.yml"]`), as in the `.delivery/config.json`
  section in `references/rules-and-delivery.md`. When the file is present, leave every key alone except `caps`:
  when an old `caps` value is lower than the template's (for example `total` 5),
  raise it and show `caps.<key>: current → new` in the step 3 summary. Never
  lower a cap.

### The transcript-folds pieces — project plugin, user-level chords

`luismc-transcript-folds` folds long diffs and finished shell commands in the
transcript into one line each, with a band above the prompt and two toggle
chords. It is turned on in the project's `.claude/settings.json`
`enabledPlugins` like the other five plugins (see "All plugins") and installed
with `--scope project`. Its two chords stay in `~/.claude/keybindings.json`,
because keybindings have no project scope. On **every run, whatever target was
picked**, the change plan includes the chords. They land outside the repo and
appear in the step 3 confirmation. If the owner declines them there, skip them
and report them as skipped.

**`~/.claude/keybindings.json` — merge `assets/keybindings.json`.** The asset
holds the `Global` context with two chords:

| Chord | Action | Does |
|---|---|---|
| `ctrl+x d` | `theme:toggleSyntaxHighlighting` | toggles folded diffs |
| `ctrl+x f` | `theme:editCustom` | toggles folded commands |

Both actions are handled by the engine only inside the `/theme` dialog,
so outside it the chords reach the plugin's buttons. Merge rules:

- If the file is absent, create it from the asset.
- Otherwise find the `Global` context block in `bindings` (add one when there is
  none) and merge per chord. A chord that is absent is added. A chord already
  bound to the same action is already there, so there is nothing to write. A
  chord bound to **another action** is a **conflict**: queue it with the current
  and wanted action and let the owner choose in step 3 whether to replace that
  one binding.
- Never change or remove any other binding, in `Global` or in any other context,
  and never reorder. Keep unknown top-level keys (`$schema` and anything else).
- The file must parse as JSON after the write. Report a merge that cannot be
  written safely, for example a file that does not parse now, and leave the file
  untouched. Never overwrite it.

The plugin itself is installed with `claude plugin install
luismc-transcript-folds@<marketplace> --scope project`, like the other plugins
(see "All plugins"). The entry and the chords take effect after
`/reload-plugins` or a restart.
