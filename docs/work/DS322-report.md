# DS322 report: STACKSPEC low-churn fixes

Status: done.

Source: `origin/DS312-stack-spec-review:docs/work/DS312/stack.md`.
Short names as in the review: ss = `references/stackspec.md`, ts = `skills/tech-stack-setup/SKILL.md`, sp = `skills/tech-stack-setup/assets/stack-profile.md`, cs = `skills/claude-setup/SKILL.md`, ai = `skills/claude-setup/assets/.claude/rules/agents-and-integration.md`, adg = `skills/claude-setup/assets/docs/guides/agent-delivery-details.md`. All under `claude/plugins/project-setup/`.

No file I changed has a byte-equal copy elsewhere in the repository (checked by hash over every tracked file).

Change notes: `docs/architecture/changes/DS322-stack-fixes-stackspec.md` (spec, patch) and `docs/architecture/changes/DS322-stack-fixes-project-setup.md` (plugin `claude/plugins/project-setup/.claude-plugin/plugin.json`, patch).

Commits: `1aeb05e` rule file and guide; `9fa3b3a` STACKSPEC; `ccf9e05` skills, template and new test.

## Applied

| ID | File | Old | New |
|---|---|---|---|
| RS-C01, RS-04 | ai | "On repositories the owner owns, agents may open pull requests, mark them ready and edit their title and description; merging stays the owner's. `<!-- check: DL-73 -->`" | "On repositories the owner owns, an agent may open pull requests and edit their title and description. Who opens a ready PR is DL-08; who merges is DL-03. `<!-- check: DL-73, DL-08, DL-03 -->`" |
| RS-C01 (test) | `tests/test_dl334_pr_allow_rules.py` | `'merging stays the owner' in line[0]` | `'who merges is DL-03' in line[0]` |
| RS-C07, RS-T1 | ai | "Merge on green, never auto-merge." | "Merge on green, never by a queued merge (`gh pr merge --auto`)." |
| RS-C02 | adg | "`join.py` merges the branches, resolves conflicts, folds spec notes, then checks" | "`join.py` merges the branches, resolves conflicts, then checks" |
| RS-D07 | adg | "a release PR runs the full suite on its first run and later pushes" | "a release PR runs the full suite on its first run only (DL-80), and later pushes" |
| RS-C05 | ss §4.1 | "The OpenAPI document is **authored and reviewed first**" | "The contract document is **authored and reviewed first**" |
| RS-D04 | ss §6 | "Rate limiting on credential endpoints fails closed. Caches fail open." | "Rate-limit buckets fail as §4.6 says. Caches fail open." |
| RS-D01 | ss §8.1 | "- Webhooks MUST be signature-verified and MUST update a **suppression list** that the adapter consults before every send." | "- Webhooks MUST be signature-verified." |
| RS-D02 | ss §10.3 | "- **Non-essential events MUST NOT leave the device before affirmative consent has been recorded server-side, and the classification MUST be enforced at the ingestion endpoint** — not merely in the client. Any pipeline able to honour that qualifies." | "- Any pipeline that meets the consent rule below qualifies." (the rule stays once, under "Consent applies even though ...") |
| RS-D02 | ss §10.1 | "Non-essential events MUST NOT be emitted or buffered before consent is recorded server-side, and that MUST be enforced at the ingestion endpoint." | "Its consent rule is in §10.3." |
| RS-D03 | ss §10.3 | "- Cost accepted: dashboards are yours to build." | (deleted) |
| RS-D05 | ss §12.1 | "- **Export completeness** is enforced structurally by §5.7. A table that holds principal-owned personal data is either in the export or explicitly excluded with a reason, and CI fails on a table that is neither." | "- **Export completeness:** §5.7." |
| RS-D07 | ss §13.1 | "A release pull request runs everything on its first run only." | "A release pull request runs everything on its first run only (DL-80)." |
| RS-D07 | ss §13.6 | "The ready pull request's first CI run is the one full run;" and "Its first CI run is the only full suite," | "... the one full run (§13.1);" and "Its first CI run is the only full suite (§13.1)," |
| RS-C04 | ss §13.4 | "the version in the file name, `<name>_<version>.<ext>` (DL-96)." | "the version in the file name, as DL-96 sets." |
| RS-T4 | ss §13.5 | "a time-limited gate always reaches them." | "a time-limited branch gate always reaches them." |
| RS-D08 | ss §13.5 | "The guard tests and the secret scan (§12) MUST also run as a pre-push hook." | "The guard tests MUST also run as a pre-push hook, with the secret scan (§12)." |
| RS-C07, RS-T1 | ss §13.6 | "It merges when that run is green, never by auto-merge." | "It merges when that run is green, never by a queued merge (`gh pr merge --auto`, DL-05). The merger is set by DL-03." |
| RS-T2 | ss §13.8 | "A suite is **heavy** when its last full local run" | "A suite is a **heavy suite** when its last full local run" |
| RS-T3 | ss §13.8 | "A version or change-log edit off a release branch is refused" | "A version or change-log edit off an integration branch is refused" |
| RS-T3 | ss §13.8 | "whose head branch is not a release branch (by default `*-integration`)." | "whose head branch is not an integration branch (by default `*-integration`)." |
| RS-D09 | ss §16 | Bullets: "A spec of one feature is `docs/features/<feature>/spec.md`. ... authoritative for behaviour."; "A superseded doc **moves** to `docs/archive/`. ..."; "Agent briefs, reports and scratch notes are temporary. ... (DOCSPEC §10)."; "Every non-obvious decision MUST be recorded with its rationale and the alternatives rejected (DOCSPEC §11.1). Comments MUST explain *why* ..."; "Agent-facing instructions live in `AGENTS.md` at the root, which `CLAUDE.md` imports." | "- Archive: DOCSPEC R2.7. Agent work docs: DOCSPEC R10.1. Decisions: DOCSPEC R11.1. `AGENTS.md`: DOCSPEC R10.5." and "- Comments MUST explain *why*, including known residual limitations." (not a DOCSPEC rule, so kept). The DOCSPEC bullet, the required-docs bullet and the no-copy bullet stay. |
| RS-S03 | ss §18 | "(a cross-feature normative document, DOCSPEC R12.2)" | "(a cross-feature normative document, DOCSPEC R5.1)" (the `§0.1` change-log line keeps R12.2, R7.1) |
| RS-C05 | ss §19 | "- [ ] OpenAPI document is the committed source of truth" | "- [ ] One committed contract document is the source of truth; its format has generators for every client language" |
| RS-03 | ss §19 | "`secret` fields encrypted at the application layer" | "`secret` fields encrypted at the application layer (a one-way hash meets this, §5.7)" |
| RS-C06 | ss §19 | "- [ ] Mail via provider API with signature-verified webhooks and a suppression list" | "- [ ] Mail feedback (bounce, complaint) authenticated and feeding a suppression list" |
| RS-S04 | ss §20 | "- Superseded versions move to `docs/archive/`." | "- Old versions are in §0.1 and git." |
| RS-S01 | ts | "conforming to **`STACKSPEC` 8.1.0**, the binding" | "conforming to **`STACKSPEC`** (the version in `references/stackspec.md`), the binding" |
| RS-S01 | ts | "`STACKSPEC` 8.1.0 contains **no technology names**." | "`STACKSPEC` contains **no technology names**." |
| RS-S01 | ts | "naming the spec version it conforms to plus" | "naming the spec version it conforms to (the spec's `**Version:**` line) plus" |
| RS-S01 | sp | "`STACKSPEC <8.1.0>`" and "\| `STACKSPEC` \| `<8.1.0>` \| \|" | "`STACKSPEC <VERSION>`" and "\| `STACKSPEC` \| `<VERSION>` \| \|" |
| RS-S02 | ts | "**Read the spec before acting on it.** It has about 1,050 lines. Read the" | "**Read the spec before acting on it.** Read the" |
| RS-S09 | ts | "This setup follows section 13 of `docs/guides/shared-self-hosted-runners.md`." | (deleted; the five steps stay in the skill) |
| RS-S09 | cs | "This is the **plan first** part of the setup pattern (section 13 of `docs/guides/shared-self-hosted-runners.md`). Show" | "This is the **plan first** part of the setup pattern. Show" |
| RS-S05 | ts | "`§13.5` item 4" (four guard-test rows) | "`§13.5` item 1" |
| RS-C03 | ts | "**Change notes (`§13.6`).** Create `docs/specs/changes/` with a short README. Branches add a note per spec change instead of editing a spec's version line or change log. `scripts/delivery/change_notes.py fold` applies them on the release branch. The `change-notes` gate step enforces it." | "**Change notes (`§13.6`, DOCSPEC R7.1).** Branches add a note instead of editing a version or change log. `change_notes.py fold` runs on the default branch after the merge. The `change-notes` gate step checks it." |
| RS-S06 | ts | "They belong to the plugin and are versioned with `STACKSPEC`." | "They belong to `luismc-delivery` and carry its version." |
| RS-C07, RS-T1 | ts | "CI watched by commit with no auto-merge." | "CI watched by commit with no queued merge (`gh pr merge --auto`, DL-05)." |
| RS-01 | ts | "`§20` makes a new `MUST` a major version, and defines" | "`§20` makes a new `MUST` a major version only when it breaks a conforming product, and defines" |
| RS-01 | ts | "- **A new `MUST` is a major version.**" | "- **A new `MUST` is a major version only when it breaks a conforming product (`§20`).**" |
| RS-S08 | cs | "Six pieces carry the split, and all are needed:" | "These pieces carry the split, and all are needed:" |
| RS-S07 | cs | "Those scripts exist only in repos generated or repaired by `tech-stack-setup` 12 or later." | "Those scripts exist only where `delivery_ci_install.py` installed them." |
| RS-S07 | cs | "The rule cites `scripts/delivery/reach_check.py`, `gate_verify.py`, `join.py` and `ci_watch.py`. Those scripts exist only in repos generated or repaired by `tech-stack-setup` 12 or later." | "The rule and the guide `docs/guides/agent-delivery-details.md` cite the scripts under `scripts/delivery/`. Those scripts exist only where `delivery_ci_install.py` installed them." |
| RS-T3 | cs | "the session guard refuses a ready pull request from any other branch name." | "setup opens the one ready pull request, and the session guard refuses a ready pull request from any other branch name (DL-08)." |
| RS-E03 | new `tests/test_ds322_no_spec_version.py` | (none) | Fails when ts, sp or cs names a current `STACKSPEC x.y.z`. Mode 2 lines that say a profile "predates STACKSPEC x.y.z" are allowed. |

Already met, no edit: RS-D06 (`§13.2` holds only the preview rule and `§13.6` already cites `§13.1`; `§13.1` owns "Draft pull requests skip CI"). RS-T4 in cs (`cs:887-890` uses level names such as `blocks merge`; it has no unqualified "gate"). RS-03's spec text in `§5.7` and RS-01's spec text in `§20` were already right.

## Not applied

| ID | Reason |
|---|---|
| RS-01b | decision |
| RS-02 | decision |
| RS-C09 | decision |
| RS-C08 | later: medium churn, goes with RS-M2 |
| RS-C10 | not mine: `claude/plugins/audits/skills/security-audit/SKILL.md` |
| Duplicates note on `pa:29-39` (audits) | not mine: `claude/plugins/audits/skills/performance-audit/SKILL.md` |
| RS-D07 part for DL-80 | not mine: `claude/plugins/delivery/references/deliveryspec.md` (nothing to change there; `ai:20` keeps its words as the row says) |
| RS-T2 part for DL-12 | not mine: `claude/plugins/delivery/references/deliveryspec.md` |
| RS-T3 part for `cn:48-49` | not mine: `claude/plugins/delivery/templates/shared/scripts/delivery/change_notes.py` |
| RS-S09 part for auth-setup | not mine: `claude/plugins/project-setup/skills/auth-setup/SKILL.md` (it still cites section 13 of the guide) |
| RS-S09 move of section 13 to `references/setup-pattern.md` | later: the row allows dropping the cite instead; done in ts and cs |
| Narrated history list under Stale (`ss:235-238` and others) | later: it is RS-M3 (Minimal rule set) |
| RS-E01 | later (brief) |
| RS-E02 | later: a new catalog-scanning check, not a text fix; the Enforcement table has no owner-decision column |
| RS-E04 | later: medium churn |
| RS-E05 | later: code change to `preflight.py`; no owner-decision column |
| RS-E06 | decision: the row offers two options (hook warning or `§12` reword) |
| RS-E07 | not mine: `claude/plugins/delivery/templates/shared/scripts/delivery/change_notes.py` |
| RS-E08 | later: the row says add no checker now |
| RS-M1 to RS-M9, RS-K1, RS-K2 | later: Minimal rule set section (brief) |

Notes for the orchestrator:

- `test_ds322_no_spec_version.py` is not yet listed in `.github/workflows/spec-lint.yml` (not mine). Add a step with `python3 -m unittest` from the plugin's tests folder if CI should run it.
- `claude/plugins/project-setup/.claude-plugin/plugin.json` still says "conforming to STACKSPEC 8.1.0" in its `description`. RS-S01 does not list it, so it is unchanged.
- `docs_check.py` M1 asks for a feature-spec note for `docs/features/models` and `docs/features/project-setup`. Those specs are not mine, and the change is text only. The report commit carries `Docs: none, <reason>`.

## Tests run

Light per `python3 tools/ci_areas.py --branch-advice` ("light: test locally only").

| Test | Result |
|---|---|
| `python3 -m unittest test_ds322_no_spec_version` (project-setup tests) | OK |
| `python3 -m unittest test_dl334_pr_allow_rules` | OK (after the pinned text was updated) |
| `python3 -m unittest test_claude_setup_plugins` | OK |
| `python3 -m unittest test_project_setup_fixes` | OK |
| `python3 -m unittest test_dl423_setup_findings` | OK |
| `python3 -m unittest test_questions_stop` | OK |
| `python3 -m unittest test_so9_update_offer` | OK |
| `run_suite.py --measure setup-pattern` (`test_setup_pattern.py`) | passed: 5 skills checked, 0 problems |
| `run_suite.py --measure model-profiles` (`test_model_profiles.py`) | passed |
| `run_suite.py --measure rule-tags` (`delivery/tests/test_rule_tags.py`, reads ai) | passed: 55 rule lines, 55 tagged |
| `spec_check.py` (all specs) | 0 errors, 0 warnings |
| `spec_check.py .../stack-profile.md` | 0 errors, 0 warnings |
| `change_notes.py check --config tools/change-notes.json` | ok |
| `docs_check.py` | 2 M1 errors before the `Docs: none` commit (see notes); 0 errors, 0 warnings after it |

The session guard refused the first plain runs of `test_rule_tags.py` and `test_setup_pattern.py` (unmeasured suites). Each was then run once with `run_suite.py --measure`, as the guard says.

READY
