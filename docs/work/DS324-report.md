# DS324 report: feature doc fixes

Status: done.

Source: `origin/DS312-feature-spec-review:docs/work/DS312/features.md`.

Default check (RF-C4): ARTIFACTSPEC R4.37 resolves the record folder in an order. When nothing is set, the folder is `docs/project`. The review's "default `docs/artifacts`" is only the value when `.claude/artifacts.json` exists without `record_dir`. The fixes write `docs/project` as the default.

## Applied

Overview and guides (commits "overview fixes", "guide fix"):

| ID | File | Old | New |
|---|---|---|---|
| RF-A1 | `docs/overview/system.md` | "The orchestrator joins branches into a release, opens one ready pull request and merges at green CI." | "The orchestrator joins branches into a release and opens one ready pull request. The watcher merges it at green CI (or the owner, in `manual` mode)." |
| RF-A3 | `docs/overview/quality.md` | "**No git writes by plugins.** Plugins do not commit, push or merge. The project does that when it chooses." | "**No git writes by hooks.** Hooks and the docs plugin never commit, push or merge. They write files in the working tree. The delivery watcher pushes and merges per `merge_mode`." |
| RF-C1 | `docs/overview/system.md` | "the marketplace lists eight plugins"; nodes `art[artifacts]`, `spc[specs]`, edges `specs --> art`, `art -->\|renders\| rec`, `art -->\|publishes\| cai` | "the marketplace lists six plugins"; node `docs[docs<br/>with the artifacts and specs parts]`; the two nodes and `specs --> art` removed; `docs -->\|renders\| rec`, `docs -->\|publishes\| cai` |
| RF-C2 | `docs/overview/glossary.md` | "ARTIFACTSPEC, DOCSPEC, STACKSPEC, AUTHSPEC. DELIVERYSPEC sits in `docs/architecture/`." | "ARTIFACTSPEC, DOCSPEC, STACKSPEC, AUTHSPEC, DELIVERYSPEC." |
| RF-C4, RF-G2 | `docs/overview/glossary.md` | record: "...a manifest, a task registry and content. \| `docs/project/`"; feature artifact: "`docs/project/feature-<slug>.html`" | record: "...content. They live in the folder `record_dir`. \| `record_dir`; `docs/project/` in this repository"; feature artifact: "`<record_dir>/feature-<slug>.html`" |
| RF-C8 | `docs/overview/quality.md` | "The watcher reports it, repairs the runner and reruns the CI." | "The CI watch warns when a job waits with no online runner for its labels (delivery-speed R5.6)." (R5.6 names `join.py` and `ci_watch.py`, not the watcher, so the review's wording was adjusted.) |
| RF-S10 | `docs/overview/apps.md` | "Since DS219 it also holds what `luismc-artifacts` and `luismc-specs` did." | "luismc-docs also holds the project record and artifacts and the spec skills." |
| RF-G1 | `docs/overview/glossary.md` | (no role rows) | rows added: task agent, orchestrator, watcher ("The delivery plugin's watcher script, `delivery_watch.py`. It pushes trains and merges. It is the only merger.") |
| RF-G3 | `docs/overview/glossary.md` | change note where: "`docs/architecture/changes/`" | "`features/<feature>/changes/` for a feature spec, `docs/architecture/changes/` for a shipped spec or plugin" |
| RF-G4 | `docs/overview/glossary.md` | (no rows) | rows added: carrier ("The pull request that takes a release to `main`..."), cargo ("The task branches joined into a train, and their tasks."), rides ("A task rides another task when it has no release of its own and ships with that task's release.") |
| RF-S6 | `docs/guides/removed-delivery-ids.md` | "Records of the past are not checked: `docs/archive/`, `docs/work/`, ..." | "Records of the past are not checked: `docs/work/`, ..." |
| brief | `.gitignore` | (absent) | `.claude/plugin-versions.json` |

Feature specs (commit "feature spec fixes"; one `DS324` patch note in each spec's `changes/`):

| ID | File | Old | New |
|---|---|---|---|
| RF-A2 | f/ps R5.24 | "agents may open pull requests, mark them ready and edit their title and description. Issues, comments, reviews, email and messages stay drafts, and merging stays the owner's." | "an agent may open pull requests and edit their title and description. Who opens a ready PR is DL-08; who merges is DL-03. Issues, comments, reviews, email and messages stay drafts." |
| RF-D2 | f/lc R1.3 | "The updater passes the conformance runner (LC-3 to LC-7, LC-25, LC-26, LC-28)." | "See delivery-speed R5.27 (LC-3 to LC-7, LC-25, LC-26, LC-28)." |
| RF-D2 | f/lc R1.4 | "Each target in `targets` that the pull request affects passes its lane (DL-125); a target it does not affect is proven by a pass record from the default branch. A path that maps to no target runs every target. Each target lists..." | "See delivery-speed R5.29 (DL-125). Each target lists..." (the lane list, LC-32 and the `targets` sentence stay: R5.29 does not hold them) |
| RF-D2 | f/lc R1.6 | "An opt-out names an owner decision, a reason and a review date; past the date the check fails again (LC-27)." | "See delivery-speed R5.30 (LC-27)." |
| RF-D2 | f/del R5.82 | "A pull request proves only the targets its changes affect (DS269, DL-125)." | "Implements DL-125 (DS269)." |
| RF-D3, RF-C9 | f/dsp plan table | DL2, DL5, DL6, DL8, DL9 restated R5.2, R5.4, R5.5, R5.7, R5.8; DL8 "At the end of each train, the log is appended..." | DL2 "**Quick join check.** See R5.2."; DL5 "See R5.4."; DL6 "See R5.5. CI finishes on pass or fail, so fix forward works. A train is abandoned when its ready PR closes unmerged. Late branches ride the next train."; DL8 "See R5.7. The deploy step adds live."; DL9 "See R5.8." DL1, DL4, DL7 keep their text (it holds detail not in R5) and end "Rule: R5.1 / R5.3 / R5.6." Rows and the "Settled by" column stay. |
| RF-S11 | f/dsp DL1 | "tech-stack-setup adds `docs/artifacts/**`" | "tech-stack-setup adds `<record_dir>/**`" |
| RF-D4 | f/del R5.8 | "the watcher cancels CI runs that a newer push replaced." | "the watcher cancels CI runs that a newer push replaced, per delivery-speed R5.24." |
| RF-D5 | f/dsp R5.7 | "The log is off by default (the delivery feature's R5.32)." | "The switch is the delivery feature's R5.32." |
| RF-D6, RF-C4 | f/del R5.84 | "A fold takes only the notes of the named release (DS274, DL-128). `change_notes.py fold --release RELEASE-n` reads the project record (`docs/project/registry.json`) and folds a note only when the task in its file name (`<task-id>-<slug>.md`) belongs to release n. A note whose task the record does not know, or no readable record, folds as before. `--all` folds every note." | "Implements DL-128 for `change_notes.py` (DS274). The record is `<record_dir>/registry.json` (default `docs/project`, ARTIFACTSPEC R4.37). The task is the one in the note's file name (`<task-id>-<slug>.md`)." |
| RF-D6, RF-C4 | f/docs R5.27 | "`docs_fold.py fold --release RELEASE-n` folds only the notes whose task belongs to release n in the project record (`docs/project/registry.json`: ...). A note whose task the record does not know, or no readable record, folds as before; `--all` folds every note. `pending` is unchanged (DS274, DL-128)." | "Implements DL-128 for `docs_fold.py` (DS274). The record is `<record_dir>/registry.json` (default `docs/project`, ARTIFACTSPEC R4.37). `pending` is unchanged." |
| RF-C4 | f/art section 1 | "keeps one record of a project's work in `docs/artifacts/`" | "keeps one record of a project's work in the folder `record_dir` (default `docs/project`, ARTIFACTSPEC R4.37)" |
| RF-C4 | f/art section 2 | "The project keeps its record in `docs/artifacts/`." | "The project keeps its record in `<record_dir>`." |
| RF-C4 | f/art R5.2 | "`docs/artifacts/registry.json`" | "`<record_dir>/registry.json`" |
| RF-C4 | f/art diagram | `rec[(docs/artifacts)]` | `rec[(record_dir)]` |
| RF-S5 | f/art, f/tc front matter | `artifact: feature-project-artifacts-standard.html`; `artifact: feature-test-and-validation-cost.html` | lines removed |
| RF-S7 | f/del R5.83 | "The report `docs/work/DS270-report.md` lists what is enforced and what is advice (...)" | "The DS270 task listed what is enforced and what is advice (...)" |
| RF-S8 | f/del section 9 | "For the shared scripts see `docs/guides/testing.md`." | "The shared script tests are in `claude/plugins/delivery/tests/`." |
| RF-S9 | f/art section 12 | "The plugin is part of `luismc-docs` since DS219. ... of its own (moved from `scripts/artifacts/` in DS304)." | "The skills live in `claude/plugins/docs/skills/`; the script is `scripts/project_artifacts.py`. ... of its own." |
| RF-S10 | f/docs section 1 | "Since DS219 it also holds what `luismc-artifacts` and `luismc-specs` did: the project record and artifacts ... Those two plugins left the marketplace. Their skills are `luismc-docs:<skill>` now." | "It also holds the project record and artifacts ..." (last two sentences removed) |
| RF-S10 | f/specs section 1 | "carries two spec skills (the old `luismc-specs` plugin was merged into it in DS219; the skill names are `luismc-docs:spec-new` and `luismc-docs:spec-check`)." | "carries two spec skills, `luismc-docs:spec-new` and `luismc-docs:spec-check`." |
| RF-G1 | f/del R13.42, R13.54, R13.55, R13.56 | "The watcher is the session that opened the run"; "**The watcher.** The fallback is started by a **watcher**"; "the watcher may start the fallback"; "The watcher posts `error`"; "the watcher says \"fallback paused" | "The fallback starter is ..."; "**The fallback starter.** The fallback is started by a **fallback starter**"; "the fallback starter may start ..."; "The fallback starter posts ..."; "the fallback starter says ..." |
| RF-M14 | f/del R5.88 | "(DS287, owner decisions relayed by crsp 27 Nov: carried jobs may merge; ...)" | "(DS287, owner decisions of 27 Nov: carried jobs may merge; ...)" No decision ID exists for these three answers (the only DS287 decision, D321, is about main-push carry), so the short name is deleted and the decisions stay. `CRSP_` is unchanged. |

## Not applied

| ID | Reason |
|---|---|
| RF-D1 | later: churn medium |
| RF-D7, RF-D8, RF-D9 | not mine: `README.md` (RF-D8 also `claude/plugins/delivery/README.md`) |
| RF-A2 (asset and skill parts) | not mine: `claude/plugins/project-setup/skills/claude-setup/assets/.claude/rules/agents-and-integration.md`, `claude/plugins/project-setup/skills/claude-setup/SKILL.md` |
| RF-C3 | decision: points to RF-B1 (Feature boundaries) |
| RF-C4 (README part) | not mine: `README.md` |
| RF-C5 | not mine: `README.md` |
| RF-C6 | decision |
| RF-C7 | later (runner pool text; also decision) |
| RF-C10 | not mine: `claude/plugins/delivery/README.md` |
| RF-C11 | not mine: `README.md` |
| RF-S1 | later (runner pool text; also decision) |
| RF-S2, RF-S3, RF-S4 | later (the brief groups RF-S1 to RF-S4 to ship later) |
| RF-S12, RF-S13 | not mine: `README.md` |
| RF-G1 (AGENTS.md part) | not mine: `AGENTS.md` (glossary and f/del parts applied) |
| RF-G5 | decision: points to RF-B1 |
| RF-B1, RF-B2, RF-B3 | decision (Feature boundaries section is out of scope) |
| RF-M1 to RF-M13 | later: Minimal rule set section is out of scope (RF-M3, RF-M13 also decision) |
| RF-O1 to RF-O8 | later: Open-source reader view section is out of scope |
| RF-N1 | decision |

## Checks run

- `python3 claude/plugins/docs/scripts/docs_check.py`: 1 error, 0 warnings. The error is `G1 docs/features/index.md: generated file is stale`. It is expected: the join rebuilds generated files. T2 was skipped (shallow clone).
- No tests: docs text only. No mutation runs, no Docker, no workflows started.

READY
