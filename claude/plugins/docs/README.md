# luismc-docs

The documentation standard for every project, to **DOCSPEC** (`references/docspec.md`). It is generic: nothing in it belongs to one project.

| Part | What it does |
|---|---|
| `docs-setup` | Lay out `docs/` (overview, features, design-system, architecture, guides, reference, project); move an existing repo with `git mv` and link rewriting (dry run by default); move the artifacts record to `docs/project` |
| `feature-spec-new` | Write `docs/features/<feature>/spec.md` from the template: why / what / how, requirements, visuals, for product and engineering readers |
| `docs-index` | Build `docs/index.html` (offline, search, feature index by app and topic, gaps), `docs/_site/`, `features/index.md`, `decisions.md`, `docs-map.json`, `llms.txt` |
| `docs-check` | Links, `Source:` lines, front matter, version tables, generated files and reference, code-to-doc map, `docs/work` guard, UX rules, freshness |
| `design-system-setup` | Create `docs/design-system/` (README with the order of work, `next-version/` with rules, components, tokens, words, changes and an offline gallery); promote `next-version` to read-only `v1`, `v2` ... only with a recorded owner approval; guard-test templates per stack (DOCSPEC §15); opt-in shared component templates for React and TypeScript: `DatePicker`, `TimePicker` (h, hm, hms) and `NumberKeypad` (`design_system.py components`, R15.10), with their words in `content.md` and drawings in the gallery; starter rule UX-56 and the kit's raw-inputs guard ban native date, time and number inputs (R15.11) |
| `docs-note` | One-line change notes; the fold, on the default branch after the release merges, writes one version row per doc |
| `feature-artifact-new`, `full-progress-artifact-new`, `project-artifact-check`, `task-add`, `task-status-update` | The project record and artifacts, to ARTIFACTSPEC (`references/artifactspec.md`): a feature artifact per feature, one Full Progress artifact, a task registry, by `scripts/project_artifacts.py` |
| `spec-new`, `spec-check` | Write a normative spec with IDed requirements; check its numbering and references |
| Hooks | SessionStart hands the agent the docs rule and the artifacts rule; Stop warns when mapped code changed without docs, keeps Full Progress published and blocks on untasked plan rows (ARTIFACTSPEC R8.21); UserPromptSubmit stamps the turn start (R8.20). The docs hooks are opt-in with `docs/docs.json` and only warn. The artifacts hooks queue status events and never run a git or gh write |

Bundled: `vendor/mermaid.min.js`, Mermaid 11.4.1 from the npm package `mermaid@11.4.1` (MIT, `vendor/LICENSE-mermaid`). `docs_index.py` uses it by default (`--mermaid PATH` and `fetch-mermaid` override).

Scripts (`scripts/`, Python standard library only): `docs_setup.py`, `docs_index.py`, `docs_fold.py`, `docs_check.py`, `docs_work.py`, `design_system.py`, `docs_lib.py`, `hook_stop.py`, `hook_session_start.py`, and for the artifacts `project_artifacts.py`, `render_artifacts.py`, `artifact_*.py`, `publish_hourly.py`, `hook_after_command.py`, `hook_end_of_turn.py`, `hook_session_start_artifacts.py`, `hook_turn_start.py`, `plan_rows_check.py`. Tests: `python3 -I -m unittest discover -s claude/plugins/docs/tests`. The artifacts, design-system guard and `spec_check` suites in `tests/` run on their own, for example `python3 -I claude/plugins/docs/tests/test_render_artifacts.py`.

Install: `claude plugin install luismc-docs@dev-standards --scope project`. First use in a repo: `python3 <plugin>/scripts/docs_setup.py migrate` (plan), then `--apply`, set `apps` and `topics` in `docs/docs.json`, `docs_index.py build`, `docs_check.py`.


Settings live in `docs/docs.json`: `apps`, `topics`, `record_dir` (default `docs/project`), `default_branch`, `stale_days` (90), `binding`, `code_roots`, `generated_reference`.

## Trust

`docs/docs.json` is code: its `generated_reference` commands run through a shell when `docs_check.py` runs (it prints each one first; `--no-reference` skips them). Trust that file only after review.
