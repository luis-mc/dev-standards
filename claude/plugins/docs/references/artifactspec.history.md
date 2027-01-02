# History of artifactspec.md

The oldest change-log entries of [artifactspec.md](artifactspec.md), newest first. The release fold moves them here when the doc holds more than 20 (DOCSPEC R7.7). Do not edit by hand.

**1.28.0 — 2026-11-26.**

- R5.59: an open release with no `pr` or `release_waits_on` takes them from the delivery ledger and git, read-only.

**1.27.0 — 2026-11-26.**

- DS256: the Full Progress release timeline is a tree. A PR carries its releases, dashed arrows show a release waiting on a release, and a table lists them. Releases take `--pr`, `--release-start` and `--release-waits-on`; a dependent release is never live before what it waits on (R5.55 to R5.58).

**1.26.0 — 2026-11-22.**

- Numbered phase repeats (ci2, fix2); decisions-migrate fills empty option summaries; task-add warns, not refuses, for decisions asked before 2026-11-14.

**1.25.0 — 2026-11-20.**

- Added R5.53 and R5.54: the Where it stands cell of Full Progress section 1 is derived from the record and kept short; R5.37 also warns on a train label or #NN in a lede.

**1.24.0 — 2026-11-19.**

- A `--phase` list with no dates takes its day from the occurrence of its first time nearest now, so a release begun the evening before keeps its date (R5.52). A phase far ahead of a past one warns, and two refusals name the fix.

**1.23.0 — 2026-11-19.**

- Full Progress is published once after a burst of record changes: a settle window (`full_progress.settle_sec`, default 60) in `pending`, `mark-published` and the end-of-turn hook, and an unchanged copy is not asked for outside the hourly fail-safe (R9.13, R9.14).

**1.22.0 — 2026-11-19.**

- Adds R9.12 (the publish copy follows the record; render wording; the three-step publish order) and R6.15 (task-add warns when a task has no release to ride).

**1.21.0 — 2026-11-13.**

- R6.12, R6.13: in Full Progress every checklist group and every At a glance group starts closed, so the page opens as a list of headings with counts; feature artifacts keep their open rule (DL313).

**1.20.2 — 2026-11-07.**

- R5.46: a release with no Expected and no timed phases is headed `RELEASE-<n> · not scheduled`.

**1.20.1 — 2026-11-07.**

- R8.8: the stop state's temp file is removed when a write fails, stale ones are swept, and a write that cannot finish is skipped with a warning (AR60).
- R8.18, R9.8, R9.10: the hourly fail-safe applies only while work is open (a task is Running, Waiting or Needs you); a release change is still published at once (AR61, decision D20).
- R6.6 accepts `DD Mon HH:MM` and an empty Expected on To do and On hold rows. R9.11 names the refresh, publish and mark-published steps.

**1.20.0 — 2026-11-04.**

- `--release` takes the next number past the delivery ledger (read only), `--release N` sets or corrects a number and refuses one in use, `--phase` accepts a phase that crosses midnight, and the R5.45 check gives the exact `--release` command when the ledger shows the Item's number is the real one (R5.40, R5.42a, R5.45).

**1.19.3 — 2026-11-04.**

- `set-task-status` and `task-add --release` no longer refuse a release when only `--phase`, `--basis` or a status is given: Expected follows the end of the last phase (the date rolls past midnight). An explicit `--expected` that contradicts the phases is still refused, and the message names the right value.

**1.19.2 — 2026-11-04.**

- Full Progress shows a release by its stored number only: an Item that leads with another `RELEASE-<n>` loses that lead on the page and `check` reports it (R5.45). The release timeline thins its axis labels so they do not overlap (R5.42).

**1.19.1 — 2026-11-04.**

- R5.51: the CI runs section now matches the approved look. One Where chip (kind · host or OS), a Now chip with the latest real step, teal job bars, one row per job that opens to its steps, a one-line finished row, HH:MM for today, and the summary `N in progress · 20 latest · median · fallbacks · failed`.

**1.19.0 — 2026-11-04.**

- Full Progress draws a foldable CI runs section (R5.51, owner decision D48) from `.delivery/ci-runs.json`, in the publish copy only.

**1.18.3 — 2026-11-01.**

- R8.8 and R8.10: watch-only background commands do not arm the end-of-turn check, the check fires once per marker, and the marker is removed when a task is active or once the turn was let through after it was told.

**1.18.2 — 2026-11-01.**

- ARTIFACTSPEC section 8 now says three hooks are registered and marks the before-command hook retired (AR50); R8.16 keeps its ID and says the same.

**1.18.1 — 2026-11-01.**

- Full wording pass over the artifacts spec; requirements and IDs unchanged.

**1.18.0 — 2026-10-31.**

- Reader preamble (At a glance) added before section 0 and a light wording pass; every ID and numbered heading is unchanged.

**1.17.0 — 2026-10-31.**

- Section 7 lists the `promote-to-spec` command (DOCSPEC R4.10, R10.4).
- Section 7: `promote-to-spec` maps sections by heading, fills topics and merges into an existing spec (`--apply`, diff in the dry run).

**1.16.0 — 2026-10-31.**

- The record folder is a per-project setting, `record_dir` in `.claude/artifacts.json` (under `docs/`, default `docs/artifacts`, so projects that set nothing are unchanged), read by the script, the renderer paths and every hook; the new `move-record NEW_DIR [--yes]` command moves the folder without git and writes the setting (R4.37, R4.38).

**1.15.0 — 2026-10-30.**

- New `retire KEY [--yes]` removes a finished feature artifact (every task Live or Dropped) and its content, moving it to the manifest's `retired_features` list with its decisions archived in `retired/<key>.decisions.json`; its tasks keep their owner, Full Progress lists it in one collapsed line, a retired key is reused only with `feature-new --force`, and without `--yes` it is a dry run (R4.31 to R4.36).

**1.14.0 — 2026-10-26.**

- The At a glance group "Waiting or on hold" is now "Waiting for other work", and a Waiting or On hold task that waits on the owner moves to Needs you, set with the new optional `waits_on` field (`--waits-on owner|work` on `task-add` and `set-task-status`, default `work`, R5.34a); the rows of both groups read what they wait on first, then the item, then Expected, and the Needs you count, sentence and feature summary include the owner's waits.
- `set-task-status ID STATUS --started "DD Mon ~HH:MM"|HH:MM` sets when a task began, so the bar of a waiting or needs-you no-release task on the timeline starts there and not at "now"; a task that first moves to Running gets it automatically (R5.48). A ninth status, `Dropped`, closes a task folded into another or no longer wanted without claiming it shipped: not open, off the timeline, listed under `Live or built` as `dropped: folded into RELEASE-n`, with `--into ID` (required for a release) or `--reason TEXT` (R5.49, R6.1).
- Full Progress section 1 splits the feature artifacts into two collapsible folds, the page's own `status-fold` element: `Feature artifacts in progress (n)`, open by default, and `Complete feature artifacts (n)`, closed by default, each with the same sortable table or a one-line note when empty; `check` verifies the folds, their open state, counts and membership (R5.50).

**1.13.0 — 2026-10-18.**

- A release whose item already starts with its own `RELEASE-<n>` shows the number once in the timeline and the rows (R5.45), and `set-task-status --item TEXT` corrects a task's title, recorded in its History.

**1.12.0 — 2026-10-17.**

- R5.42b: the release timeline gains a second strip, Other work (no release), with one bar per open no-release task due today or tomorrow, on the same axis.

**1.11.0 — 2026-10-14.**

- Full Progress is published at least hourly and whenever a release task's status or phase changes: the end-of-turn hook blocks on both (R8.18, R9.8, R9.9), `pending --refresh` and `publish_hourly.py` drive the hourly publish (R9.10), `pending` records the publish copy's hash and write time and `mark-published` refuses a stale or edited copy (R9.11), and `check` and the hook flag open rows whose Expected time has passed (R6.14, R8.19).

**1.10.0 — 2026-10-13.**

- Each group of the At a glance block in section 0 (Needs you, Running now, Built, Waiting, Live) is a collapsible native `<details>` like the checklist groups (R6.13): chevron, label and a task count in the `<summary>`; Built and Live start closed, the others open, and an empty Needs you group stays open with its sentence.

**1.9.0 — 2026-10-13.**

- Every checklist group in Full Progress and in feature artifacts is a collapsible native `<details>` (R6.12): the heading sits in the `<summary>`, `Live or built` always starts closed (and says how many Built and Live rows it holds), every other group starts open, and the `Earlier` fold now sits inside `Live or built`.

**1.8.0 — 2026-10-12.**

- The plugin writes files and never git state: the record is written in `docs/artifacts/` of the working tree and left uncommitted, and the project commits and pushes it when it chooses. The plugin never runs `git commit`, `push`, `fetch`, `pull`, `reset`, `rebase`, `checkout`, `switch`, `stash`, `add` or `worktree add`/`remove`, nor a `gh` command that writes. The record worktree is retired and its old copy migrates once, by itself, when newer; `commit` and `push` are removed (they exit 1) and `migrate` is added; no hook or `pending` pushes. R4.13 to R4.17, R4.24 to R4.29, R7.6, R8.16 and R8.17 are rewritten or retired, keeping their IDs; D23 is new. The record format string stays `ARTIFACTSPEC 1.0.0`.

**1.7.0 — 2026-10-12.**

- Full Progress needs a publish only when what the owner sees changes (R9.6); a publish refused for claude.ai's daily limit is deferred until the reset with `mark-deferred`, and the end-of-turn hook stops blocking until then (R9.7); a task that ships nothing can say so with `--no-release REASON` and be Running without a release (R5.47a).

**1.6.1 — 2026-10-11.**

- The release timeline puts every release due within 24 hours on its time axis, across midnight, so a release expected just after midnight keeps its phase bars (R5.42, R5.42a).

**1.6.0 — 2026-10-11.**

- Releases are numbered `RELEASE-<n>` (`--release` gives the next number, `--rides` accepts the name, older `"release": true` rows are numbered by the migration, R5.45); Full Progress groups its checklist by release, then `Not in a release yet`, and Live or Built rows show the release they rode (R5.46); every Running or Built task rides a release (R5.47); tiles read `tasks live` (R5.8a); the release timeline is never scaled up (R5.43).

**1.5.0 — 2026-10-11.**

- Release tasks (`--release`, `--phase`, `--risk`, `--rides`; Expected is the end of the last phase) with a release timeline in Full Progress section 0, and a State column in the feature table (R5.40 to R5.44).

**1.4.1 — 2026-10-11.**

- R5.31: the publish copy's Copy link always targets the feature file in the record worktree, so a session checkout on another branch no longer hands out a stale page.

**1.4.0 — 2026-10-11.**

- Section 0 of every artifact gets a generated At a glance block (R5.33 to R5.35): Needs you, Running now, Built not released, Waiting for other work, and Live in the last 24 hours, one task per line. The lede becomes an optional short note (R5.3, R5.7), a lede over 300 characters is a warning (R5.37), and Full Progress section 1 shows a generated summary for a feature with an empty lede (R5.36).
- Full Progress section 1 becomes a table `Feature artifact | Last updated | Tasks | Where it stands` (R5.6): the new column shows the time each feature page last changed (its stamp, kept in the manifest entry as `updated`, R4.30), and the rows start newest first. The two headers `Feature artifact` and `Last updated` are buttons that sort the rows on the page and reverse on a second click, with an arrow and `aria-sort` (R5.39); the template's script does it and stores nothing. Each feature page shows `Full Progress published: DD Mon HH:MM (<label>)` right under its stamp, linking to Full Progress's URL (R5.38), from the new manifest field `published_at` that `mark-published` sets; recording a publish redraws the feature pages keeping their stamp, so Full Progress does not change and `pending` has nothing to list again. A command that renders features and Full Progress draws the features first (R7.5).
- Writing commands commit the record but no longer push it; the record is pushed once, at the end of the turn, by `pending`, by a new `push` command and by a new before-command hook ahead of `gh pr create`, `gh pr ready` and `gh pr merge` (R4.28, R4.29, R7.6, R8.16, R8.17). This stops one secret-scan run per record commit.

**1.3.1 — 2026-10-11.**

- Every writing command also renders each page whose file differs from a fresh render (R7.5), so a plugin upgrade that changes the templates or the stylesheet brings every page up to date at the next status change instead of leaving the untouched pages in the older look until someone runs `render`.
- The publish copy of Full Progress names each feature as text with a Copy link button for its file:/// address, because a page on claude.ai cannot open a file: link; its checklist rows carry no link.

Version 1.0.0 recorded the work given to agents but not the session's own, and
left built-but-unreleased work marked Done (finished-sounding), so the full-progress artifact said
nothing was running while much was. 1.1.0 adds:

- the activity rule: every activity is a task, a task is Running while any work
  for it runs, Built means finished but not released (R3.2 to R3.5);
- the status `Done` is renamed `Built`: finished, not merged or released yet;
  `Live` is released, so no status reads as finished while something is left
  (R6.1, R6.9);
- the rule reaches every project, always current: the session-start hook
  delivers it as context, `init` no longer copies it, and `check` notes a stale
  copy (R8.9, R10.2, R10.4, R10.5);
- an end-of-turn check that background work has a Running task (R8.8, R8.10).
- decisions: a feature artifact records every option the owner was offered and
  the one chosen in `decisions.json`, drawn as a Decisions section (§5.4,
  R5.14 to R5.26);
- a publish budget: claude.ai allows 200 artifact publishes per account per
  day and every republish counts, so only Full Progress is published, once at
  the end of each turn (R3.1, R9.1); a feature artifact is a standalone HTML
  file in the repository that opens by double-click and is never published
  (R5.27 to R5.29, R9.5), and Full Progress links to the feature files as
  local files (§5.5);
- only `Live` rows fold into `Earlier`, so unreleased `Built` work is never
  hidden (R6.3); and only background agents arm the end-of-turn check (R8.8);
- a writing command refuses a change that adds a finding, not a record that
  already has some, so a record migrating from 1.0.0 is repaired one edit at a
  time (R7.1, R7.1a; plugin 1.1.1, with no change to the requirements' meaning
  for a valid record).

The record format is unchanged: `spec` in the manifest and the registry stays
`"ARTIFACTSPEC 1.0.0"`, so a 1.0.0 record is valid under 1.1.0.
