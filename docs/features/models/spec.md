---
id: models
title: Model and effort profiles
apps: [luismc-project-setup, luismc-agents]
topics: [models]
status: live
version: 0.5.7
owner: agents
type: reference
code:
  - claude/plugins/project-setup/skills/claude-setup/assets/model-profiles.json
  - claude/plugins/project-setup/skills/claude-setup/assets/.claude/settings.json
  - claude/plugins/project-setup/skills/claude-setup/assets/.claude/hooks/effort_drift.py
  - claude/plugins/project-setup/skills/claude-setup/assets/.claude/rules/agents-and-integration.md
  - claude/plugins/project-setup/skills/claude-setup/assets/.claude/agents/Explore.md
  - claude/plugins/agents/agents/*.md
  - claude/plugins/project-setup/tests/test_model_profiles.py
last_verified: 2027-01-02
artifact: feature-model-and-effort-profiles.html
---
# Model and effort profiles

## 1. In one paragraph

Every project set up by `claude-setup` runs its main session on Sonnet (Opus by `/model` for planning or a risky review only) and its code agents on Sonnet, both at medium effort. Lookups run on an Explore agent on Haiku, and a Sonnet agent that fails once goes to Opus. The auto-compact window is 350000 tokens. Each skill declares the model and effort for its kind of work. `model-profiles.json` sets the default in one place. A test keeps every skill in step with it.

## 2. Why

Which model runs which work is a design decision, and it has a cost. So this feature is specified and tested like any other.

Evidence from a real project's sessions (9 and 10 October 2026):

- Merging, conflict resolution, lint fixes and running checks were mechanical work. Only contracts, scope and judgment calls needed the strongest model.
- 18 parallel cloud agents used the 5-hour session limit in about 20 minutes. Five at a time finished the same work.
- One repository set effort by hand. The setup that every project gets did not set it.

Goals: a cheap default that is the same on every machine, a profile for each skill, and a warning when a saved effort stops applying.

Non-goals: choosing the model for a user's own prompt, and overriding the built-in Plan agent. The built-in Explore is replaced (D6, 27 Nov), which reverses decision 0014.

## 3. How it works

```mermaid
flowchart TB
  main[Main session: Sonnet, medium] --> code[Code agents: Sonnet, medium]
  main --> arch[luismc-agents architect: Opus, medium]
  main --> tri[Log triage: Haiku]
  main --> ex[Explore: Haiku, medium]
  main --> pl[Plan, fork: main session's model]
  code -->|fails once| esc[Opus: medium, then high]
  setup[claude-setup] -->|writes| cfg[settings: model, modelSettings, effortLevel, SUBAGENT_MODEL]
  setup -->|writes| rule[agent rules: effort on every Agent call]
  cfg --> main
  rule --> main
```

- `claude-setup` writes the main model, the effort for each model (`modelSettings`), a top-level `effortLevel`, and `CLAUDE_CODE_SUBAGENT_MODEL=sonnet`. It preselects medium. It asks on every run.
- The agent rules tell the main session to pass `effort` on every implementation Agent call.
- Each skill's `model` and `effort` are in its SKILL.md frontmatter, taken from `model-profiles.json`.

### Where a model and an effort come from

Read each list from the top. The first source that is set wins.

| For | Order |
|---|---|
| A subagent's model | the Agent call, the agent file, `CLAUDE_CODE_SUBAGENT_MODEL`, the main session's model |
| A subagent's effort | `CLAUDE_CODE_EFFORT_LEVEL`, the Agent call, the agent file, the session's effort |
| The main session's effort | `CLAUDE_CODE_EFFORT_LEVEL`, `--effort` or `/effort`, `modelSettings` for the model ID, the top-level `effortLevel`, the model's default |

The docs do not say that `modelSettings` reaches subagents. So the effort is also passed on each Agent call.

### The profiles

| Who | Does | Model | Effort |
|---|---|---|---|
| Main session | Plans, writes contracts, decides, reviews risky diffs (Opus only when switched in with `/model`) | Sonnet | medium |
| Code agents | Write code, fix lint, resolve conflicts a script cannot | Sonnet | medium |
| Merges and checks | Join branches, run gates | none: scripts | none |
| Log triage | Read CI logs, name the failure | Haiku | default |
| `luismc-agents:architect` | Hard design calls, audit review | Opus | medium |
| Explore (shipped by claude-setup) | Lookups, read-only search | Haiku | medium |
| A Sonnet agent that failed once | The same work again | Opus | medium, then high |
| Plan, fork | Plan, continue | main session's | main session's |
| Cloud agents, routines | Unattended work | settings model | top-level `effortLevel` |

| Kind of skill | Skills | Model | Effort |
|---|---|---|---|
| judgment | spec-new, security-audit, performance-audit, compliance-audit, tech-stack-setup, auth-setup, feature-artifact-new, feature-spec-new | Opus | medium |
| mechanical | full-progress-artifact-new, docs-setup, design-system-setup, delivery-ci-setup, delivery-onboard | Sonnet | medium |
| haiku | spec-check, project-artifact-check, task-add, task-status-update, docs-index, docs-note, docs-check | Haiku | medium |
| setup | claude-setup | Sonnet | medium |

## 4. Screens and states

There is no screen. `claude-setup` shows its change plan once. It asks for confirmation before it writes outside the repository. The drift warning is a one-line system message at session start.

## 5. Functional requirements

**R5.1** — Every plugin SKILL.md names its skill in `model-profiles.json`, and its `model` and `effort` frontmatter match that profile.

**R5.2** — Every profile is medium for both Opus and Sonnet: the architect agent is medium, the settings template's top-level `effortLevel` is medium, and `claude-setup` recommends medium for both models.

**R5.3** — The agent rules file has one line per role and carries the `{{SUBAGENT_EFFORT}}` placeholder.

**R5.4** — The settings template registers the SessionStart `effort_drift.py` hook, and the hook file ships next to it.

**R5.5** — The session-start hook warns when the active Opus or Sonnet model ID has no saved effort entry, and stays silent when it has one or when it cannot tell the model.

**R5.6** — `claude-setup` ships one agent named Explore, to the project's `.claude/agents/`: `model: haiku`, `effort: medium`, no editing tools. No plugin ships an agent named Explore or Plan.

**R5.7** — No `model-delegation.md` remains in the claude-setup assets (the role rules live in the rules file).

**R5.8** — The agent rules route work in as few lines as the rules file can hold, because it loads on every prompt: code, bug fixes, migrations and tests go to Sonnet; one failed Sonnet try goes to Opus (medium, then high), never Sonnet at xhigh; lookups go to the Explore agent.

**R5.9** — `claude-setup`'s report names `opusplan` as an option for planning a multi-file feature and never sets it.

## 6. Non-functional requirements

**R6.1** — The drift hook always exits 0 and writes its warning as a `systemMessage`, never to Claude's context.

**R6.2** — The drift hook can be turned off with `CLAUDE_SETUP_EFFORT_DRIFT=off`.

**R6.3** — `claude-setup` writes nothing outside the repository without the owner's confirmation in the change plan.

## 7. Design

- `model-profiles.json` maps four kinds (judgment, mechanical, haiku, setup) to a model, an effort and a list of skills. It is the single table.
- Effort is saved under the full model ID (`modelSettings.<model ID>.effortLevel`), but the model is chosen by alias. When an alias moves to a newer ID, nothing matches, and the model runs at its default. Medium is saved for both models, so the fallback is the same value. A drift changes nothing until someone chooses a higher effort.
- `effort_drift.py` reads the SessionStart JSON. When `model` is absent (after `/clear`), it checks `ANTHROPIC_DEFAULT_OPUS_MODEL` and `ANTHROPIC_DEFAULT_SONNET_MODEL`.

## 8. Failure modes

| Situation | Behaviour | Why |
|---|---|---|
| An Agent call names a model | It wins over the agent file and the environment. | Name a model only for a role that needs it. |
| `CLAUDE_CODE_EFFORT_LEVEL` is set | It overrides every saved effort. `claude-setup` reports it as a conflict. | The owner chooses. |
| A project's settings set an effort | It shadows the user setting in that repo. Personal overrides go in `.claude/settings.local.json`. | Settings merge by scope. |
| The drift hook cannot read the model | Silent, exit 0. | A warning that may be wrong is worse than none. |
| A session whose model has no entry (a cloud agent) | It uses the top-level `effortLevel`. | A safe default. |

## 9. How it is proven

| Requirement | Test |
|---|---|
| R5.1 | `claude/plugins/project-setup/tests/test_model_profiles.py` checks P1 and P2 and proves them with `m_wrong_model`, `m_wrong_effort`, `m_no_model_line`, `m_unknown_skill` |
| R5.2 | `claude/plugins/project-setup/tests/test_model_profiles.py` check D1 and `m_opus_profile_high`, `m_sonnet_profile_high`, `m_architect_high`, `m_top_level_high` |
| R5.3 | `claude/plugins/project-setup/tests/test_model_profiles.py` check R1 and `m_role_line`, `m_placeholder` |
| R5.4 | `claude/plugins/project-setup/tests/test_model_profiles.py` check S1 |
| R5.6 | `claude/plugins/project-setup/tests/test_model_profiles.py` check X1 and `m_explore_model`, `m_explore_edit_tool`; check X2 and `m_own_explore_drift` keep dev-standards' own copy equal to the asset |
| R5.7 | `claude/plugins/project-setup/tests/test_model_profiles.py` check M1 and `m_rule_missing` |
| R5.8 | `claude/plugins/project-setup/tests/test_model_profiles.py` check R1 and `m_escalation_line` |
| R5.9 | `claude/plugins/project-setup/tests/test_model_profiles.py` check O1 and `m_opusplan_set` |

R5.5, R6.1, R6.2 and R6.3 have no automated test. R5.5 and R6.1 were verified by hand when the hook shipped. Whether a skill's effort reverts after its turn was never settled (see section 11).

## 10. Decisions

| ID | Question | Chosen | Date |
|---|---|---|---|
| [0013](../../architecture/decisions/0013-medium-effort-for-both-models.md) | What is the default model and effort? | Opus and Sonnet, both medium | 2026-10-11 |
| [0014](../../architecture/decisions/0014-leave-explore-and-plan-on-opus.md) | Override Explore and Plan? | No, leave both on Opus. Reversed for Explore by page D6 (27 Nov): Explore runs on Haiku. Plan stays built in. | 2026-10-10 |
| [0015](../../architecture/decisions/0015-warn-when-saved-effort-stops-applying.md) | What if an alias moves to a model with no saved effort? | Warn at session start | 2026-10-10 |
| page D2 | Where do the role rules live? | A rule file the plugin owns | 2026-10-10 |
| page D4 | How are skills profiled? | By kind of work | 2026-10-10 |
| page D6 to D10 | Model routing after the MP14 and MP15 tests | Explore on Haiku; Opus after one failed Sonnet try; bug fixes on Sonnet medium; routing in the rules file; `opusplan` offered, off | 2026-11-27 |

## 11. Not built yet

- NOT YET IMPLEMENTED: a check that a skill's `effort` reverts after its turn. The docs do not describe this behaviour. The seam is a manual run of a skill whose effort differs from the session's.

## 12. Code map

Source: `claude/plugins/project-setup/skills/claude-setup/`

| Path | Holds |
|---|---|
| `assets/model-profiles.json` | The profile table |
| `assets/.claude/settings.json` | Model, effort, subagent model, drift hook |
| `assets/.claude/hooks/effort_drift.py` | The session-start warning |
| `assets/.claude/rules/agents-and-integration.md` | The role rules |
| `assets/.claude/agents/Explore.md` | The Explore agent on Haiku |
| `SKILL.md` | The setup steps |

Also `claude/plugins/agents/agents/*.md` (the architect's model and effort) and `claude/plugins/project-setup/tests/test_model_profiles.py`.

## Versions

Written by the release fold. Do not edit by hand.

| Version | Date | Release | What changed | Tasks |
|---|---|---|---|---|
| 0.5.7 | 2027-01-02 | RELEASE-267 | The audit skill ci-optimization-audit joins the judgment profile (opus, medium). | DL581 |
| 0.5.6 | 2026-12-08 | RELEASE-233 | The model profiles list the new delivery questions skill (mechanical). | DL475 |
| 0.5.5 | 2026-11-29 | RELEASE-215 | The mechanical profile (Sonnet, medium) lists the two delivery skills, delivery-ci-setup and delivery-onboard.<br>The architect agent's description is shorter, use case first (D350). Its model and effort do not change. | DS328, DS331 |
| 0.5.4 | 2026-11-29 | RELEASE-213 | The shipped agents-and-integration rule says who opens a ready pull request (DL-08) and who merges (DL-03). | DS314 |
| 0.5.3 | 2026-11-27 | RELEASE-211 | Test paths only: the tests that lived in tools/ now sit in their plugin's tests/ folder (DS307). No requirement changes. | DS307 |
| 0.5.2 | 2026-11-27 | RELEASE-210 | Decision row 0014 says page D6 reversed it for Explore, which runs on Haiku. | DS306 |
| 0.5.1 | 2026-11-27 | RELEASE-206 | dev-standards runs the Explore agent on Haiku itself; check X2 keeps its .claude/agents/Explore.md equal to the claude-setup asset. | DS285 |
| 0.5.0 | 2026-11-27 | RELEASE-205 | Model routing from the MP14 and MP15 tests (D6 to D10): claude-setup ships an Explore agent on Haiku at medium (R5.6); the agent rules send code, bug fixes, migrations and tests to Sonnet, one failed Sonnet try to Opus (medium, then high, never Sonnet xhigh) and lookups to Explore, in as few lines as possible because the rules load on every prompt (R5.8); the report names opusplan and never sets it (R5.9). Touches claude/plugins/project-setup/.claude-plugin/plugin.json. | MP17 |
| 0.4.0 | 2026-11-26 | RELEASE-185 | claude-setup default auto-compact window 350000 (was 150000). Touches claude/plugins/project-setup/.claude-plugin/plugin.json. | MP12 |
| 0.3.0 | 2026-11-24 | RELEASE-171 | Seven checking and bookkeeping skills move to the haiku profile. The shipped agents rule is shorter, tells the orchestrator to group tasks into one agent, and moves delivery detail to docs/guides/agent-delivery-details.md. claude-setup asks overwrite, merge or keep when the rules file differs. The DL-41 and DL-303 messages offer merging tasks into the running agent's brief. Plugins: claude/plugins/docs/.claude-plugin/plugin.json, claude/plugins/project-setup/.claude-plugin/plugin.json, claude/plugins/delivery/.claude-plugin/plugin.json. | MP10 |
| 0.2.0 | 2026-11-24 | RELEASE-169 | claude-setup defaults: main session Sonnet (Opus by /model), auto-compact window 150000, rules at project level only, token cost note. Touches claude/plugins/project-setup/.claude-plugin/plugin.json. | MP8 |
| 0.1.5 | 2026-11-20 | RELEASE-155 | DL374: red release run finishes (DL-97), no fail-fast on release PR CI (DL-98); detail in delivery-speed R5.18, R5.19. | DL374 |
| 0.1.4 | 2026-11-10 | RELEASE-86 | The claude-setup settings template enables six plugins; luismc-artifacts and luismc-specs are part of luismc-docs. | DS219 |
| 0.1.3 | 2026-11-04 | RELEASE-38 | The claude-setup settings template also carries a Stop hook (questions_stop.py, user level only); the model split is unchanged. | SO6 |
| 0.1.2 | 2026-11-01 | RELEASE-25 | The model profiles list the docs plugin's new design-system-setup skill under the mechanical profile (Sonnet, medium). | DOC17-model-profile |
| 0.1.1 | 2026-11-01 | RELEASE-22 | Wording pass; requirements and IDs unchanged. | DS143 |
