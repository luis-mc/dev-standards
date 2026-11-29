# DS339 report: one home per rule, STACKSPEC and AUTHSPEC

Status: done.

## Applied

Owner decision D359. The review reports (`review/stack.md`, `review/auth.md`, `review/features.md`) list no pair between these five feature specs and STACKSPEC or AUTHSPEC. Their pairs are inside the shipped specs, or with skills and audit skills, and those files are not mine. I read the five specs myself and found these duplicates.

`docs/features/project-setup/spec.md`:

| Row | Before | Now held by |
|---|---|---|
| R5.3 | "records the STACKSPEC version claimed and the vendor choices. It does not copy either spec into the project." | STACKSPEC §18 items 1 and 2 (the profile's content) and §2.1 (no copy). The row keeps the skill's job: write the profile, copy neither spec. AUTHSPEC has no no-copy rule, so the row still states that part. |
| R5.10 | "Every skill's `model:` and `effort:` front matter matches its row in `assets/model-profiles.json`." | models R5.1 (same rule). The row keeps the file name. |
| R6.2 | "medium effort for every model ... The profile table is the one place that sets it." | models R5.2 (medium for every profile) and the models intro ("`model-profiles.json` sets the default in one place"). |
| Design bullet (CHOICE) | "A choice is reported as recorded or unrecorded, never as violating." | STACKSPEC §0.2. |

`docs/features/audits/spec.md`: R5.4 second sentence (front matter matches the profile row) now cites models R5.1. The `opus`/`medium` part stays: it is this plugin's own value.

Notes: `docs/features/project-setup/changes/DS339.md` and `docs/features/audits/changes/DS339.md` (patch), written with `docs_fold.py note`.

Kept as is, on purpose:
- project-setup R5.1, R5.2, R5.4 to R5.9, R5.11 to R5.27, R6.1: skill, hook and check behaviour. Their home is this feature spec (DS339 brief). STACKSPEC has no text for R5.22 (`--locked`, toolchain pin), R5.23 (Node version) or R5.25 (secret-shaped names).
- project-setup R5.24 restates DELIVERYSPEC DL-73. It already cites DL-73, DL-08 and DL-03, and DELIVERYSPEC is not in this task's scope.
- models, agents, transcript-folds: no duplicate of a shipped spec or another feature spec worth changing. agents R5.2 (architect at medium) overlaps a clause of models R5.2; the agents spec is the home of its own agent, so both stay.
- STACKSPEC and AUTHSPEC: not changed. No rule moved into them: no feature-spec rule binds projects.

## Not applied

- No conflicting pair found, so none is left open.

## Not mine

None.

## Tests run

- `spec_check.py` on STACKSPEC and AUTHSPEC: 0 errors, 0 warnings.
- `tools/authspec_check.py ... --route-map tools/route-ratelimit-map.json`: 0 errors, 0 warnings. AUTHSPEC not changed, so the ceiling constant is unchanged.
- `docs_check.py`: 0 errors, 0 warnings (T2 skipped: shallow clone).
- project-setup suites as spec-lint runs them (test_preflight, test_model_profiles, test_claude_setup_plugins, test_check_stack_rust, test_questions_stop, test_dl263_ci_pin, test_project_setup_fixes, test_setup_pattern, unittest discover), and delivery `test_rule_tags.py`: all pass.
- `tools/plugin_smoke.py`: 6 plugins, 0 failed.

READY
