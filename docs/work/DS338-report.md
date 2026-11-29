# DS338 report: one home per rule, DOCSPEC and ARTIFACTSPEC

Status: in progress (docs spec and D367 done; artifacts spec next).

## Applied

### docs feature spec against DOCSPEC (commit af162c9)

Each row below keeps its ID and now cites the shipped ID that holds its rule:

| Feature row | Now held by |
|---|---|
| R5.1 | DOCSPEC R9.1 to R9.3 |
| R5.2 | DOCSPEC R9.3 |
| R5.3 | DOCSPEC R9.7 |
| R5.4 | DOCSPEC R9.6 |
| R5.5 | DOCSPEC R6.1 to R6.3 (row keeps "output is deterministic", a test-held property) |
| R5.6 | DOCSPEC R6.7 |
| R5.7 | DOCSPEC R6.3 |
| R5.8 | DOCSPEC R7.1, R7.2 (row keeps the tool's refusals) |
| R5.9 | DOCSPEC R7.3, R7.4 |
| R5.9a | DOCSPEC R7.8 (new, moved from the row) |
| R5.10 | DOCSPEC R8.1 |
| R5.11 | DOCSPEC R8.2 |
| R5.11b | DOCSPEC R7.9 (new, moved from the row) |
| R5.12 | DOCSPEC R10.2, R10.3 |
| R5.13 | DOCSPEC R8.7 |
| R5.14 | DOCSPEC R15.10 |
| R5.15 | DOCSPEC R15.11 |
| R5.21 | DOCSPEC R15.13, R15.14 (row keeps the `lifecycle_check.py` commands, which DOCSPEC does not name) |
| R5.22 | DOCSPEC R15.15 |
| R5.23a | DOCSPEC R15.22 to R15.24 |
| R5.24 | DOCSPEC R15.25 |
| R6.1 | DOCSPEC R12.4 |
| R6.2 | DOCSPEC R8.4 |

Files: `claude/plugins/docs/references/docspec.md` (R7.8, R7.9 added after R7.7), `docs/features/docs/spec.md`, notes `docs/architecture/changes/DS338-one-home-docspec.md` and `docs/features/docs/changes/DS338.md`.

No conflict was found in these pairs: each row agreed with its DOCSPEC text.

### D367 label (commit 34741fb)

`CI_KINDS['pool']` in `render_artifacts.py` is `Runner pool`. `test_render_artifacts.py` (2 asserts), ARTIFACTSPEC R5.51 example and the artifacts feature spec line follow. The rendered record pages hold no `Linux pool` chip (only the `.ci-tag-pool` CSS), so no page changes. Note: `docs/architecture/changes/DS338-runner-pool-label.md`.

## Not applied

- docs R5.11a (T2 date method), R5.16 to R5.20, R5.23, R5.25, R5.26: no DOCSPEC twin. They describe what the plugin draws or ships, so they stay in the feature spec.
- docs R5.23a names LC-34 with UX-69. DOCSPEC R15.24 does not list LC-34. Left as is; a candidate for DOCSPEC R15.24 later.

## Not mine

- `docs/guides/shared-self-hosted-runners.md:23`: old "- **Where** is the runner kind and name: Linux pool, Windows service, GitHub-hosted, Claude cloud." new "- **Where** is the runner kind and name: Runner pool, Windows service, GitHub-hosted, Claude cloud." (D367)

## Tests run

- `spec_check.py` (default set) and on docspec.md: 0 errors (docspec: 1 warning, as before).
- `docs_check.py`: 0 errors, 0 warnings. `docs_fold.py check --config tools/change-notes.json`: ok.
- `test_render_artifacts.py`: 163 passed, 0 failed.
