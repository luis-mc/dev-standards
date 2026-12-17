---
id: transcript-folds
title: Transcript folds
apps: [luismc-transcript-folds, luismc-project-setup]
topics: [transcripts]
status: live
version: 0.4.3
owner: agents
type: reference
code:
  - claude/plugins/transcript-folds/**
  - claude/plugins/project-setup/skills/claude-setup/assets/keybindings.json
  - claude/plugins/project-setup/tests/test_model_profiles.py
last_verified: 2026-12-17
artifact: feature-transcript-folds.html
---
# Transcript folds

## 1. In one paragraph

`luismc-transcript-folds` draws each long diff, and each finished shell command as one line in the Claude Code transcript. Long diffs from Edit, Write, NotebookEdit and Bash no longer push the conversation off screen. Two chords and two slash commands show or hide the detail. A line above the prompt shows the switches and the changes made in this session.

## 2. Why

Long diffs and command output fill the terminal. The person wants to see the conversation, with the detail one keystroke away.

Goals: one line per long diff (an icon, the file and line, lines added and removed); one line per finished command (the command cut to fit, then its line count, its error, or the files it changed); nothing that depends on a keyboard shortcut alone.

Non-goals: changing what Claude does, writing files, or running commands. The plugin is a display mod only.

**Why its own plugin.** A change to how the transcript is drawn runs inside Claude Code as a mod. A mod runs only from an enabled plugin. As part of the standard setup, `claude-setup` enables the plugin in the project's `.claude/settings.json` and installs it with `--scope project`, like the other plugins. It writes the two chords to `~/.claude/keybindings.json`, because keybindings have no project scope.

**Written from scratch.** The idea comes from a third-party plugin. The plugin uses none of its code, names or layout (see [decision 0016](../../architecture/decisions/0016-build-transcript-folds-from-scratch.md)).

## 3. How it works

```mermaid
flowchart LR
  call[Edit, Write, Bash result] --> chg[changeOf: counts and files]
  chg --> thr{over foldAbove and switch on?}
  thr -- yes --> line[One dim line]
  thr -- no --> full[Engine draws it whole]
  chg --> tally[Session tally]
  tally --> band[Band above the prompt]
  keys[ctrl+x d, ctrl+x f, slash commands] --> sw[Switches]
  sw --> thr
```

- **Folded diffs.** A change over `foldAbove` changed lines (default 5) draws one dim line: marker, relative path, first changed line, `+added −removed`. A new file reads `new <path> (+n)`. A notebook names its cell. Errored results, small changes and review dialogs are never folded.
- **Folded commands.** A finished Bash or PowerShell call draws one row with the command cut to fit and its outcome: `n lines`, `no output`, or the first line of the error. A command that edited files adds `n files (+a −r)`. Running and interrupted calls are not folded.
- **Compact mode.** The counts go on the Edit or Write row itself and the line under it is dropped.
- **Band.** One dim line above the prompt holds two buttons and the tally, for example `Diffs folded (ctrl+x d) · Commands folded (ctrl+x f) · 7 files +120 −34 this session`.
- **No hook folding.** Hook feedback such as `Stop says: ...` is not folded. The engine draws those rows with no render component and no marker, so no plugin hook ever sees them (checked in a live session with `/fold-hooks diag`, 26 Nov 2026). The delivery plugin shortens its own Stop message at the source instead.
- **Chords.** `ctrl+x d` flips diffs (action `theme:toggleSyntaxHighlighting`). `ctrl+x f` flips commands (action `theme:editCustom`). The engine handles both actions only inside the `/theme` dialog, so outside it the chords reach the plugin and do not clash with other bindings.
- **Slash commands.** `/fold-diffs` and `/fold-commands` flip the same switches and answer in one line.

Settings under `/config`:

| Key | Default | Meaning |
|---|---|---|
| `foldAbove` | 5 | A diff with this many changed lines or fewer is drawn whole; 0 folds every diff |
| `marker` | `»` | Starts every folded diff line; empty for none |
| `compactCounts` | false | Compact mode |

## 4. Screens and states

Both switches start folded in every session. A toggle lasts for that session only, so a stray chord never carries over (owner, 16 October 2026). With a switch off, the engine draws as usual. Runs of edits that it groups into one row are drawn expanded, so every diff shows. The band steps aside while a survey is shown.

## 5. Functional requirements

**R5.1** — A change over `foldAbove` changed lines folds to one line; a change at exactly the threshold does not. With `foldAbove` 0, every diff that changes something folds and an empty change never does.

**R5.2** — Line counts come from the patch: several hunks add up, the first changed line is the first hunk's start, CRLF and a missing final newline are handled, and a new file counts all its lines.

**R5.3** — A notebook edit counts added, changed and removed cells and names the cell.

**R5.4** — A shell outcome is the number of output lines, `no output`, or the first line of the error; stderr-only output counts its own lines; an error with only an exit code still has an outcome.

**R5.5** — Text is cut to the display width, counting wide characters and emoji as two cells, and an ellipsis marks a cut, down to tiny widths.

**R5.6** — The session tally adds each file once and adds its lines every time.

**R5.7** — `/fold-diffs` and `/fold-commands` flip their switch and say the new state.

**R5.8** — Retired (DS281). Hook messages are not folded; the engine gives the plugin no row to fold.

**R5.9** — Retired (DS281), with R5.8.

**R5.10** — Retired (DS281), with R5.8. `/fold-hooks` no longer exists.

## 6. Non-functional requirements

**R6.1** — The plugin writes no files and runs no commands.

**R6.2** — The logic in `hooks/fold/` imports only sibling `.ts` files: no engine import, no JSX, no Node API. The plugin needs no npm package.

**R6.3** — The two chords differ from those other plugins borrow, so all can be installed together.

## 7. Design

```mermaid
flowchart TB
  tsx[transcript_folds.tsx: hooks only] --> fold[hooks/fold/*.ts: pure logic]
  tsx --> state[(session state atoms)]
  cfg[userConfig] --> tsx
  setup[claude-setup] --> kb[~/.claude/keybindings.json]
  setup --> en[project enabledPlugins]
```

`transcript_folds.tsx` is glue. Each decision is a call into `hooks/fold/`, split by concern (`change`, `lines`, `shell`, `summary`, `tally`, `width`, `options`). Session state holds the two switches, the tally, the project root, and the counts and outcome of each finished call by `tool_use_id`. `claude-setup` merges the two chords into the `Global` context of the user's keybindings. A chord bound to another action is a conflict the owner decides. It never changes another binding.

## 8. Failure modes

| Situation | Behaviour | Why |
|---|---|---|
| Edit data unavailable on a Bash result, no file listed | No change, no fold | Show the engine's output rather than guess |
| Edit data unavailable but some files listed (partial) | The listed files are counted and fold (TF9) | The engine still draws those files' diffs |
| A call was interrupted | Never folded | The detail matters most then |
| A call errored | Folded to its first error line (R5.4) | The row keeps the error text in view |
| A chord is already bound to another action | `claude-setup` reports a conflict | Never overwrite a binding |
| The plugin is not enabled | The chords do nothing | A mod runs only from an enabled plugin |

## 9. How it is proven

| Requirement | Test |
|---|---|
| R5.1 | `foldedFileChange`, `threshold` cases in `claude/plugins/transcript-folds/tests/change.test.ts` |
| R5.2 | `claude/plugins/transcript-folds/tests/lines.test.ts` |
| R5.3 | `claude/plugins/transcript-folds/tests/change.test.ts` and `claude/plugins/transcript-folds/tests/lines.test.ts` |
| R5.4 | `claude/plugins/transcript-folds/tests/shell.test.ts` |
| R5.5 | `claude/plugins/transcript-folds/tests/width.test.ts` |
| R5.6 | `claude/plugins/transcript-folds/tests/tally.test.ts` |
| R6.2 | `claude/plugins/transcript-folds/tests/purity.test.ts` |
| R6.3 | `claude/plugins/project-setup/tests/test_model_profiles.py`, check K1 (the keybindings asset holds the two chords and their actions, and the plugin source names the same actions) |

Run the Node suites with `node --test --experimental-strip-types claude/plugins/transcript-folds/tests/*.test.ts`. R5.7 and R6.1 have no automated test; R5.7 was checked in a smoke run of the plugin in Claude Code.

## 10. Decisions

| ID | Question | Chosen | Date |
|---|---|---|---|
| [0016](../../architecture/decisions/0016-build-transcript-folds-from-scratch.md) | Adopt the third-party plugin or build our own? | Build our own | 2026-10-13 |
| [0017](../../architecture/decisions/0017-test-the-fold-logic-with-the-node-runner.md) | How are the plugin's hooks tested? | Pure logic under `node:test` | 2026-10-13 |
| [0018](../../architecture/decisions/0018-marketplace-is-named-dev-standards.md) | Which marketplace name do installs use? | `dev-standards` | 2026-10-13 |
| page D4 | What is the plugin called? | `luismc-transcript-folds` | 2026-10-13 |
| page D5 | Which chords? | `ctrl+x d`, `ctrl+x f` | 2026-10-13 |
| page D7 | How does `claude-setup` offer it? | Standard, user target | 2026-10-13 |
| page D8 | What state does a session start in? | Diffs folded, commands folded; never remembered | 2026-10-16 |
| DS268 | Which component draws a hook message? | None is named; match the text of `UserMessage` and `InfoNotice` rows | 2026-11-26 |
| DS281 | Can the plugin fold hook messages? | No: a live `/fold-hooks diag` showed the engine draws them with no component. The switch is removed; delivery shortens its Stop message at the source | 2026-11-26 |
| DS268 | Which action for the third chord? | `settings:sortByTokens`; no third `theme:` action exists | 2026-11-26 |

## 11. Not built yet

None.

## 12. Code map

Source: `claude/plugins/transcript-folds/`

| Path | Holds |
|---|---|
| `hooks/transcript_folds.tsx` | The hooks, the band, the slash commands |
| `hooks/fold/*.ts` | The pure logic |
| `types/state.d.ts` | The session state contract |
| `tests/*.test.ts` | The Node suites |
| `.claude-plugin/plugin.json` | Name, version and the four settings |

Also `claude/plugins/project-setup/skills/claude-setup/assets/keybindings.json` (the chords `claude-setup` merges).

## Versions

Written by the release fold. Do not edit by hand.

| Version | Date | Release | What changed | Tasks |
|---|---|---|---|---|
| 0.4.3 | 2026-12-17 | RELEASE-258 | A Bash or PowerShell result whose edit data is marked unavailable but still lists files now folds: the engine draws those files, so the module counts them. Only skipped data, or unavailable data with no file, is left to the engine. | TF9 |
| 0.4.2 | 2026-11-29 | RELEASE-214 | The plugin has a README and its manifest states the licence, homepage, repository and keywords. | DS325 |
| 0.4.1 | 2026-11-27 | RELEASE-211 | Test paths only: the tests that lived in tools/ now sit in their plugin's tests/ folder (DS307). No requirement changes. | DS307 |
| 0.4.0 | 2026-11-26 | RELEASE-204 | Remove the hooks fold (switch, band button, /fold-hooks, foldHooksAbove): the engine gives no component for hook rows. R5.8 to R5.10 retired. Changes claude/plugins/transcript-folds/.claude-plugin/plugin.json. | DS281 |
| 0.3.0 | 2026-11-26 | RELEASE-197 | Third fold: long hook messages draw as one dim line (event, first sentence, word count). Adds R5.8 to R5.10, the Hooks band button (ctrl+x h), /fold-hooks with a diag mode, and the foldHooksAbove setting. | DS268 |
| 0.2.1 | 2026-11-04 | RELEASE-42 | Errored shell calls fold to their first error line (failure table); the documented test command runs on Node 22. | TF6 |
| 0.2.0 | 2026-11-01 | RELEASE-28 | claude-setup now turns on transcript-folds in the project's enabledPlugins and installs it with --scope project. Only the two chords stay in ~/.claude/keybindings.json. | SO4 |
| 0.1.1 | 2026-11-01 | RELEASE-22 | Wording pass; requirements and IDs unchanged. | DS143 |
