# DS331 report: setup skills, audits and agents plugins

Status: done. Eight decisions applied, one commit each, on `DS331-setup-skills`.

## Applied

- **D351 split the two skills.** `claude-setup/SKILL.md` 960 -> 464 lines. `tech-stack-setup/SKILL.md` 794 -> 392 lines. New files: claude-setup `references/offers.md` (76), `settings.md` (109), `plugins.md` (113), `rules-and-delivery.md` (140), `report.md` (46), `effort-drift.md` (60); tech-stack-setup `references/phase-7-generate.md` (159), `mode-2-conformance.md` (201), `catalog-and-tooling.md` (64). Each moved block is verbatim; SKILL.md keeps a stub that says when to read the file. A line diff shows only the pointer lines changed ("above"/"below" now name the file). Tests now read SKILL.md plus `references/*.md`: `test_claude_setup_plugins.py`, `test_project_setup_fixes.py`, `test_questions_stop.py`, `test_dl334_pr_allow_rules.py`, `test_dl423_setup_findings.py`, `test_model_profiles.py` (its mutants edit the moved text where it now lives), `test_ds322_no_spec_version.py` (now also scans the references). No check deleted. Note: `DS331-skill-split-project-setup.md`.
- **D350 shorter descriptions.** Characters, old -> new: tech-stack-setup 706 -> 286, claude-setup 1107 -> 295, auth-setup 543 -> 275, security-audit 367 -> 239, compliance-audit 409 -> 277, performance-audit 659 -> 291, architect agent 470 -> 288. No escaped angle brackets; no `disable-model-invocation`. The claude-setup asset `Explore.md` (179) was already short. Notes: `DS331-short-descriptions-{project-setup,audits,agents}.md`.
- **D353 owner values.** The three hard-coded uses of the marketplace repository (now in `references/settings.md` and `references/plugins.md`) are replaced. "Marketplace entry" reads the source at run time: first `~/.claude/plugins/known_marketplaces.json`, then `claude plugin marketplace list`, then the documented fallback, stated once. The CI offer takes the repo from the same source. Note: `DS331-marketplace-source-project-setup.md`.
- **D352 hook shell.** The official hooks reference lists `shell` (`"bash"` or `"powershell"`) as a command hook field, and the plugin reference says a hooks file uses the settings hook shape and names `shell` for hooks files. The one command hook in `hooks/hooks.json` now has `"shell": "bash"`. Note: `DS331-hook-shell-project-setup.md`.
- **D364 replaced docs.** STACKSPEC section 16: "Archive: DOCSPEC R2.7" becomes "A replaced doc is deleted, not archived; git keeps its history. A product needs no `docs/archive/` folder." No ID or section number moved. No setup skill or asset in my paths creates or requires `docs/archive/` (grep found none). Notes: `DS331-replaced-docs-stackspec.md` (minor), `DS331-replaced-docs-project-setup.md`.
- **D369 promotion reason.** STACKSPEC section 20 and the tech-stack-setup "Editing STACKSPEC" list: promoting a `CHOICE` is always major, because a promotion always grades products that were conforming. Note: `DS331-promotion-reason-stackspec.md`.
- **D368 one question-rules file.** Deleted `claude-setup/assets/.claude/rules/clarifying-questions.md`. `references/rules-and-delivery.md` now copies `<luismc-delivery>/rules/clarifying-questions.md` for a user-level target, found from `installPath` in `~/.claude/plugins/installed_plugins.json` or `claude plugin list`; when that plugin is not installed it skips the file and says so in the step 5 report. Step 4 verification updated. `test_questions_stop.py` no longer reads the asset; it now fails if the asset comes back and checks the new install text. The equality test lives in the delivery plugin (see Not mine). Note: `DS331-one-question-rule-project-setup.md`.
- **D371 AUTHSPEC R2.1-R2.5.** The five rules in section 2.3 are now removed rows: "Removed (D371). It described how code is generated, not the product. The guidance is in the auth-setup skill, \"How to generate\"." The auth-setup skill gains the section "How to generate" with all five rules as guidance (each marked "was R2.n"); Mode 1 step 3 points to it. R7.33 drops its "(R2.2)" citation; R27.12 now reads "enforces R3.1 and R3.2". No ID or section number moved. The IDs are not added to the R27.11 retired registry: `check_retired` would then flag the removed rows themselves. Owner check: R2.2 (no hand-rolled crypto) and R2.5 (internals unreachable) also stated product properties; R3.2, R5.1 and R7.33 still bind most of R2.2, and R3.1/R3.2 most of R2.5, but "self-contained module" is now guidance only. Notes: `DS331-binding-rules-authspec.md` (minor), `DS331-binding-rules-project-setup.md`.
- **Feature-spec notes** (docs_fold.py): `features/project-setup` (minor), `features/audits`, `features/agents`, `features/models` (patch; the architect file maps to models too).

## Not applied

Nothing. D352 was applied because the hooks reference supports `shell` for plugin hooks.

## Not mine

- `claude/plugins/docs/references/docspec.md` R2.7 still says `docs/archive/` holds superseded docs, and R4.3 and R15.1 point to it. D364 needs the same change there (docs plugin, not mine). Suggested R2.7 text: "**R2.7** — A replaced doc is deleted. Git keeps its history. Nobody cites a deleted doc as a rule." R4.3 `retired` and R15.1's old design-system versions would then delete instead of move.
- D368, `claude/plugins/delivery/tests/test_questions.py`: delete the constant line
  `ASSET = PLUGIN.parent / "project-setup/skills/claude-setup/assets/.claude/rules/clarifying-questions.md"`
  and delete the whole test method `test_setup_asset_is_the_plugin_copy` (the two-file equality test). Without this the suite fails: the asset is gone.
- D368, `claude/plugins/delivery/tests/test_rule_tags.py`: in `EXPECTED`, delete the line
  `    "claude/plugins/project-setup/skills/claude-setup/assets/.claude/rules/clarifying-questions.md",`
  Without this the suite reports an expected rule file missing.
- D371, `tools/authspec_check.py`: the ungated-ID ratchet rose 205 -> 206 because removed row R2.5 lost its R27.12 citation and removed rows still count. Exact edit (tested on a copy: 201 ungated, ratchet 201, 0 errors):
  1. After the line `_RANGE_RE = re.compile(r"\bR(\d+)\.(\d+)\s*[–-]\s*R\1\.(\d+)\b")` add
     `REMOVED_ROW_RE = re.compile(r"^- \*\*R\d+\.\d+[a-z]?\*\* — Removed\b")`
  2. In `uncited_ids`, right after `if ident in cited:` / `continue`, add
     `        # A removed row keeps its ID but holds no rule a gate could reach (D371).`
     `        if REMOVED_ROW_RE.search(spec.lines[lines[0] - 1]):`
     `            continue`
  3. Replace `# change, so the gain is kept. Counted on 2026-11-29 (DS326: 206 -> 205).` / `UNCITED_CEILING = 205` with
     `# change, so the gain is kept. Counted on 2026-11-29 (DS326: 206 -> 205;` / `# DS331: removed rows R2.1-R2.5 no longer count, 205 -> 201).` / `UNCITED_CEILING = 201`
  Until this lands, `authspec_check.py --only gate-citations` fails on this branch (1 error).
- D368, `docs/features/project-setup/spec.md` R5.15. Old: "`claude-setup` writes its byte copy only to a user-level target (`~/.claude/rules/`) that is not a project. ... equals the asset; an edited copy stays and the report names it. Both copies carry one rule line, in the same words: ..." New: "`claude-setup` ships no copy (D368). For a user-level target (`~/.claude/rules/`) that is not a project it copies the file from the installed luismc-delivery plugin, and skips it with a note when that plugin is not installed. ... equals the delivery plugin's file; an edited copy stays and the report names it. The file carries one rule line: ..." (keep the rest of the sentence).

## Tests run

- All 13 `claude/plugins/project-setup/tests/test_*.py` scripts, run as spec-lint runs them (`python3 -I <file>`): pass. `python3 -I -m unittest discover -s claude/plugins/project-setup/tests -t claude/plugins/project-setup/tests`: OK.
- `tools/authspec_check.py` with `--route-map tools/route-ratelimit-map.json --only <check>` for each blocking check: retired, attributes, enum-values, erasure, retention, routes, indexes, config pass; gate-citations fails 206 > 205 until the `Not mine` edit lands (simulated: passes at 201).
- `tools/test_authspec_check.py`: not run; the session guard refuses it locally as a heavy suite.
- `spec_check.py` on STACKSPEC, AUTHSPEC and the Stack Profile template: 0 errors, 0 warnings.
- `python3 tools/plugin_smoke.py`: 6 plugins, 0 failed.
- `change_notes.py check --config tools/change-notes.json`: ok.
- `docs_check.py`: 0 errors, 0 warnings.
- Known failures outside my paths until the `Not mine` edits land: delivery `test_questions.py::test_setup_asset_is_the_plugin_copy` and `test_rule_tags.py` (the deleted asset). Not run locally (heavy suite guard).
- `ci_areas.py --branch-advice` says heavy (specs, delivery, artifacts, profiles, transcript-folds, docs). Branch CI not started: common.md forbids starting a workflow.

NOT READY: needs the Not mine edits to tools/authspec_check.py (ratchet) and the two delivery tests before CI is green
