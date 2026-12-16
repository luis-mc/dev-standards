# Full Progress
**dev-standards** · last update 16 Dec 2026, 22:49 UTC · generated from `docs/project/registry.json` by luismc-docs 2.49.0

| Needs you | Running |
|:-:|:-:|
| <sub>**0**</sub> | <sub>**7**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (2)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-256
  R256 agents :done, r256p0, 2026-12-16T22:10, 2026-12-16T22:30
  R256 join :done, r256p1, 2026-12-16T22:30, 2026-12-16T22:40
  R256 ci :active, r256p2, 2026-12-16T22:40, 2026-12-16T22:55
  R256 merge :r256p3, 2026-12-16T22:55, 2026-12-16T23:00
  R256 Live :milestone, r256m, 2026-12-16T23:00, 0m
  section RELEASE-257
  R257 agents :done, r257p0, 2026-12-16T22:10, 2026-12-16T22:30
  R257 join :done, r257p1, 2026-12-16T22:30, 2026-12-16T22:40
  R257 ci :active, r257p2, 2026-12-16T22:40, 2026-12-16T22:55
  R257 merge :r257p3, 2026-12-16T22:55, 2026-12-16T23:00
  R257 Live :milestone, r257m, 2026-12-16T23:00, 0m
```

### RELEASE-256 — Release: 13 generic design-system parts, spec only (DS346, D419)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**16 Dec ~23:00**</sub> | <sub>[PR #390](https://github.com/luis-mc/dev-standards/pull/390)</sub> | <sub>agent ~60 min once CPU is under 60%, then CI ~10 min</sub> |

**RELEASE-256 CI as of 22:49 UTC** · CI 4 workflows: 1 failed, 3 passed

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>Plugin smoke</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>22:48 UTC</sub> | <sub>in 31s</sub> | <sub>[Plugin smoke run 49924739211 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/49924739211 "Plugin smoke run 49924739211 · push on main")</sub> |
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>22:48 UTC</sub> | <sub>in 25s</sub> | <sub>[secret-scan run 49924739403 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/49924739403 "secret-scan run 49924739403 · push on main")</sub> |
| <sub>spec-lint</sub> | <sub>![Needs you](https://img.shields.io/badge/failed-cf222e?style=flat-square)</sub> | <sub>22:48 UTC</sub> | <sub>in 15s</sub> | <sub>[spec-lint run 49924739252 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/49924739252 "spec-lint run 49924739252 · push on main")</sub> |
| <sub>Train cleanup</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>22:48 UTC</sub> | <sub>in 15s</sub> | <sub>[Train cleanup run 49924738642 · pull request on DS361-integration](https://github.com/luis-mc/dev-standards/actions/runs/49924738642 "Train cleanup run 49924738642 · pull request on DS361-integration")</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>22:10</sub> | <sub>22:30</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>22:30</sub> | <sub>22:40</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>22:40</sub> | <sub>22:55</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>22:55</sub> | <sub>23:00</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DS346`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Study: design-system parts proposed by a project</sub> | <sub>16 Dec ~22:30</sub> | <sub>CI 1 workflows: 1 passed</sub> |

</details>

### RELEASE-257 — Release: peer CI findings (tests touched, CI cache, guards)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**16 Dec ~23:00**</sub> | <sub>own run (not opened yet)</sub> | <sub>—</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>22:10</sub> | <sub>22:30</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>22:30</sub> | <sub>22:40</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>22:40</sub> | <sub>22:55</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>22:55</sub> | <sub>23:00</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL552`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Brief: tests your change touches; READY ignores squashed history</sub> | <sub>16 Dec ~22:25</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL553`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>CI templates: no per-PR setup cache; needs follow downloads</sub> | <sub>16 Dec ~22:25</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL554`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Large-file guard at commit and push</sub> | <sub>16 Dec ~22:25</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL555`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>project_artifacts: errors to stderr only</sub> | <sub>16 Dec ~22:25</sub> | <sub>CI 1 workflows: 1 failed</sub> |

</details>

</details>

## Shipped in the last 48 hours (2)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL549`</sub> | <sub>Release: tests follow the code (DL550)</sub> | <sub>RELEASE-255</sub> | <sub>15 Dec 17:51</sub> |
| <sub>`DL550`</sub> | <sub>Tests follow the code: rule line, guidance, drop DL520 dup-check</sub> | <sub>DL549</sub> | <sub>15 Dec 17:51</sub> |

</details>

## All tasks by feature (1077)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>5</sub> | <sub>0</sub> | <sub>534</sub> | <sub>555</sub> | <sub>99%</sub> |
| <sub>project</sub> | <sub>2</sub> | <sub>0</sub> | <sub>347</sub> | <sub>359</sub> | <sub>99%</sub> |
| <sub>artifacts</sub> | <sub>0</sub> | <sub>0</sub> | <sub>75</sub> | <sub>75</sub> | <sub>100%</sub> |
| <sub>models</sub> | <sub>0</sub> | <sub>0</sub> | <sub>19</sub> | <sub>19</sub> | <sub>100%</sub> |
| <sub>delivery-plugin-review</sub> | <sub>0</sub> | <sub>0</sub> | <sub>16</sub> | <sub>17</sub> | <sub>100%</sub> |
| <sub>design-field-updates</sub> | <sub>0</sub> | <sub>0</sub> | <sub>15</sub> | <sub>15</sub> | <sub>100%</sub> |
| <sub>test-cost</sub> | <sub>0</sub> | <sub>0</sub> | <sub>13</sub> | <sub>13</sub> | <sub>100%</sub> |
| <sub>setup-offers</sub> | <sub>0</sub> | <sub>0</sub> | <sub>8</sub> | <sub>9</sub> | <sub>100%</sub> |
| <sub>design-starter</sub> | <sub>0</sub> | <sub>0</sub> | <sub>8</sub> | <sub>8</sub> | <sub>100%</sub> |
| <sub>transcript-folds</sub> | <sub>0</sub> | <sub>0</sub> | <sub>7</sub> | <sub>7</sub> | <sub>100%</sub> |

</details>

---
<sub>Written by script on every task change; no model, no tokens. The record is the source; edit it with <code>project_artifacts.py</code>, never this file.</sub>
