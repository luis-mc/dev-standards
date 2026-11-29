# History of artifacts/spec.md

The oldest rows of the Versions table of [spec.md](spec.md), newest first. The release fold moves them here when the doc holds more than 20 (DOCSPEC R7.7). Do not edit by hand.

| Version | Date | Release | What changed | Tasks |
|---|---|---|---|---|
| 0.17.1 | 2026-11-24 | RELEASE-171 | Two checking skills move to the haiku model profile. Plugin: claude/plugins/docs/.claude-plugin/plugin.json. | MP10 |
| 0.17.0 | 2026-11-22 | RELEASE-163 | numbered phase repeats; decisions-migrate; task-add warns on legacy empty summaries | DL392 |
| 0.16.0 | 2026-11-20 | RELEASE-157 | Where it stands in Full Progress section 1 is built from the record: last Live release and open work with IDs, basis and Expected (R5.23). | AR77 |
| 0.15.0 | 2026-11-19 | RELEASE-154 | A phase list with no dates takes its day from the occurrence nearest now; far phases warn; two refusals name the fix (R5.22). | AR74 |
| 0.14.0 | 2026-11-19 | RELEASE-153 | Full Progress is published once after a burst of record changes (settle window, default 60 s); an unchanged copy is not asked for (R5.20, R5.21). | AR72 |
| 0.13.0 | 2026-11-19 | RELEASE-152 | Every command that writes the record refreshes the Full Progress publish copy; render says whether it is current; task-add warns when a task has no release to ride (R5.18, R5.19). | AR70 |
| 0.12.1 | 2026-11-14 | RELEASE-143 | A phase given as HH:MM that starts before the previous phase ends is the next day, with or without a gap (R5.11a). | DL359 |
| 0.12.0 | 2026-11-13 | RELEASE-127 | A release phase may be named fix (a fix round between a red CI and the next CI); ci and fix may repeat. | DL305 |
| 0.11.5 | 2026-11-12 | RELEASE-117 | The after-command hook takes the task of a ci_watch or gh run watch result from the watched head, not from the checkout, and never queues a change for a Live task. | DL275 |
| 0.11.4 | 2026-11-12 | RELEASE-115 | task-add and set-task-status refuse the replacement character U+FFFD in free text; check reports one already held in a task or content file. | DL269 |
| 0.11.3 | 2026-11-11 | RELEASE-113 | mark-deferred --local accepts the work root, the full-progress folder, or the full-progress/<project> folder, and prints the folder used (R5.9a). | DL264 |
| 0.11.2 | 2026-11-11 | RELEASE-111 | A project's design.css is checked against the accents contract; design set accepts a file without the neutral tokens (R5.11d).<br>Full Progress begins with <meta charset="utf-8"> so a local copy shows UTF-8 text correctly (R5.17a). | DL259, DL260 |
| 0.11.1 | 2026-11-11 | RELEASE-109 | edit-content replaces the content folder atomically; on failure (a locked folder, invalid content) the old content stays complete.<br>Full Progress: check warns and render notes when the lede names an older RELEASE-n than the newest Live release (R5.37a). | DL250, DL251 |
| 0.11.0 | 2026-11-11 | RELEASE-108 | Local Full Progress copy is the repo copy with feature pages beside it, uses a machine-wide work root, auto-refreshes, and opens once per deferral. | DL246 |
| 0.10.0 | 2026-11-11 | RELEASE-107 | Full Progress and feature pages show the generator badge, use the default page colours and 0.9x fonts; the latest flag never makes a page stale (R5.17). | DL239 |
| 0.9.0 | 2026-11-11 | RELEASE-106 | mark-deferred writes and opens a local Full Progress page in the work directory; pending shows local_path. | DL238 |
| 0.8.1 | 2026-11-11 | RELEASE-104 | Invalid-record errors name the field, limit or rule; edit-content of decisions says the generated index is stale. | DL228 |
| 0.8.0 | 2026-11-11 | RELEASE-96 | Full Progress embeds a window of the registry (open tasks, plus Live and Dropped tasks changed within 14 days), minified, with omitted and full_registry (ARTIFACTSPEC R5.9). Older Live rows are one count line in Live or built, not an Earlier fold (R6.3). Checklist and feature-list cells no longer carry data-label; the narrow-box CSS labels columns by position. | AR69 |
| 0.7.0 | 2026-11-10 | RELEASE-86 | The artifacts plugin is part of luismc-docs (files moved, skills renamed to luismc-docs:<skill>); the record defaults to docs/project when nothing says (D182). | DS219 |
| 0.6.0 | 2026-11-10 | RELEASE-84 | The ledger and ci-runs readers warn in check and pending when the file's schema is missing or newer than the reader knows. | DL173 |
| 0.5.0 | 2026-11-09 | RELEASE-71 | pending --refresh renders first, so mark-published accepts the publish copy; the task-status-update skill lists the phase names agents, join, ci, merge (AR67, AR68).<br>Adds R5.15 and R5.16: pending --refresh renders first, and the phase flag in the status skill. | AR67, DS203 |
| 0.4.2 | 2026-11-07 | RELEASE-63 | A release with no Expected and no timed phases is headed RELEASE-<n> · not scheduled (R5.46). | AR66 |
| 0.4.1 | 2026-11-07 | RELEASE-59 | The stop hook no longer leaves state temp files behind.<br>The hourly Full Progress publish applies only while work is open (Running, Waiting or Needs you).<br>the mark-published refusal names the steps in order and the hook says to change statuses before pending<br>--expected accepts DD Mon HH:MM and stores DD Mon ~HH:MM<br>Expected is optional on To do and On hold and shows Not scheduled; Running and Waiting need one | AR60, AR61, AR63, AR64, AR65 |
| 0.4.0 | 2026-11-05 | RELEASE-45 | A UserPromptSubmit hook (hook_turn_start.py) stamps the turn start per session; the Stop hook plan-rows check looks only at reports under docs/work/ changed after that stamp, and falls back to the 2-hour window when there is none.<br>plan_rows_check.py lists plan rows and audit findings that have no task; the task key is `<tag>#<id>` in the task detail; the Stop hook runs the check for a report written in the turn and blocks the end of the turn while rows are untasked.<br>The plan-rows check counts a numbered row only under a heading that starts with Plan, Proposed, Proposals or Findings. | DSY146, DSY99, DU11 |
| 0.3.1 | 2026-11-04 | RELEASE-42 | Hooks and helpers fixed after the plugin review: deferred publishes are not asked for, queue writes are locked, DD Mon dates take the nearest year, after-command parsing reads quotes and exit codes correctly, merged catch-up respects open PRs, far-past Expected is not overdue, 29 Feb parses. | AR59 |
| 0.3.0 | 2026-11-04 | RELEASE-41 | A release takes its next number past the delivery ledger; --release N sets or corrects a number; --phase accepts a phase that crosses midnight; the release-label check gives the exact fix when the ledger knows the number. | AR56 |
| 0.2.3 | 2026-11-04 | RELEASE-40 | A release's Expected follows its last phase when --expected is not given (R5.11). | AR55 |
| 0.2.2 | 2026-11-04 | RELEASE-39 | Full Progress names a release by its stored number; the release timeline axis labels no longer overlap. | AR54 |
| 0.2.1 | 2026-11-04 | RELEASE-38 | CI runs section: one Where chip, Now chip, per-job waterfall rows, new summary wording. | DL38 |
| 0.2.0 | 2026-11-04 | RELEASE-37 | Full Progress draws a foldable CI runs section from .delivery/ci-runs.json (R5.14, ARTIFACTSPEC R5.51, D48). | DL31 |
| 0.1.5 | 2026-11-02 | RELEASE-34 | The artifact-prune test reads the prune script and workflow from luismc-delivery templates after the move. Behaviour is unchanged. | DL15 |
| 0.1.4 | 2026-11-01 | RELEASE-30 | The end-of-turn hook asks about background work once per marker, and a background watcher (delivery or CI watch script) does not count as work (AR52, AR53). | AR52 |
| 0.1.3 | 2026-11-01 | RELEASE-27 | The end-of-turn hook reads pending in process (one Python start less per turn). The session-start catch-up skips gh when no task is open. What the hooks ask for does not change. | DS168 |
| 0.1.2 | 2026-11-01 | RELEASE-25 | ARTIFACTSPEC section 8 lists the three registered hooks and marks the before-command hook retired (AR50).<br>The artifacts record refuses a manifest file name that is not a plain [a-z0-9-]+.html name inside the record folder (audit F1). | DS152, DS153 |
| 0.1.1 | 2026-11-01 | RELEASE-22 | Wording pass; requirements and IDs unchanged. Added claude/plugins/artifacts/references/artifactspec.md to the code mapping. | DS142 |
