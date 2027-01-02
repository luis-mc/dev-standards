# Full Progress
**dev-standards** · last update 02 Jan 2027, 09:40 UTC · generated from `docs/project/registry.json` by luismc-docs 2.50.3

| Needs you | Running | Built | Live in 24 h |
|:-:|:-:|:-:|:-:|
| <sub>**0**</sub> | <sub>**2**</sub> | <sub>**1**</sub> | <sub>**2**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (1)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-266
  R266 agents :done, r266p0, 2027-01-02T09:04, 2027-01-02T09:40
  R266 ci :active, r266p1, 2027-01-02T09:40, 2027-01-02T10:20
  R266 merge :r266p2, 2027-01-02T10:20, 2027-01-02T10:30
  R266 Live :milestone, r266m, 2027-01-02T10:30, 0m
```

### RELEASE-266 — late rows keep their status, never auto Needs you

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**02 Jan ~10:30**</sub> | <sub>[PR #401](https://github.com/luis-mc/dev-standards/pull/401)</sub> | <sub>one agent ~40 min, CI ~40 min; waits on RELEASE-265</sub> |

**RELEASE-266 CI as of 09:40 UTC** · CI 2 workflows: 1 running, 1 passed

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>09:37 UTC</sub> | <sub>in 22s</sub> | <sub>[secret-scan run 53279444298 · pull request on DL578-integration](https://github.com/luis-mc/dev-standards/actions/runs/53279444298 "secret-scan run 53279444298 · pull request on DL578-integration")</sub> |
| <sub>spec-lint</sub> | <sub>![Running](https://img.shields.io/badge/running-bf8700?style=flat-square)</sub> | <sub>09:37 UTC</sub> | <sub>elapsed 2m 14s</sub> | <sub>[spec-lint run 53279444358 · pull request on DL578-integration](https://github.com/luis-mc/dev-standards/actions/runs/53279444358 "spec-lint run 53279444358 · pull request on DL578-integration")</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>09:04</sub> | <sub>09:40</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>09:40</sub> | <sub>10:20</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>10:20</sub> | <sub>10:30</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL579`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Overdue sweep marks rows late; Needs you only with an owner reason</sub> | <sub>02 Jan</sub> | <sub>—</sub> |

</details>

</details>

## Running outside a release (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL562`</sub> | <sub>Watch delivery events for this session (wake watcher)</sub> | <sub>09 Jan ~23:59</sub> | <sub>runs until the session ends; owner chose a week-ahead Expected</sub> |

</details>

## Shipped in the last 48 hours (2)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL576`</sub> | <sub>RELEASE-265: DL-18 not applicable for repos with no production deploy</sub> | <sub>RELEASE-265</sub> | <sub>02 Jan 09:06</sub> |
| <sub>`DL577`</sub> | <sub>DL-18 smoke: per-repo not-applicable setting</sub> | <sub>DL576</sub> | <sub>02 Jan 09:05</sub> |

</details>

## All tasks by feature (1103)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>2</sub> | <sub>1</sub> | <sub>560</sub> | <sub>579</sub> | <sub>99%</sub> |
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
