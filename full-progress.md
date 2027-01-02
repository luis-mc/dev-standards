# Full Progress
**dev-standards** · last update 02 Jan 2027, 11:47 UTC · generated from `docs/project/registry.json` by luismc-docs 2.51.0

| Needs you | Running | Built | To do | Live in 24 h |
|:-:|:-:|:-:|:-:|:-:|
| <sub>**0**</sub> | <sub>**6**</sub> | <sub>**4**</sub> | <sub>**3**</sub> | <sub>**7**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (3)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-267
  R267 agents :active, r267p0, 2027-01-02T10:22, 2027-01-02T12:50
  R267 ci :r267p1, 2027-01-02T12:55, 2027-01-02T13:35
  R267 merge :r267p2, 2027-01-02T13:35, 2027-01-02T13:45
  R267 Live :milestone, r267m, 2027-01-02T13:45, 0m
  section RELEASE-268
  R268 agents :active, r268p0, 2027-01-02T11:20, 2027-01-02T11:50
  R268 ci :r268p1, 2027-01-02T11:50, 2027-01-02T12:30
  R268 merge :r268p2, 2027-01-02T12:30, 2027-01-02T12:40
  R268 Live :milestone, r268m, 2027-01-02T12:40, 0m
```

### RELEASE-267 — CI speed rules and a CI optimization audit skill

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**02 Jan ~13:45**</sub> | <sub>own run (not opened yet)</sub> | <sub>follow-up agent, then CI</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>10:22</sub> | <sub>12:50</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>12:55</sub> | <sub>13:35</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>13:35</sub> | <sub>13:45</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL581`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>CI speed guidance in delivery and new ci-optimization-audit skill</sub> | <sub>02 Jan ~11:55</sub> | <sub>—</sub> |
| <sub>`DL589`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Add second-pass findings to the audit skill and script</sub> | <sub>02 Jan ~12:50</sub> | <sub>—</sub> |
| <sub>`DL591`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>CI templates: drop cargo check, prebuilt sqlx-cli, restore-only pnpm cache</sub> | <sub>02 Jan ~12:50</sub> | <sub>—</sub> |
| <sub>`DL583`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Refocus the CI audit on run speed, duplicate tests and e2e browser reuse</sub> | <sub>02 Jan</sub> | <sub>—</sub> |
| <sub>`DL584`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Research CI speed and test quality checks for the audit skill</sub> | <sub>02 Jan</sub> | <sub>—</sub> |
| <sub>`DL588`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Script that collects CI timings and check evidence for the audit, no model</sub> | <sub>02 Jan</sub> | <sub>—</sub> |

</details>

### RELEASE-268 — Full Progress stays true (status from merges, no false Needs you)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**02 Jan ~12:40**</sub> | <sub>[PR #402](https://github.com/luis-mc/dev-standards/pull/402)</sub> | <sub>PR 402 in CI</sub> |

**RELEASE-268 CI as of 11:47 UTC** · CI 4 workflows: 1 running, 3 passed

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>Plugin smoke</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>11:44 UTC</sub> | <sub>in 35s</sub> | <sub>[Plugin smoke run 53292662829 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/53292662829 "Plugin smoke run 53292662829 · push on main")</sub> |
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>11:44 UTC</sub> | <sub>in 18s</sub> | <sub>[secret-scan run 53292662820 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/53292662820 "secret-scan run 53292662820 · push on main")</sub> |
| <sub>spec-lint</sub> | <sub>![Running](https://img.shields.io/badge/running-bf8700?style=flat-square)</sub> | <sub>11:44 UTC</sub> | <sub>elapsed 2m 34s</sub> | <sub>[spec-lint run 53292662917 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/53292662917 "spec-lint run 53292662917 · push on main")</sub> |
| <sub>Train cleanup</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>11:44 UTC</sub> | <sub>in 15s</sub> | <sub>[Train cleanup run 53292662819 · pull request on DL586-integration](https://github.com/luis-mc/dev-standards/actions/runs/53292662819 "Train cleanup run 53292662819 · pull request on DL586-integration")</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>11:20</sub> | <sub>11:50</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>11:50</sub> | <sub>12:30</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>12:30</sub> | <sub>12:40</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL587`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Auto Built/Live, no auto Needs you, lock guard, drift check, pointer page</sub> | <sub>02 Jan</sub> | <sub>—</sub> |

</details>

### RELEASE-269 — Release: range secret scan and mixed security audit

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![To do](https://img.shields.io/badge/To%20do-57606a?style=flat-square)</sub> | <sub>**—**</sub> | <sub>own run (not opened yet)</sub> | <sub>—</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL592`</sub> | <sub>![To do](https://img.shields.io/badge/To%20do-57606a?style=flat-square)</sub> | <sub>Secret scan: new commits per push, full history nightly and on config change</sub> | <sub>—</sub> | <sub>—</sub> |
| <sub>`DL593`</sub> | <sub>![To do](https://img.shields.io/badge/To%20do-57606a?style=flat-square)</sub> | <sub>Security audit: script collects, model judges, finds become rules</sub> | <sub>—</sub> | <sub>—</sub> |

</details>

</details>

## Running outside a release (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL562`</sub> | <sub>Watch delivery events for this session (wake watcher)</sub> | <sub>09 Jan ~23:59</sub> | <sub>runs until the session ends; owner chose a week-ahead Expected</sub> |

</details>

## Shipped in the last 48 hours (7)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL590`</sub> | <sub>Study: how each audit runs (model, script, mix) and the best design</sub> | <sub>—</sub> | <sub>02 Jan 11:31</sub> |
| <sub>`DL585`</sub> | <sub>Find why Full Progress goes stale, shows wrong releases and false Needs you</sub> | <sub>—</sub> | <sub>02 Jan 10:36</sub> |
| <sub>`DL582`</sub> | <sub>Study a public Actions-savings skill for ideas for the CI audit</sub> | <sub>—</sub> | <sub>02 Jan 10:21</sub> |
| <sub>`DL578`</sub> | <sub>RELEASE-266: late rows keep their status, never auto Needs you</sub> | <sub>RELEASE-266</sub> | <sub>02 Jan 09:56</sub> |
| <sub>`DL579`</sub> | <sub>Overdue sweep marks rows late; Needs you only with an owner reason</sub> | <sub>DL578</sub> | <sub>02 Jan 09:56</sub> |
| <sub>`DL576`</sub> | <sub>RELEASE-265: DL-18 not applicable for repos with no production deploy</sub> | <sub>RELEASE-265</sub> | <sub>02 Jan 09:06</sub> |
| <sub>`DL577`</sub> | <sub>DL-18 smoke: per-repo not-applicable setting</sub> | <sub>DL576</sub> | <sub>02 Jan 09:05</sub> |

</details>

## All tasks by feature (1118)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>9</sub> | <sub>4</sub> | <sub>565</sub> | <sub>594</sub> | <sub>97%</sub> |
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
