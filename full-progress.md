# Full Progress
**dev-standards** · last update 02 Jan 2027, 17:09 UTC · generated from `docs/project/registry.json` by luismc-docs 2.52.0

| Needs you | Running | Built | Waiting | Live in 24 h |
|:-:|:-:|:-:|:-:|:-:|
| <sub>**0**</sub> | <sub>**20**</sub> | <sub>**8**</sub> | <sub>**4**</sub> | <sub>**27**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (2)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-272
  R272 agents :done, r272p0, 2027-01-02T15:20, 2027-01-02T16:07
  R272 join :done, r272p1, 2027-01-02T16:10, 2027-01-02T16:45
  R272 ci :done, r272p2, 2027-01-02T16:45, 2027-01-02T17:05
  R272 merge :active, r272p3, 2027-01-02T17:05, 2027-01-02T17:10
  R272 Live :milestone, r272m, 2027-01-02T17:10, 0m
  section RELEASE-274
  R274 agents :active, r274p0, 2027-01-02T16:34, 2027-01-02T19:00
  R274 join :r274p1, 2027-01-02T19:00, 2027-01-02T20:30
  R274 ci :r274p2, 2027-01-02T20:30, 2027-01-02T21:00
  R274 merge :r274p3, 2027-01-02T21:00, 2027-01-02T21:15
  R274 Live :milestone, r274m, 2027-01-02T21:15, 0m
```

### RELEASE-272 — Release: dead-code audit on large repos, delivery launch fixes

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**02 Jan ~17:10**</sub> | <sub>[PR #407](https://github.com/luis-mc/dev-standards/pull/407)</sub> | <sub>join agent</sub> |

**RELEASE-272 CI as of 17:08 UTC** · CI 4 workflows: 1 failed, 3 passed

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>Plugin smoke</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>17:07 UTC</sub> | <sub>in 32s</sub> | <sub>[Plugin smoke run 53329525146 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/53329525146 "Plugin smoke run 53329525146 · push on main")</sub> |
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>17:07 UTC</sub> | <sub>in 19s</sub> | <sub>[secret-scan run 53329525234 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/53329525234 "secret-scan run 53329525234 · push on main")</sub> |
| <sub>spec-lint</sub> | <sub>![Needs you](https://img.shields.io/badge/failed-cf222e?style=flat-square)</sub> | <sub>17:07 UTC</sub> | <sub>in 33s</sub> | <sub>[spec-lint run 53329525192 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/53329525192 "spec-lint run 53329525192 · push on main")</sub> |
| <sub>Train cleanup</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>17:07 UTC</sub> | <sub>in 21s</sub> | <sub>[Train cleanup run 53329524535 · pull request on DL603-integration](https://github.com/luis-mc/dev-standards/actions/runs/53329524535 "Train cleanup run 53329524535 · pull request on DL603-integration")</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>15:20</sub> | <sub>16:07</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>16:10</sub> | <sub>16:45</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>16:45</sub> | <sub>17:05</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>17:05</sub> | <sub>17:10</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL599`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Cloud agent create: require repo source; brief covers update, session list, id</sub> | <sub>02 Jan</sub> | <sub>—</sub> |
| <sub>`DL604`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Dead-code audit: recursion crash, file cap, tool lookup, exclude .delivery</sub> | <sub>02 Jan</sub> | <sub>—</sub> |
| <sub>`DL605`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Launch checks: read-only agents exempt, check:branch mention, agent-eta, sources</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL606`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Agent brief grants commit and push to its own branch in words</sub> | <sub>02 Jan</sub> | <sub>—</sub> |
| <sub>`DL608`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Performance audit: script collects, model judges</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL609`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Compliance audit: script collects evidence, model judges</sub> | <sub>02 Jan</sub> | <sub>—</sub> |
| <sub>`DL610`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Dead-code audit: drop registry warnings; Rust test and interface attributes</sub> | <sub>02 Jan</sub> | <sub>—</sub> |
| <sub>`DL612`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Audit scripts crash on Windows on non-cp1252 text</sub> | <sub>02 Jan</sub> | <sub>—</sub> |

</details>

### RELEASE-274 — Release: review wave 1, fast and trustworthy

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**02 Jan ~21:15**</sub> | <sub>own run (not opened yet)</sub> | <sub>9 cloud agents, one release</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>16:34</sub> | <sub>19:00</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>19:00</sub> | <sub>20:30</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>20:30</sub> | <sub>21:00</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>21:00</sub> | <sub>21:15</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL615`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Cheap hook entry, one full refusal, wake started from code</sub> | <sub>02 Jan ~18:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL616`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>One dispatcher, async recorders, refusal report, typed launch, pre-flight</sub> | <sub>02 Jan ~19:00</sub> | <sub>CI 1 workflows: 1 running</sub> |
| <sub>`DL617`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Quiet wakes, default estimates extended by code, CI templates fixed</sub> | <sub>02 Jan ~18:00</sub> | <sub>CI 1 workflows: 1 running</sub> |
| <sub>`DL618`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Cost per task, test tamper check, merge mode by risk</sub> | <sub>02 Jan ~19:00</sub> | <sub>—</sub> |
| <sub>`DL619`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Docs hooks: early exit, cheap launcher, one stop check</sub> | <sub>02 Jan ~18:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL620`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Code applies merge and CI events without a model turn</sub> | <sub>02 Jan ~19:00</sub> | <sub>CI 1 workflows: 1 running</sub> |
| <sub>`DL621`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Record status change under 1 s</sub> | <sub>02 Jan ~18:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL622`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Record that merges cleanly across branches</sub> | <sub>02 Jan ~19:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL623`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Docs checks: line endings, capped output, README claims</sub> | <sub>02 Jan ~18:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL624`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Print a requirement, test links, context budget, major-change approval</sub> | <sub>02 Jan ~19:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL625`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Audits: tracked files only, no false top findings, valid front matter</sub> | <sub>02 Jan ~18:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL626`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Agent-tool audit, CI gates with SARIF, more rules, tool installer</sub> | <sub>02 Jan ~19:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL627`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Status line, pre-commit and shipped CI files made fast</sub> | <sub>02 Jan ~18:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL628`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Update offer only on real change, hardened preset</sub> | <sub>02 Jan ~19:00</sub> | <sub>CI 1 workflows: 1 running</sub> |
| <sub>`DL629`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Scripted claude-setup, one start command, scaffolder, doctor</sub> | <sub>02 Jan ~19:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL630`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Hooks tested on Windows in CI</sub> | <sub>02 Jan ~18:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL631`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Skill evals harness, release tags and pinning, cleanups</sub> | <sub>02 Jan ~19:00</sub> | <sub>CI 1 workflows: 1 passed</sub> |

</details>

</details>

## Running outside a release (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL562`</sub> | <sub>Watch delivery events for this session (wake watcher)</sub> | <sub>09 Jan ~23:59</sub> | <sub>runs until the session ends; owner chose a week-ahead Expected</sub> |

</details>

## Waiting and on hold (4)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL632`</sub> | <sub>Rerun the plugin review after wave 3</sub> | <sub>03 Jan ~02:00</sub> | <sub>after the review release is live</sub> |
| <sub>`DL633`</sub> | <sub>Review gaps: tenth agent after the nine, before the join</sub> | <sub>02 Jan ~17:10</sub> | <sub>default ETA, other: 30 min</sub> |
| <sub>`DL634`</sub> | <sub>agent-done ready should move the task row to Built; overdue row says so</sub> | <sub>02 Jan ~17:30</sub> | <sub>default ETA, other: 30 min</sub> |
| <sub>`DL635`</sub> | <sub>QUIET wake counts no-push minutes from the wrong time</sub> | <sub>02 Jan ~17:30</sub> | <sub>default ETA, other: 30 min</sub> |

</details>

## Shipped in the last 48 hours (27)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL611`</sub> | <sub>Deep expert review of all plugins; report page</sub> | <sub>—</sub> | <sub>02 Jan 16:19</sub> |
| <sub>`DL600`</sub> | <sub>Release: CI audit points to the dead-code audit</sub> | <sub>RELEASE-271</sub> | <sub>02 Jan 15:16</sub> |
| <sub>`DL601`</sub> | <sub>CI audit skill: one line pointing to dead-code-audit</sub> | <sub>DL600</sub> | <sub>02 Jan 15:16</sub> |
| <sub>`DL602`</sub> | <sub>security-audit skill runs its script first (DL593 left the skill unchanged)</sub> | <sub>DL600</sub> | <sub>02 Jan 15:16</sub> |
| <sub>`DL596`</sub> | <sub>Release: dead and unconnected code audit</sub> | <sub>RELEASE-270</sub> | <sub>02 Jan 15:01</sub> |
| <sub>`DL597`</sub> | <sub>Code audit: unreached from shipped entry points, hidden lints, untested wiring</sub> | <sub>DL596</sub> | <sub>02 Jan 15:00</sub> |
| <sub>`DL593`</sub> | <sub>Security audit: script collects, model judges, finds become rules</sub> | <sub>DL594</sub> | <sub>02 Jan 14:07</sub> |
| <sub>`DL594`</sub> | <sub>Release: range secret scan and mixed security audit</sub> | <sub>RELEASE-269</sub> | <sub>02 Jan 14:07</sub> |
| <sub>`DL595`</sub> | <sub>CI audit script: unused builds, compile jobs with no cache, long steps per job</sub> | <sub>DL594</sub> | <sub>02 Jan 14:07</sub> |
| <sub>`DL598`</sub> | <sub>CI audit: report unit tests that launch a browser; add the test rule</sub> | <sub>DL594</sub> | <sub>02 Jan 14:07</sub> |
| <sub>`DL592`</sub> | <sub>Secret scan: new commits per push, full history nightly and on config change</sub> | <sub>DL594</sub> | <sub>02 Jan 14:06</sub> |
| <sub>`DL580`</sub> | <sub>RELEASE-267: CI speed rules and a CI optimization audit skill</sub> | <sub>RELEASE-267</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL581`</sub> | <sub>CI speed guidance in delivery and new ci-optimization-audit skill</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL583`</sub> | <sub>Refocus the CI audit on run speed, duplicate tests and e2e browser reuse</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL584`</sub> | <sub>Research CI speed and test quality checks for the audit skill</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL588`</sub> | <sub>Script that collects CI timings and check evidence for the audit, no model</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL589`</sub> | <sub>Add second-pass findings to the audit skill and script</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL590`</sub> | <sub>Study: how each audit runs (model, script, mix) and the best design</sub> | <sub>—</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL591`</sub> | <sub>CI templates: drop cargo check, prebuilt sqlx-cli, restore-only pnpm cache</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL586`</sub> | <sub>RELEASE-268: Full Progress stays true (status from merges, no false Needs you)</sub> | <sub>RELEASE-268</sub> | <sub>02 Jan 11:48</sub> |
| <sub>`DL587`</sub> | <sub>Auto Built/Live, no auto Needs you, lock guard, drift check, pointer page</sub> | <sub>DL586</sub> | <sub>02 Jan 11:48</sub> |
| <sub>`DL585`</sub> | <sub>Find why Full Progress goes stale, shows wrong releases and false Needs you</sub> | <sub>—</sub> | <sub>02 Jan 10:36</sub> |
| <sub>`DL582`</sub> | <sub>Study a public Actions-savings skill for ideas for the CI audit</sub> | <sub>—</sub> | <sub>02 Jan 10:21</sub> |
| <sub>`DL578`</sub> | <sub>RELEASE-266: late rows keep their status, never auto Needs you</sub> | <sub>RELEASE-266</sub> | <sub>02 Jan 09:56</sub> |
| <sub>`DL579`</sub> | <sub>Overdue sweep marks rows late; Needs you only with an owner reason</sub> | <sub>DL578</sub> | <sub>02 Jan 09:56</sub> |
| <sub>`DL576`</sub> | <sub>RELEASE-265: DL-18 not applicable for repos with no production deploy</sub> | <sub>RELEASE-265</sub> | <sub>02 Jan 09:06</sub> |
| <sub>`DL577`</sub> | <sub>DL-18 smoke: per-repo not-applicable setting</sub> | <sub>DL576</sub> | <sub>02 Jan 09:05</sub> |

</details>

## All tasks by feature (1159)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>24</sub> | <sub>8</sub> | <sub>585</sub> | <sub>635</sub> | <sub>94%</sub> |
| <sub>project</sub> | <sub>0</sub> | <sub>0</sub> | <sub>349</sub> | <sub>359</sub> | <sub>100%</sub> |
| <sub>artifacts</sub> | <sub>0</sub> | <sub>0</sub> | <sub>75</sub> | <sub>75</sub> | <sub>100%</sub> |
| <sub>models</sub> | <sub>0</sub> | <sub>0</sub> | <sub>19</sub> | <sub>19</sub> | <sub>100%</sub> |
| <sub>delivery-plugin-review</sub> | <sub>0</sub> | <sub>0</sub> | <sub>16</sub> | <sub>17</sub> | <sub>100%</sub> |
| <sub>design-field-updates</sub> | <sub>0</sub> | <sub>0</sub> | <sub>15</sub> | <sub>15</sub> | <sub>100%</sub> |
| <sub>test-cost</sub> | <sub>0</sub> | <sub>0</sub> | <sub>13</sub> | <sub>13</sub> | <sub>100%</sub> |
| <sub>setup-offers</sub> | <sub>0</sub> | <sub>0</sub> | <sub>8</sub> | <sub>9</sub> | <sub>100%</sub> |
| <sub>transcript-folds</sub> | <sub>0</sub> | <sub>0</sub> | <sub>9</sub> | <sub>9</sub> | <sub>100%</sub> |
| <sub>design-starter</sub> | <sub>0</sub> | <sub>0</sub> | <sub>8</sub> | <sub>8</sub> | <sub>100%</sub> |

</details>

---
<sub>Written by script on every task change; no model, no tokens. The record is the source; edit it with <code>project_artifacts.py</code>, never this file.</sub>
