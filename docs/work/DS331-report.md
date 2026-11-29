# DS331 report: setup skills, audits and agents plugins

Status: in progress.

## Applied

- **D351 split the two skills.** `claude-setup/SKILL.md` 960 -> 464 lines. `tech-stack-setup/SKILL.md` 794 -> 392 lines. New files: claude-setup `references/offers.md` (76), `settings.md` (109), `plugins.md` (113), `rules-and-delivery.md` (140), `report.md` (46), `effort-drift.md` (60); tech-stack-setup `references/phase-7-generate.md` (159), `mode-2-conformance.md` (201), `catalog-and-tooling.md` (64). Each moved block is verbatim; SKILL.md keeps a stub that says when to read the file. A line diff shows only the pointer lines changed ("above"/"below" now name the file). Tests now read SKILL.md plus `references/*.md`: `test_claude_setup_plugins.py`, `test_project_setup_fixes.py`, `test_questions_stop.py`, `test_dl334_pr_allow_rules.py`, `test_dl423_setup_findings.py`, `test_model_profiles.py` (its mutants edit the moved text where it now lives), `test_ds322_no_spec_version.py` (now also scans the references). No check deleted. Note: `DS331-skill-split-project-setup.md`.
- **D350 shorter descriptions.** Characters, old -> new: tech-stack-setup 706 -> 286, claude-setup 1107 -> 295, auth-setup 543 -> 275, security-audit 367 -> 239, compliance-audit 409 -> 277, performance-audit 659 -> 291, architect agent 470 -> 288. No escaped angle brackets; no `disable-model-invocation`. The claude-setup asset `Explore.md` (179) was already short. Notes: `DS331-short-descriptions-{project-setup,audits,agents}.md`.
- **D353 owner values.** The three hard-coded uses of the marketplace repository (now in `references/settings.md` and `references/plugins.md`) are replaced. "Marketplace entry" reads the source at run time: first `~/.claude/plugins/known_marketplaces.json`, then `claude plugin marketplace list`, then the documented fallback, stated once. The CI offer takes the repo from the same source. Note: `DS331-marketplace-source-project-setup.md`.
- **D352 hook shell.** The official hooks reference lists `shell` (`"bash"` or `"powershell"`) as a command hook field, and the plugin reference says a hooks file uses the settings hook shape and names `shell` for hooks files. The one command hook in `hooks/hooks.json` now has `"shell": "bash"`. Note: `DS331-hook-shell-project-setup.md`.
- **D364 replaced docs.** STACKSPEC section 16: "Archive: DOCSPEC R2.7" becomes "A replaced doc is deleted, not archived; git keeps its history. A product needs no `docs/archive/` folder." No ID or section number moved. No setup skill or asset in my paths creates or requires `docs/archive/` (grep found none). Notes: `DS331-replaced-docs-stackspec.md` (minor), `DS331-replaced-docs-project-setup.md`.
- **D369 promotion reason.** STACKSPEC section 20 and the tech-stack-setup "Editing STACKSPEC" list: promoting a `CHOICE` is always major, because a promotion always grades products that were conforming. Note: `DS331-promotion-reason-stackspec.md`.
- **D368 one question-rules file.** Deleted `claude-setup/assets/.claude/rules/clarifying-questions.md`. `references/rules-and-delivery.md` now copies `<luismc-delivery>/rules/clarifying-questions.md` for a user-level target, found from `installPath` in `~/.claude/plugins/installed_plugins.json` or `claude plugin list`; when that plugin is not installed it skips the file and says so in the step 5 report. Step 4 verification updated. `test_questions_stop.py` no longer reads the asset; it now fails if the asset comes back and checks the new install text. The equality test lives in the delivery plugin (see Not mine). Note: `DS331-one-question-rule-project-setup.md`.

## Not applied

## Not mine

- `claude/plugins/docs/references/docspec.md` R2.7 still says `docs/archive/` holds superseded docs, and R4.3 and R15.1 point to it. D364 needs the same change there (docs plugin, not mine). Suggested R2.7 text: "**R2.7** — A replaced doc is deleted. Git keeps its history. Nobody cites a deleted doc as a rule." R4.3 `retired` and R15.1's old design-system versions would then delete instead of move.
- D368, `claude/plugins/delivery/tests/test_questions.py`: delete the constant line
  `ASSET = PLUGIN.parent / "project-setup/skills/claude-setup/assets/.claude/rules/clarifying-questions.md"`
  and delete the whole test method `test_setup_asset_is_the_plugin_copy` (the two-file equality test). Without this the suite fails: the asset is gone.
- D368, `claude/plugins/delivery/tests/test_rule_tags.py`: in `EXPECTED`, delete the line
  `    "claude/plugins/project-setup/skills/claude-setup/assets/.claude/rules/clarifying-questions.md",`
  Without this the suite reports an expected rule file missing.

## Tests run
