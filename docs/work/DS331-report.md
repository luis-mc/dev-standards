# DS331 report: setup skills, audits and agents plugins

Status: in progress.

## Applied

- **D351 split the two skills.** `claude-setup/SKILL.md` 960 -> 464 lines. `tech-stack-setup/SKILL.md` 794 -> 392 lines. New files: claude-setup `references/offers.md` (76), `settings.md` (109), `plugins.md` (113), `rules-and-delivery.md` (140), `report.md` (46), `effort-drift.md` (60); tech-stack-setup `references/phase-7-generate.md` (159), `mode-2-conformance.md` (201), `catalog-and-tooling.md` (64). Each moved block is verbatim; SKILL.md keeps a stub that says when to read the file. A line diff shows only the pointer lines changed ("above"/"below" now name the file). Tests now read SKILL.md plus `references/*.md`: `test_claude_setup_plugins.py`, `test_project_setup_fixes.py`, `test_questions_stop.py`, `test_dl334_pr_allow_rules.py`, `test_dl423_setup_findings.py`, `test_model_profiles.py` (its mutants edit the moved text where it now lives), `test_ds322_no_spec_version.py` (now also scans the references). No check deleted. Note: `DS331-skill-split-project-setup.md`.

## Not applied

## Not mine

## Tests run
