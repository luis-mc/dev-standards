# claude-setup: the end of the step 5 report

Part of the `claude-setup` skill. Read it in step 5, after **Left for you**.

### What you can do now — end of step 5

Under the heading **What you can do now**, list the commands and features each
plugin that is now enabled gives. One line each, with a one-line example. List
only the plugins that are enabled in this project.

| Plugin | What it gives now | Example |
|---|---|---|
| `luismc-project-setup` | `/luismc-project-setup:claude-setup`, `tech-stack-setup`, `auth-setup` | `/luismc-project-setup:claude-setup status` shows what is set |
| `luismc-docs` | `/luismc-docs:docs-check`, `docs-index`, `docs-note`, `docs-setup`, `feature-spec-new`, `design-system-setup`, `spec-new`, `spec-check`, `feature-artifact-new`, `full-progress-artifact-new`, `project-artifact-check`, `task-add`, `task-status-update` | `/luismc-docs:docs-check` checks links and freshness; `/luismc-docs:task-add` adds a task to the project record; `/luismc-docs:spec-new` interviews you and writes a spec |
| `luismc-delivery` | the delivery guard rails and ledger, `/luismc-delivery:delivery-ci-setup` | `/luismc-delivery:delivery-ci-setup` sets up CI and runners |
| `luismc-audits` | `/luismc-audits:security-audit`, `compliance-audit`, `performance-audit` | `/luismc-audits:security-audit` ranks security findings |
| `luismc-agents` | the `architect` agent for hard design calls | ask the `architect` agent to compare two designs |
| `luismc-transcript-folds` | long diffs and shell commands fold to one line; chords `ctrl+x d` and `ctrl+x f` | press `ctrl+x d` to toggle syntax highlighting |

Add the model split (Sonnet by default, Opus by `/model` for planning only;
`/model` switches the current session now) and, for each offer that ran, what it now enforces.
Add one line on `opusplan`: `/model opusplan` plans on Opus and builds on
Sonnet, useful for planning a multi-file feature. It is off by default because
each switch re-reads the whole context on the new model. Never set it.

### Enforcement report — after "Left for you"

Then one line per plugin: its level and, when it does not block yet, the
step number in "Left for you" that fixes it. Levels: `blocks in session`, `blocks merge`, `warns`, `on demand`,
`not enforced`, `missing`. Use these facts: delivery blocks in session (warns in
warn mode; blocks merge only with branch protection); docs warns (Stop hook) and
blocks merge once the CI check is required; design system warns until the guard
tests run in CI and v1 is approved; project record is active at turn end;
specs are not enforced until spec-check runs in CI; repo gates block through
their git hooks and CI, or are missing; audits are on demand. Example:

```
Enforcement after claude-setup
  delivery       blocks in session   merge not protected: step 4
  docs           warns               make dev-standards.yml a required check: step 4
  design system  warns               v1 not approved yet: step 2
  project record active              Full Progress published at turn end
  specs          not enforced        no spec files found
  repo gates     missing             step 3 (held for PC load)
  audits         on demand           -
```
