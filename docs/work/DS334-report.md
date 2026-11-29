# DS334 report: the watcher runs the release fold

## Applied

### 1. D362: the watcher runs the release fold (commit 15bda17)

- `scripts/delivery_config.py`: new `release_fold(cfg)`. It reads three keys under `watcher`: `release_fold` (boolean, default false, only `true` turns it on), `release_fold_commands` (list of strings) and `release_fold_config` (the `--config` path of the default command).
- `scripts/delivery_watch.py`: new `release_fold(train)`. `maybe_merge` calls it right after the merge, before the DP6 cleanup and smoke steps. It never changes what follows: a fold failure does not stop `after_merge` or `push_next`.
  - It clones this repository into a temporary folder (`--shared`, under `work_root` when set). It sets the clone's `origin` to the real remote and copies `core.hooksPath`. It checks out the default branch, under the default branch's own name, at the merge commit (from `gh pr view --json mergeCommit`, else the fetched head).
  - Why a clone and not a `git worktree`: a worktree cannot check out `main` while another worktree has it, and a detached worktree makes the commit hook's guard (`change_notes.py check --staged`) see no branch, so it would refuse the fold commit. In the clone the branch is `main`, so the guard sees "the fold commit on the default branch". The session's working tree is never touched.
  - It runs the fold commands (default `python3 scripts/delivery/change_notes.py fold [--config X]` when that file exists; `{release}` and `{pr}` are filled in). No change means no commit (`fold.state` `none`). Else it commits `Release RELEASE-n: fold change notes` and runs `git push origin HEAD:refs/heads/<default>`, never forced.
  - If the push is refused, it fetches, checks out the new head, folds once more and pushes again. A second refusal stops. A failed command, commit or push pushes nothing and records `fold.state` `pending` with a detail. The ledger events are `fold.pushed`, `fold.none`, `fold.pending` and `fold.retry`.
  - A dry run prints one line and does nothing.
- `scripts/hook_stop.py`: new `check_fold`. A train row with `fold.state` `pending` gives one `DL-133` warning line per session (the same `first_warning` path as the DL-03 manual line). It never blocks. `checks_off` may list `DL-133`.
- `references/deliveryspec.md`: new row DL-133 (next free ID) with its Today cell (`Y`) and its test. Counts line updated: 116 rows, 97 live (92 DL), 81 Y. The ledger schema in section 2 gets `trains[].fold`, "Who writes" gets a `fold` row, and section 6 documents the three keys. DL-03 and DL-08 do not contradict it, so they are unchanged. DL-24 is unchanged too: it names no actor.
- `README.md`, `references/config-schema.json`, `references/ledger-schema.json`: document the keys and the `fold` field.
- `AGENTS.md`: "Never push to `main`" now says the watcher is the only actor that pushes there, with its fold commit. The fold line now says the watcher runs it.
- Tests in `tests/test_ds334_release_fold.py` (10 tests):
  - fold changes are pushed
  - nothing to fold makes no commit
  - a failing fold command pushes nothing
  - a refused push is retried once on the new head
  - a second refusal stops
  - the key off means no fold
  - with no commands and no script, nothing happens
  - a failing fold does not block the merge's cleanup and next push
  - the Stop hook says a pending fold once and never blocks
  - a real-git run, with a bare origin, pushes the fold commit to `main`, made on a branch named `main`, and leaves the session's tree clean
  - The file is named `ds334`, not `dl133`, because `test_dl133_hook_paths.py` already uses the DL133 task ID.
- Change notes: `docs/architecture/changes/DS334-watcher-release-fold.md` (DELIVERYSPEC and the delivery `plugin.json`, minor). `docs/features/delivery/changes/DS334.md` was written by `docs_fold.py note`.
- The key is not turned on in this repository's `.delivery/config.json`.

## Not applied

### 2. D371 item 4: no CI step added

I ran `python3 claude/plugins/docs/scripts/project_artifacts.py check` on this repository's record. It exits 1 with these findings, so I added no failing step to `.github/workflows/spec-lint.yml`:

- INV-3 `feature-delivery-speed.html`: rendered HTML differs from a fresh render of the record; run render
- INV-3 `feature-model-and-effort-profiles.html`: same
- INV-3 `feature-transcript-folds.html`: same
- INV-3 `full-progress-dev-standards.html`: same
- warning `content/transcript-folds/meta.json`: the lede names a train label or a pull request number; name the RELEASE-n or drop it

Once the record is re-rendered and that lede is fixed, the step can go after the artifacts tests: `- name: Check this repository's record (ARTIFACTSPEC R13.3)` with `run: python3 claude/plugins/docs/scripts/project_artifacts.py check`.

### Branch CI not started

`ci_areas.py --branch-advice` says this change is heavy (delivery). It prints `gh workflow run spec-lint.yml --ref DS334-watcher-fold -f areas=delivery`. I did not start it because common.md says never to start a GitHub Actions workflow. The full delivery suite passed locally (see below).

## Not mine

None.

## Tests run

- `python3 -I -m unittest discover -s claude/plugins/delivery/tests -t claude/plugins/delivery/tests`: 1617 tests OK (6 skipped)
- `test_delivery_hooks.py`: 59 passed. `test_delivery_watch_post_merge.py`: 4 passed. `test_rule_ids.py`: PASSED, 116 rows. `test_rule_tags.py`: PASSED.
- `test_ds334_release_fold.py`: 10 OK
- `python3 tools/plugin_smoke.py`: 6 plugins, 0 failed
- `change_notes.py check --config tools/change-notes.json`: ok
- `docs_check.py`: 0 errors, 0 warnings (T2 skipped: shallow clone)

READY
