# DS321 report: docs plugin review fixes

Brief: apply the low-churn rows with no owner decision from the DS312 docs review (`origin/DS312-docs-spec-review:docs/work/DS312/docs.md`), inside the owned paths.

Status: done.

## Applied

The text fixes are listed below with the old and the new text. These code and test changes are not in that list:

- **RX-E1, RX-S9** `claude/plugins/docs/tests/test_spec_check.py`: a new check, `verified_by_resolves`. Every backticked name after "Verified by" in DOCSPEC and ARTIFACTSPEC must exist in the plugin's `tests/`, as a function, a class or a test file. A name with `*` matches as a glob. The check also proves that its parser finds a planted name. I planted a missing name once and the check failed as it should. The review named three missing tests. The check found seven citations of six missing names, among them R5.39 (two names) and R8.14. All of them now cite the real tests.
- **RX-E2** `claude/plugins/docs/scripts/docs_check.py`: new `check_apps_page`. L1 warns when an `apps` value of `docs/docs.json` has no heading in `docs/overview/apps.md` (R3.2). It is a warning, not an error. The test is `test_apps_page_names_every_app` in `test_check.py`.
- **RX-E3** `docs_check.py`: new `check_docspec_version`. L1 warns when `docspec` is missing from `docs/docs.json`, or when its major.minor is older than the shipped DOCSPEC `**Version:**` (R14.2). The test is `test_docspec_version_is_recorded_and_current`.
- **RX-A5** (the part in my paths) `claude/plugins/docs/scripts/docs_lib.py`: the default `docspec` is now read from the shipped DOCSPEC `**Version:**` line, so `docs_setup.py` writes the current version. The old default was the fixed value `1.0.0`. `docs/docs.json` is not mine, so this repository still says `1.0.0` and now gets the new warning.
- **RX-E10** `claude/plugins/docs/tests/test_project_artifacts.py`: a new `RECORD_FIXTURES` row, `extra_css redefines a structure selector`, with the helper `_extra_css_redefines`. `check` must report R4.11.
- **RX-C9** `render_artifacts.py`: the `EARLIER_DAYS` comment says "fixed" (it is listed below).
- New change notes: `docs/architecture/changes/DS321-docs-fixes-docspec.md`, `DS321-docs-fixes-artifactspec.md` and `DS321-docs-fixes-plugin.md`. The last one names `claude/plugins/docs/.claude-plugin/plugin.json`.
- Retired IDs keep their place and read "Retired: merged into ...". No ID or section number moved. No `**Version:**` line, change log or plugin `version` was edited. New IDs: ARTIFACTSPEC R8.20 and R8.21, in a new section 8.7 at the end of section 8.

Text fixes (finding ID, file, old, new):

1. **RX-A1** `claude/plugins/docs/skills/docs-note/SKILL.md`

   Old:

    # release branch only; then without --dry-run

   New:

    # on the default branch after the merge; then without --dry-run

2. **RX-A1** `claude/plugins/docs/skills/docs-note/SKILL.md`

   Old:

    Fold only on the release branch, once per release.

   New:

    Fold once per release, on the default branch after the merge (DOCSPEC R7.1).

3. **RX-A1** `claude/plugins/docs/skills/docs-note/SKILL.md`

   Old:

    or when a release branch must fold notes into one version row per doc.

   New:

    or when the default branch must fold notes into one version row per doc after a release merges.

4. **RX-S1** `claude/plugins/docs/skills/full-progress-artifact-new/SKILL.md`

   Old:

    (`docs/artifacts/`, ARTIFACTSPEC 1.8.0).

   New:

    (the record folder (ARTIFACTSPEC R4.37)).

5. **RX-S1** `claude/plugins/docs/skills/full-progress-artifact-new/SKILL.md`

   Old:

    The record lives in `docs/artifacts/` of the session's working tree
    (`python "${CLAUDE_PLUGIN_ROOT}/scripts/project_artifacts.py" worktree` prints
    the directory).

   New:

    The record lives in the record folder (ARTIFACTSPEC R4.37) of the session's working tree
    (`python "${CLAUDE_PLUGIN_ROOT}/scripts/project_artifacts.py" path` prints
    the directory).

6. **RX-S1** `claude/plugins/docs/skills/full-progress-artifact-new/SKILL.md`

   Old:

    The project commits `docs/artifacts/`
    when it chooses.

   New:

    The project commits the record folder
    when it chooses.

7. **RX-S1** `claude/plugins/docs/skills/full-progress-artifact-new/SKILL.md`

   Old:

    If `docs/artifacts/manifest.json` exists

   New:

    If `manifest.json` in the record folder exists

8. **RX-S1** `claude/plugins/docs/skills/task-add/SKILL.md`

   Old:

    Records work as a task in the registry (`docs/artifacts/registry.json`,
    ARTIFACTSPEC 1.8.0) before

   New:

    Records work as a task in the registry (`registry.json` in
    the record folder (ARTIFACTSPEC R4.37)) before

9. **RX-S1** `claude/plugins/docs/skills/task-add/SKILL.md`

   Old:

    Read `docs/artifacts/manifest.json` (read only) in
       the working tree. The record is in `docs/artifacts/` there;

   New:

    Read `manifest.json` in the record folder (read only)
       in the working tree (`project_artifacts.py path` prints it; ARTIFACTSPEC
       R4.37);

10. **RX-S1** `claude/plugins/docs/skills/task-add/SKILL.md`

   Old:

    writes it to `docs/artifacts/` in the
       working tree.

   New:

    writes it to the record folder in the
       working tree.

11. **RX-S1** `claude/plugins/docs/skills/feature-artifact-new/SKILL.md`

   Old:

    the standalone HTML file `docs/artifacts/feature-<slug>.html`

   New:

    the standalone HTML file `feature-<slug>.html` in the record folder (ARTIFACTSPEC R4.37)

12. **RX-S1** `claude/plugins/docs/skills/feature-artifact-new/SKILL.md`

   Old:

    record (`docs/artifacts/`,
    ARTIFACTSPEC 1.8.0).

   New:

    record (the record folder (ARTIFACTSPEC R4.37)).

13. **RX-S1** `claude/plugins/docs/skills/feature-artifact-new/SKILL.md`

   Old:

    (`docs/artifacts/feature-<slug>.html`, CSS inlined,

   New:

    (`feature-<slug>.html` in the record folder, CSS inlined,

14. **RX-S1** `claude/plugins/docs/skills/feature-artifact-new/SKILL.md`

   Old:

    The record lives in `docs/artifacts/` of the session's working tree
    (`python "${CLAUDE_PLUGIN_ROOT}/scripts/project_artifacts.py" worktree` prints
    the directory).

   New:

    The record lives in the record folder (ARTIFACTSPEC R4.37) of the session's working tree
    (`python "${CLAUDE_PLUGIN_ROOT}/scripts/project_artifacts.py" path` prints
    the directory).

15. **RX-S1** `claude/plugins/docs/skills/feature-artifact-new/SKILL.md`

   Old:

    The project commits `docs/artifacts/`
    when it chooses.

   New:

    The project commits the record folder
    when it chooses.

16. **RX-S1** `claude/plugins/docs/skills/feature-artifact-new/SKILL.md`

   Old:

    (no `docs/artifacts/manifest.json` in the repo

   New:

    (no `manifest.json` in the record folder in the repo

17. **RX-S1** `claude/plugins/docs/skills/feature-artifact-new/SKILL.md`

   Old:

    script writes the record to `docs/artifacts/` in the working tree

   New:

    script writes the record to the record folder in the working tree

18. **RX-S1** `claude/plugins/docs/skills/feature-artifact-new/SKILL.md`

   Old:

    (`docs/artifacts/<file>` in the
       repository;

   New:

    (`<file>` in the record folder of the
       repository;

19. **RX-S1** `claude/plugins/docs/skills/project-artifact-check/SKILL.md`

   Old:

    `docs/artifacts/design.css` in a scratch

   New:

    `design.css` of the record folder (ARTIFACTSPEC R4.37) in a scratch

20. **RX-S1** `claude/plugins/docs/skills/project-artifact-check/SKILL.md`

   Old:

    retired to free `docs/artifacts` (ARTIFACTSPEC §4.10).

   New:

    retired to free the record folder (ARTIFACTSPEC §4.10, R4.37).

21. **RX-S1** `claude/plugins/docs/skills/task-status-update/SKILL.md`

   Old:

       - writes the record to `docs/artifacts/` in the working tree

   New:

       - writes the record to the record folder (ARTIFACTSPEC R4.37) in the working tree

22. **RX-S2** `claude/plugins/docs/scripts/hook_after_command.py`

   Old:

    RULE_HEADING = 'luismc-docs: rules for work in this project (ARTIFACTSPEC 1.10.0)'

   New:

    RULE_HEADING = 'luismc-docs: rules for work in this project (ARTIFACTSPEC)'

23. **RX-S2** `claude/plugins/docs/scripts/hook_after_command.py`

   Old:

    ARTIFACTSPEC 1.10.0 section 8.1.

   New:

    ARTIFACTSPEC section 8.1.

24. **RX-S2** `claude/plugins/docs/scripts/hook_end_of_turn.py`

   Old:

    ARTIFACTSPEC 1.10.0 section 8.2.

   New:

    ARTIFACTSPEC section 8.2.

25. **RX-S2** `claude/plugins/docs/scripts/hook_session_start_artifacts.py`

   Old:

    ARTIFACTSPEC 1.10.0 section 8.3.

   New:

    ARTIFACTSPEC section 8.3.

26. **RX-S2** `claude/plugins/docs/scripts/project_artifacts.py`

   Old:

    Implements ARTIFACTSPEC 1.10.0: section 4

   New:

    Implements ARTIFACTSPEC: section 4

27. **RX-S2** `claude/plugins/docs/hooks/hooks.json`

   Old:

    No hook commits, pushes or runs any git or gh write (ARTIFACTSPEC 1.10.0, section 8).

   New:

    No hook commits, pushes or runs any git or gh write (ARTIFACTSPEC section 8, R4.13).

28. **RX-C8** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | project artifact | A feature artifact or the full-progress artifact of a project. Never "page". |

   New:

    | project artifact | A feature artifact or the full-progress artifact of a project. "Page" means its rendered HTML file. |

29. **RX-G1** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | task | One unit of work with an ID, a status and a feature (the field `owner`). |
    | owner (of a task) | The task's feature: the feature artifact it belongs to (its `key`), or `project`. The JSON field keeps the name `owner`; in text, "owner" means the person. |

   New:

    | task | One unit of work with an ID, a status and a feature (the field `owner`). |
    | feature (of a task) | The feature artifact a task belongs to (its `key`), or `project`. The JSON field is named `owner`. In text, "owner" means the person. |

30. **RX-G1** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | project task | A task whose owner is `project`. |

   New:

    | project task | A task whose feature is `project`. |

31. **RX-G8** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | record | Everything under `docs/artifacts/`. |

   New:

    | record | Everything in the record folder (R4.37). |

32. **RX-G3** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | render | Generating an artifact's HTML from the record. |

   New:

    | retired page | An old claude.ai page of a feature artifact, listed in the manifest's `retired` (R4.19). |
    | retired feature | A finished feature removed by `retire`, listed in `retired_features` (§4.10). |
    | retired ID | A requirement number that is no longer in force. It keeps its place and is never reused. |
    | render | Generating an artifact's HTML from the record. |

33. **RX-C4** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | `scripts/hook_after_command.py`, `hook_end_of_turn.py`, `hook_session_start_artifacts.py` | The three hooks (§8). The docs plugin's own `hook_session_start.py` is not one of them. |

   New:

    | `scripts/hook_after_command.py`, `hook_end_of_turn.py`, `hook_session_start_artifacts.py`, `hook_turn_start.py` | The four artifacts hooks (§8). The docs hooks `hook_stop.py` and `hook_session_start.py` are DOCSPEC's (R8.7). |

34. **RX-D7** `claude/plugins/docs/references/artifactspec.md`

   Old:

    The hourly, release-change and overdue checks (R6.14, R8.18, R8.19, R9.8 to R9.10)

   New:

    The hourly, release-change and overdue checks (R8.18, R8.19, R9.8 to R9.10)

35. **RX-S9** `claude/plugins/docs/references/artifactspec.md`

   Old:

      Verified by `test_render_from_registry_only`.

   New:

      Verified by `check_inv1_checklist_equals_registry`.

36. **RX-S9** `claude/plugins/docs/references/artifactspec.md`

   Old:

    differs from the committed render only in its links. Verified
      by `test_rendered_matches_record`.

   New:

    differs from the committed render only in its links. Verified
      by the INV-3 rows of `test_check_fixtures`.

37. **RX-S9** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **INV-4** — No hook modifies the record. Verified by
      `test_hooks_never_write_record`.

   New:

    - **INV-4** — No hook modifies the record. Verified by
      `hooks_never_write_record`.

38. **RX-S9** `claude/plugins/docs/references/artifactspec.md`

   Old:

    Verified by `test_publish_does_not_loop` and `check_r538_published_line`.

   New:

    Verified by `test_publish_does_not_loop` and `feature_page_says_when_full_progress_was_published`.

39. **RX-S9** `claude/plugins/docs/references/artifactspec.md`

   Old:

    (R5.31) keep working in any order. Verified by `check_r539_sort_headers` and
      `test_full_progress_sort_script`.

   New:

    (R5.31) keep working in any order. Verified by `check_r539_sort_headers_and_order` and
      `full_progress_sort_script`.

40. **RX-D5** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R3.1** — Steps 3 to 5 complete in the same turn as the event. Status
      changes accumulate during the turn, and Full Progress is published as R9.1
      says. The end-of-turn hook keeps blocking until it is published (R8.3). Verified by
      `stop_blocks_when_an_artifact_is_pending` and `test_session_sequence_ends_clean`.

   New:

    - **R3.1** — Retired: merged into R9.1.

41. **RX-D5** `claude/plugins/docs/references/artifactspec.md`

   Old:

      tool once per turn, at the end of the turn, never mid-turn (R3.1). It
      publishes the publish copy that `pending` names in `path` (R5.31), unedited,
      passing the manifest URL when there is one, then runs `mark-published`. No
      other artifact is published.

   New:

      tool once per turn, at the end of the turn, never mid-turn. Steps 3 to 5 of
      §3.3 complete in the same turn as the event, and status changes accumulate
      during the turn. It publishes the publish copy that `pending` names in `path`
      (R5.31), unedited, passing the manifest URL when there is one, then runs
      `mark-published`. No other artifact is published. The end-of-turn hook keeps
      blocking until it is published (R8.3). Verified by
      `stop_blocks_when_an_artifact_is_pending` and `test_session_sequence_ends_clean`.

42. **RX-D5** `claude/plugins/docs/references/artifactspec.md`

   Old:

      a status change made at any point of the turn is published once, at its end
      (R3.1).

   New:

      a status change made at any point of the turn is published once, at its end
      (R9.1).

43. **RX-D6** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R7.6** — `pending` writes no git state (R4.13): it reads the record in
      the working tree and lists, as before. Its output format is unchanged.
      Verified by `test_pending_does_not_push`.

   New:

    - **R7.6** — Retired: merged into R4.13. `pending` writes no git state, like
      every command. Verified by `test_pending_does_not_push`.

44. **RX-D6** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R8.17** — The end-of-turn hook does not push (R4.13). The publish gate and the
      background-work checks (R8.4, R8.8 to R8.10) are unchanged. Verified by
      `hooks_never_write_record` in the same file.

   New:

    - **R8.17** — Retired: merged into R4.13. No hook pushes. Verified by
      `hooks_never_write_record` in the same file.

45. **RX-D7** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R6.14** — An open row (Running, Waiting, To do, Needs you, On hold) whose
      Expected time is in the past is flagged. A date alone (`DD Mon`)
      ends at 23:59 of that day in the project's zone. `check` prints one warning
      per such row, in `--json` under `warnings`, naming the task and its
      Expected. It is a warning and not a finding, so a writing command is never
      refused for it. The end-of-turn hook warns on it first and blocks only a row
      more than 60 minutes past due (R8.19). Verified by
      `test_check_flags_open_rows_past_their_expected_time`.

   New:

    - **R6.14** — Retired: merged into R8.19.

46. **RX-D7** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R8.19** — The one past-due check (owner decision C12). For an open row past
      its Expected time (R6.14) the hook first warns:

   New:

    - **R8.19** — The one past-due check (owner decision C12). An open row whose
      Expected time is in the past is past due. A date alone (`DD Mon`) ends at
      23:59 of that day in the project's zone. `check` prints one warning per such
      row, in `--json` under `warnings`, naming the task and its Expected. It is a
      warning and not a finding, so a writing command is never refused for it.
      For a past-due row the hook first warns:

47. **RX-D7** `claude/plugins/docs/references/artifactspec.md`

   Old:

      `stop_warns_once_on_open_rows_past_their_expected_time` and
      `stop_blocks_once_to_move_a_row_over_an_hour_past_due_and_leaves_needs_you_alone`.

   New:

      `test_check_flags_open_rows_past_their_expected_time`,
      `stop_warns_once_on_open_rows_past_their_expected_time` and
      `stop_blocks_once_to_move_a_row_over_an_hour_past_due_and_leaves_needs_you_alone`.

48. **RX-D7** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | Warning: open row whose Expected time has passed | R6.14 |

   New:

    | Warning: open row whose Expected time has passed | R8.19 |

49. **RX-D9** `claude/plugins/docs/references/artifactspec.md`

   Old:

      statuses are not in it. The At a glance block's Needs you group (R5.34) lists,
      in this order:
      1. every task in Needs you;
      2. every Waiting or On hold task that waits on the owner (R5.34a);
      3. every task in Failed;
      4. every open decision (R5.25).
    
      It reads `Nothing needs you.` when none waits. `check` finds a Needs you
      group that differs from the generated set.

   New:

      statuses are not in it. The At a glance block's Needs you group is the one
      R5.34 lists. It reads `Nothing needs you.` when no task and no decision
      waits. `check` finds a Needs you group that differs from the generated set.

50. **RX-D9** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R5.25** — The Needs you group (R5.7, R5.34) also lists every open,
      unreplaced decision after the tasks, as `<ID> <question>`; it reads
      `Nothing needs you.` only when no task and no decision waits. In the

   New:

    - **R5.25** — Open, unreplaced decisions also count as Needs you (R5.34). In the

51. **RX-D9** `claude/plugins/docs/references/artifactspec.md`

   Old:

         wait on the owner (R5.34a), then Failed, then open decisions as in R5.25.

   New:

         wait on the owner (R5.34a), then Failed, then every open, unreplaced
         decision as `<ID> <question>` (R5.25).

52. **RX-A3** `claude/plugins/docs/references/artifactspec.md`

   Old:

      content/<key>/history.json     feature artifacts only

   New:

      content/<key>/history.json     feature artifacts only, optional; absent means an empty History (R5.4)

53. **RX-C3** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | A new host needs one table row, not a code path in the renderer; the render never runs git (R5.65, R5.66). |

   New:

    | A new host needs one table row, not a code path in the renderer; `render` runs only the read-only `git config --get` of R4.13 (R5.65, R5.66). |

54. **RX-C7** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | Built | Finished, but not merged or released yet. |

   New:

    | Built | Finished, not released yet (it may be merged). |

55. **RX-C9** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | Earlier-rows age (`Live` rows only, R6.3) | 14 days | 60 days | may only be lengthened | §6.2 |

   New:

    | Earlier-rows age (`Live` rows only, R6.3) | 14 days | — | fixed (`EARLIER_DAYS`) | §6.2 |

56. **RX-C9** `claude/plugins/docs/scripts/render_artifacts.py`

   Old:

    EARLIER_DAYS = 14  # R6.3; may only be lengthened (section 12)

   New:

    EARLIER_DAYS = 14  # R6.3; fixed (section 12)

57. **RX-S12** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | `scripts/delivery/ci_watch.py`, `gh run watch` with exit ≠ 0 | Failed |
    | `scripts/delivery/ci_watch.py`, `gh run watch` with exit 0 | Waiting |

   New:

    | `ci_watch.py` (any path), `gh run watch` with exit ≠ 0 | Failed |
    | `ci_watch.py` (any path), `gh run watch` with exit 0 | Waiting |

58. **RX-C10** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R8.1** — The hook only queues; it never writes the record (INV-4).

   New:

    The `gh pr merge` row is for a project that merges in a session. With the
    delivery watcher, merges are caught up at session start (R8.5).
    
    - **R8.1** — The hook only queues; it never writes the record (INV-4).

59. **RX-E14** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R8.2** — The hook finishes in under 2 s and never fails the tool call: any
      error exits 0 with a one-line message on stderr.

   New:

    - **R8.2** — The hook finishes in under 2 s and never fails the tool call: any
      error exits 0 with a one-line message on stderr. The line names the
      dependency that failed and its exit code (R11.1 is merged here).

60. **RX-E14** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R11.1** — Each failure prints one line naming the dependency and the exit
      code; no failure is silent.

   New:

    - **R11.1** — Retired: merged into R8.2.

61. **RX-E14** `claude/plugins/docs/scripts/hook_after_command.py`

   Old:

    (R8.2, R11.1)."""

   New:

    (R8.2)."""

62. **RX-E13** `claude/plugins/docs/references/artifactspec.md`

   Old:

    - **R13.4** — `spec_check.py` passes on this document; every SKILL.md declares
      the model and effort of its kind in the model profiles.

   New:

    - **R13.4** — `spec_check.py` passes on this document. The model and effort of
      each SKILL.md are checked by the `profiles` job of spec-lint, not by this
      plugin.

63. **RX-S4** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | `worktree` | Prints the record directory, `<repo root>/docs/artifacts` (R4.24). |

   New:

    | `worktree` | Deprecated alias of `path` (R4.24). |

64. **RX-S5** `claude/plugins/docs/references/artifactspec.md`

   Old:

    | `migrate` | Copies

   New:

    | `path` | Prints the record folder, `<root>/<record_dir>` (R4.37). |
    | `pr-links [--provider P] [--repo R] [--host H] [--template T]` | Sets where pull requests live, so Full Progress links them. With no options it reads `git config --get remote.origin.url` (R5.66). |
    | `overdue-sweep` | Moves Running and Waiting rows more than 60 minutes past their Expected to Needs you (R8.19). |
    | `mark-deferred KEY --until ISO [--local DIR] [--no-open]` | Records that claude.ai refused the publish for its daily limit; `pending` stops asking until then (R9.7). |
    | `decisions-migrate --feature KEY [--fill-from-title] [--dry-run]` | Fills empty option summaries of a feature's decisions (R5.14). |
    | `migrate` | Copies

65. **RX-C4** `claude/plugins/docs/references/artifactspec.md`

   Old:

    Three hooks are registered in the plugin's `hooks/hooks.json`:
    
    - the after-command hook for `Bash`, `Agent` and `Task`;
    - the end-of-turn hook;
    - the session-start hook.

   New:

    The plugin's `hooks/hooks.json` registers the docs hooks (DOCSPEC R8.7) and
    these artifacts hooks:
    
    - the after-command hook for `Bash`, `Agent` and `Task` (§8.1);
    - the end-of-turn hook (§8.2);
    - the session-start hook (§8.3);
    - the turn-start hook (R8.20).

66. **RX-C4** `claude/plugins/docs/references/artifactspec.md`

   Old:

      `stop_blocks_once_to_move_a_row_over_an_hour_past_due_and_leaves_needs_you_alone`.
    
    ---
    
    ## 9. Publishing and recreation

   New:

      `stop_blocks_once_to_move_a_row_over_an_hour_past_due_and_leaves_needs_you_alone`.
    
    ### 8.7 Turn-start hook (UserPromptSubmit) and plan rows
    
    - **R8.20** — The turn-start hook (`hook_turn_start.py`, UserPromptSubmit)
      stamps the turn's start per session in `.claude/artifacts-stop-state.json`.
      It runs no git and no `gh` command, and it never blocks. Verified by
      `the_turn_start_hook_stamps_the_session_and_is_wired_on_user_prompt_submit`.
    - **R8.21** — The end-of-turn hook blocks while a report under `docs/work/`
      written in this turn has plan rows with no task (`plan_rows_check.py`). A
      report counts as written in this turn when it changed after the R8.20 stamp,
      or, with no stamp, in the last 2 hours. The reason lists one `task-add` line
      per row. The R8.4 ceiling applies. Verified by
      `a_report_of_an_earlier_turn_does_not_block_and_one_of_this_turn_does` and
      `without_a_turn_stamp_the_two_hour_window_still_applies`.
    
    ---
    
    ## 9. Publishing and recreation

67. **RX-D7** `claude/plugins/docs/scripts/artifact_hourly.py`

   Old:

    (ARTIFACTSPEC R9.8 to R9.11, R6.14).

   New:

    (ARTIFACTSPEC R9.8 to R9.11, R8.19).

68. **RX-D7** `claude/plugins/docs/scripts/hook_end_of_turn.py`

   Old:

    """R8.18, R8.19, R9.8 to R9.10, R6.14:

   New:

    """R8.18, R8.19, R9.8 to R9.10:

69. **RX-D7** `claude/plugins/docs/scripts/project_artifacts.py`

   Old:

    """R6.14 (DL-63): an open row

   New:

    """R8.19 (DL-63): an open row

70. **RX-D5** `claude/plugins/docs/skills/feature-artifact-new/SKILL.md`

   Old:

    Only Full Progress is published, once, at the end of the turn. Status changes

   New:

    Only Full Progress is published, once, at the end of the turn (ARTIFACTSPEC R9.1). Status changes

71. **RX-D5** `claude/plugins/docs/skills/full-progress-artifact-new/SKILL.md`

   Old:

    Publish it once per turn, at the end of the turn, never mid-turn: claude.ai

   New:

    Publish it once per turn, at the end of the turn, never mid-turn (ARTIFACTSPEC
    R9.1): claude.ai

72. **RX-D5** `claude/plugins/docs/skills/task-add/SKILL.md`

   Old:

       Publish Full Progress once, at the end of the turn, per "Publishing" in

   New:

       Publish Full Progress once, at the end of the turn (ARTIFACTSPEC R9.1), per "Publishing" in

73. **RX-D5** `claude/plugins/docs/skills/task-status-update/SKILL.md`

   Old:

    Publish Full Progress once, at the end of the turn, never after each change:

   New:

    Publish Full Progress once, at the end of the turn, never after each change
    (ARTIFACTSPEC R9.1):

74. **RX-G4** `claude/plugins/docs/references/docspec.md`

   Old:

    | change note | A one-line file that records one change to one binding doc. A branch writes it; the release folds it. |

   New:

    | change note | A file that records one change to one binding doc, shipped spec or plugin. A branch writes it; the fold folds it (R7.1). |

75. **RX-G5** `claude/plugins/docs/references/docspec.md`

   Old:

    | fold | The release step that turns change notes into one version row per doc. |

   New:

    | fold | The step on the default branch, after a release merges, that turns change notes into one version per doc (R7.1). |

76. **RX-G6** `claude/plugins/docs/references/docspec.md`

   Old:

    | generated file | A file a `luismc-docs` script writes. Nobody edits it by hand (R2.5). |

   New:

    | generated file | A file in the list of R2.5. Nobody edits it by hand. |

77. **RX-G7** `claude/plugins/docs/references/docspec.md`

   Old:

    | feature | A user-visible capability with its own folder `docs/features/<feature>/`. |

   New:

    | feature | A user-visible capability with its own folder `docs/features/<feature>/`. |
    | feature spec | `docs/features/<feature>/spec.md`. |
    | shipped spec | A normative spec a plugin ships in its `references/` folder, such as this one or ARTIFACTSPEC. It lives under `claude/plugins/`, not `docs/`. |
    | artifacts record | Everything in the record folder of ARTIFACTSPEC R4.37 (its "record"). |

78. **RX-D1** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R4.3** — `version` follows R7.1: only the fold writes it. `status: live` means

   New:

    - **R4.3** — `status: live` means

79. **RX-D1** `claude/plugins/docs/references/docspec.md`

   Old:

    Guides carry no version (R7.5).

   New:



80. **RX-D2** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R4.5** — `docs/features/index.md` is a generated file (R2.5), built from the front matter (R6.3).

   New:

    - **R4.5** — Retired: merged into R2.5.

81. **RX-D2** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R6.3** — `docs_index.py build` MUST also write these generated files (R2.5):
    
      - `docs/features/index.md` (features by app, by topic and by status)
      - `docs/architecture/decisions.md` (R11.1)
      - `docs/docs-map.json` (code globs mapped to docs)
      - `docs/llms.txt` (a map of the docs for agents)
    
      `docs_index.py check`

   New:

    - **R6.3** — `docs_index.py build` MUST also write the generated files of R2.5. `docs/features/index.md` lists the features by app, by topic and by status. `docs/architecture/decisions.md` lists the decisions (R11.1). `docs/docs-map.json` maps code globs to docs. `docs/llms.txt` is a map of the docs for agents.
    
      `docs_index.py check`

82. **RX-D3** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R5.4** — `design-system/` holds the UX rules (R11.2). It follows the layout, versions and approval order of §15 (R15.1 to R15.8). The earlier text, which left version folders and approval to each project, is replaced by §15.

   New:

    - **R5.4** — Retired: merged into R11.2 and §15.

83. **RX-D4** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R4.10** — A feature that has a feature artifact keeps the artifact for work and decisions in flight. The spec says how the feature works now. A finding from the artifact's work is promoted into the spec in the same branch.

   New:

    - **R4.10** — Retired: merged into R10.4.

84. **RX-D4** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R10.4** — A finding or measurement worth keeping MUST be promoted into a lasting doc in the same branch before the join.

   New:

    - **R10.4** — A feature artifact holds work and decisions in flight. The feature spec says how the feature works now. A finding or measurement worth keeping MUST be promoted into a lasting doc in the same branch before the join.

85. **RX-G9** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R7.4** — `docs_fold.py fold --release <name>` MUST do this

   New:

    - **R7.4** — `docs_fold.py fold --release RELEASE-n` (the release task of ARTIFACTSPEC R5.45) MUST do this

86. **RX-C11** `claude/plugins/docs/references/docspec.md`

   Old:

    `docs_fold.py pending` exits 1 while notes wait. The release gate on the default branch runs it.

   New:

    `docs_fold.py pending` and `change_notes.py pending` both exit 1 while notes wait. The default branch runs both after the fold.

87. **RX-C5** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R8.7** — The plugin's Stop hook MUST run the map check

   New:

    - **R8.7** — The docs Stop hook (`hook_stop.py`) MUST run the map check

88. **RX-C5** `claude/plugins/docs/references/docspec.md`

   Old:

    It MUST NOT block. The SessionStart hook MUST add

   New:

    It MUST NOT block. The plugin's other Stop hook is ARTIFACTSPEC's (R8.21). The docs SessionStart hook (`hook_session_start.py`) MUST add

89. **RX-S10** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R12.1** — The standard ships as the plugin `luismc-docs`. It holds:
    
      - this specification
      - the skills `docs-setup`, `feature-spec-new`, `docs-index`, `docs-check`, `docs-note` and `design-system-setup`
      - the scripts `docs_setup.py`, `docs_index.py`, `docs_fold.py`, `docs_check.py`, `docs_work.py`, `design_system.py` and the two hooks
      - the templates

   New:

    - **R12.1** — The standard ships as the plugin `luismc-docs`. The plugin ships this specification, ARTIFACTSPEC, and the skills, scripts, hooks and templates listed in its `README.md`.

90. **RX-E6** `claude/plugins/docs/references/docspec.md`

   Old:

    The other plugins point to it for docs rules. They MUST NOT restate those rules.

   New:

    The other plugins point to it for docs rules. They SHOULD NOT restate those rules.

91. **RX-E5** `claude/plugins/docs/references/docspec.md`

   Old:

    - **R4.6** — A spec follows `templates/feature-spec.md`.

   New:

    - **R4.6** — A spec SHOULD follow `templates/feature-spec.md`.

92. **RX-E7** `claude/plugins/docs/references/docspec.md`

   Old:

      | R4.2 | `test_check.py` |

   New:

      | R2.3 (advice: F1 checks feature specs only) | `test_check.py` |
      | R4.2 | `test_check.py` |

93. **RX-G7** `claude/plugins/docs/references/docspec.md`

   Old:

    Everything in the record folder of ARTIFACTSPEC R4.37 (its "record").

   New:

    Everything in the record folder of ARTIFACTSPEC section 4.11 (its "record").

94. **RX-G9** `claude/plugins/docs/references/docspec.md`

   Old:

    (the release task of ARTIFACTSPEC R5.45)

   New:

    (a release task of ARTIFACTSPEC section 5.7)

95. **RX-C5** `claude/plugins/docs/references/docspec.md`

   Old:

    The plugin's other Stop hook is ARTIFACTSPEC's (R8.21).

   New:

    The plugin's other Stop hook is ARTIFACTSPEC's (its sections 8.2 and 8.7).

96. **RX-S9** `claude/plugins/docs/references/artifactspec.md`

   Old:

      `stop_migration_gives_up_after_three_blocks` and
      `test_hooks_never_write_record`.

   New:

      `stop_migration_gives_up_after_three_blocks` and
      `hooks_never_write_record`.

97. **RX-S11** `claude/plugins/docs/README.md`

   Old:

    (`references/artifactspec.md`; was `luismc-artifacts`)

   New:

    (`references/artifactspec.md`)

98. **RX-S11** `claude/plugins/docs/README.md`

   Old:

    check its numbering and references (was `luismc-specs`) |

   New:

    check its numbering and references |

99. **RX-A1** `claude/plugins/docs/README.md`

   Old:

    | `docs-note` | One-line change notes; the release fold writes one version row per doc per release |

   New:

    | `docs-note` | One-line change notes; the fold, on the default branch after the release merges, writes one version row per doc |

100. **RX-C4** `claude/plugins/docs/README.md`

   Old:

    Stop warns when mapped code changed without docs and keeps Full Progress published.

   New:

    Stop warns when mapped code changed without docs, keeps Full Progress published and blocks on untasked plan rows (ARTIFACTSPEC R8.21); UserPromptSubmit stamps the turn start (R8.20).

101. **RX-S10** `claude/plugins/docs/README.md`

   Old:

    `hook_after_command.py`, `hook_end_of_turn.py`, `hook_session_start_artifacts.py`.

   New:

    `hook_after_command.py`, `hook_end_of_turn.py`, `hook_session_start_artifacts.py`, `hook_turn_start.py`, `plan_rows_check.py`.

102. **RX-D1** `docs/README.md`

   Old:

    A branch never edits a spec's `**Version:**` line or a plugin's `version`. It adds a change note instead.

   New:

    A branch never edits a spec's `**Version:**` line or a plugin's `version`. It adds a change note instead (DOCSPEC R7.1).

103. **RX-C1** `docs/README.md`

   Old:

    `index.html`, `llms.txt`, `features/index.md`, `architecture/decisions.md`, `docs-map.json` and `reference/` are written by the scripts. Do not edit them by hand. A task branch does not commit them; the release regenerates them.

   New:

    The generated files are the list in DOCSPEC R2.5: `index.html`, `llms.txt`, `features/index.md`, `architecture/decisions.md`, `docs-map.json`, `reference/` and `_site/`. Do not edit them by hand. Run `docs_index.py build` and commit the generated files with your change. `_site/` is git-ignored and is never committed.

104. **RX-D1** `docs/architecture/changes/README.md`

   Old:

    it adds a note here instead, so parallel branches do not conflict.

   New:

    it adds a note here instead, so parallel branches do not conflict (DOCSPEC R7.1).

105. **RX-G2** `claude/plugins/docs/references/docspec.md`

   Old:

      - `status` (`proposed`, `building`, `live` or `retired`)

   New:

      - `status`, the spec status (`proposed`, `building`, `live` or `retired`). It is not a task status of ARTIFACTSPEC.

106. **RX-G2** `claude/plugins/docs/references/artifactspec.md`

   Old:

    ### 6.1 Statuses
    
    | Status | Meaning |

   New:

    ### 6.1 Statuses
    
    These are the task statuses. A decision has its own decision status (R5.16), and a feature spec has a spec status (DOCSPEC R4.2).
    
    | Status | Meaning |

107. **RX-G2** `claude/plugins/docs/references/artifactspec.md`

   Old:

    `status` is `decided` or `open`.

   New:

    `status` (the decision status) is `decided` or `open`.

## Not applied

- RX-A2: decision (who runs the fold on `main`).
- RX-A4: decision (RX-C2).
- RX-A5, the value in `docs/docs.json`: not mine: `docs/docs.json`. The `docs_setup.py` default and the RX-E3 warning are applied.
- RX-A6: later. The row proposes no change.
- RX-D1, the AGENTS.md and STACKSPEC parts: not mine: `AGENTS.md`, `claude/plugins/project-setup/references/stackspec.md`.
- RX-D2, AG:37: not mine: `AGENTS.md`.
- RX-D3, AG:35: not mine: `AGENTS.md`. The row keeps that line anyway.
- RX-D6, the skill part ("never commits or pushes (R4.13)" said once per skill): later. The skills already say it correctly. Only a wording pass is left. The spec part is applied.
- RX-D8: decision.
- RX-C2: later. The owner settled "delete, git keeps the history", but the brief leaves the DOCSPEC archive rules (R2.1, R2.7, R4.3, R15.1) for later. `docs/README.md` already says a replaced doc is deleted, so it needed no change.
- RX-C6: decision.
- RX-C11, the spec-lint step that runs `docs_fold.py pending`: not mine: `.github/workflows/spec-lint.yml`. DOCSPEC R7.6 now names both gates, but no workflow runs `docs_fold.py pending` yet.
- RX-S3: later (medium churn).
- RX-S6: later (medium churn). The R8.21 plan-rows rule it drafts is applied through RX-C5. The `gh` read list in R4.13 and the new R6.16 are not.
- RX-S7, RX-S8: decision (RX-M1).
- RX-D8 and the f/art, f/docs rows of other findings: not mine: `docs/features/**`.
- RX-E4: later (medium churn).
- RX-E6, the STACKSPEC section 16 part: not mine: `claude/plugins/project-setup/references/stackspec.md`.
- RX-E8: later. DELIVERYSPEC has no `docs:` brief-line rule to cite, so nothing changed.
- RX-E9: later. The row proposes no change.
- RX-E11: later. It is RX-M7 (minimal rule set).
- RX-E12: decision.
- RX-M1 to RX-M8 (minimal rule set): later. The brief excludes them.
- The two "Outside the brief" items of the review (INV-3 on `main`, the `--no-verify` line in `.githooks/pre-commit`): not mine: the record files and `.githooks/pre-commit`.

## Tests run

From `claude/plugins/docs/tests` unless noted:

- `python3 -m unittest test_check test_lib test_setup test_index test_hooks test_ds246_removed_ids`: 95 tests, OK.
- `python3 test_spec_check.py`: 24/24 cases, exit 0. The new check passes, and it fails on a planted missing name.
- `python3 -I test_project_artifacts.py test_check_fixtures`: 1 passed (with the new R4.11 row).
- `python3 -I test_project_artifacts_hooks.py`: 103 passed, 0 failed.
- `python3 -I test_artifacts_ds219.py`: 7 passed, 0 failed.
- `python3 -I test_ds_enforcement.py`: 33 passed, 0 failed.
- `python3 -I test_project_artifacts.py` (full): 152 passed, 0 failed, 1 skipped.
- `python3 -I test_render_artifacts.py`: 163 passed, 0 failed.
- `spec_check.py` on `docspec.md` and `artifactspec.md`: 0 errors, 1 warning each. Both warnings were there before this task.
- `change_notes.py check --config tools/change-notes.json`: ok.
- `docs_check.py` (repo root): 4 M1 errors. Each one is a feature spec in `docs/features/**` (artifacts, docs, project-setup, specs). Those files are not mine, so the last commit carries `Docs: none, <reason>`. The shipped specs and the plugin have change notes. One L1 warning comes from the new RX-E3 check: `docs/docs.json` says `docspec` 1.0.0, and that file is not mine.
- `tools/ci_areas.py --branch-advice` says `heavy` (areas specs, artifacts, profiles, docs). The brief forbids starting workflows, so I did not run branch CI. The session guard refused a full local `test_model_profiles.py` run. The only skill frontmatter change is the `docs-note` description.
- No mutation runs and no Docker.


READY
