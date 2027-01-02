# Full Progress
**dev-standards** · last update 02 Jan 2027, 15:16 UTC · generated from `docs/project/registry.json` by luismc-docs 2.52.0

| Needs you | Running | Built | To do | Live in 24 h |
|:-:|:-:|:-:|:-:|:-:|
| <sub>**1**</sub> | <sub>**5**</sub> | <sub>**1**</sub> | <sub>**1**</sub> | <sub>**24**</sub> |

![Needs you](https://img.shields.io/badge/1%20need%20you-cf222e?style=flat-square) `DL606` Agent brief grants commit and push to its own branch in words

## Releases in flight (2)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-271
  R271 ci :active, r271p0, 2027-01-02T15:10, 2027-01-02T15:30
  R271 merge :r271p1, 2027-01-02T15:30, 2027-01-02T15:35
  R271 Live :milestone, r271m, 2027-01-02T15:35, 0m
  section RELEASE-272
  R272 agents :r272p0, 2027-01-02T15:20, 2027-01-02T16:20
  R272 join :r272p1, 2027-01-02T16:20, 2027-01-02T16:35
  R272 ci :r272p2, 2027-01-02T16:35, 2027-01-02T16:55
  R272 merge :r272p3, 2027-01-02T16:55, 2027-01-02T17:05
  R272 Live :milestone, r272m, 2027-01-02T17:05, 0m
```

### RELEASE-271 — Release: CI audit points to the dead-code audit

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**02 Jan ~15:35**</sub> | <sub>[PR #406](https://github.com/luis-mc/dev-standards/pull/406)</sub> | <sub>PR in CI</sub> |

**RELEASE-271 CI as of 15:16 UTC** · CI 4 workflows: 1 failed, 3 passed

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>Plugin smoke</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>15:12 UTC</sub> | <sub>in 29s</sub> | <sub>[Plugin smoke run 53315722921 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/53315722921 "Plugin smoke run 53315722921 · push on main")</sub> |
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>15:12 UTC</sub> | <sub>in 13s</sub> | <sub>[secret-scan run 53315722925 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/53315722925 "secret-scan run 53315722925 · push on main")</sub> |
| <sub>spec-lint</sub> | <sub>![Needs you](https://img.shields.io/badge/failed-cf222e?style=flat-square)</sub> | <sub>15:12 UTC</sub> | <sub>in 16s</sub> | <sub>[spec-lint run 53315722932 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/53315722932 "spec-lint run 53315722932 · push on main")</sub> |
| <sub>Train cleanup</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>15:12 UTC</sub> | <sub>in 15s</sub> | <sub>[Train cleanup run 53315722754 · pull request on DL600-integration](https://github.com/luis-mc/dev-standards/actions/runs/53315722754 "Train cleanup run 53315722754 · pull request on DL600-integration")</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Ci</sub> | <sub>15:10</sub> | <sub>15:30</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>15:30</sub> | <sub>15:35</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL602`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>security-audit skill runs its script first (DL593 left the skill unchanged)</sub> | <sub>02 Jan</sub> | <sub>—</sub> |
| <sub>`DL601`</sub> | <sub>![Live](https://img.shields.io/badge/Live-1a7f37?style=flat-square)</sub> | <sub>CI audit skill: one line pointing to dead-code-audit</sub> | <sub>02 Jan</sub> | <sub>—</sub> |

</details>

### RELEASE-272 — Release: dead-code audit on large repos, delivery launch fixes

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**02 Jan ~17:05**</sub> | <sub>own run (not opened yet)</sub> | <sub>two agents</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>15:20</sub> | <sub>16:20</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>16:20</sub> | <sub>16:35</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>16:35</sub> | <sub>16:55</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>16:55</sub> | <sub>17:05</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL604`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Dead-code audit: recursion crash, file cap, tool lookup, exclude .delivery</sub> | <sub>02 Jan ~15:50</sub> | <sub>—</sub> |
| <sub>`DL605`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Launch checks: read-only agents exempt, check:branch mention, agent-eta, sources</sub> | <sub>02 Jan ~15:50</sub> | <sub>—</sub> |

</details>

</details>

## Needs you (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL606`</sub> | <sub>Agent brief grants commit and push to its own branch in words</sub> | <sub>02 Jan ~15:50</sub> | <sub>Owner decides: brief wording that grants commit and push so cloud auto mode allows it</sub> |

</details>

## Running outside a release (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL562`</sub> | <sub>Watch delivery events for this session (wake watcher)</sub> | <sub>09 Jan ~23:59</sub> | <sub>runs until the session ends; owner chose a week-ahead Expected</sub> |

</details>

## To do (1)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL599`</sub> | <sub>Cloud agent create: require repo source; brief covers update, session list, id</sub> | <sub>—</sub> | <sub>—</sub> |

</details>

## Shipped in the last 48 hours (24)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL601`</sub> | <sub>CI audit skill: one line pointing to dead-code-audit</sub> | <sub>DL600</sub> | <sub>02 Jan 15:16</sub> |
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

## All tasks by feature (1130)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>7</sub> | <sub>1</sub> | <sub>582</sub> | <sub>606</sub> | <sub>98%</sub> |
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
