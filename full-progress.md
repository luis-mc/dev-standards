# Full Progress
**dev-standards** · updated 15 Dec 2026, 17:50 UTC · generated from `docs/project/registry.json` by luismc-docs 2.46.1

| Running | Waiting | Built | Live | Dropped |
|:-:|:-:|:-:|:-:|:-:|
| <sub>**1**</sub> | <sub>**1**</sub> | <sub>**1**</sub> | <sub>**1040**</sub> | <sub>**28**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (1)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-255
  R255 agents :active, r255p0, 2026-12-15T17:30, 2026-12-15T18:05
  R255 join :r255p1, 2026-12-15T18:05, 2026-12-15T18:10
  R255 ci :r255p2, 2026-12-15T18:10, 2026-12-15T18:20
  R255 merge :r255p3, 2026-12-15T18:20, 2026-12-15T18:25
  R255 Live :milestone, r255m, 2026-12-15T18:25, 0m
```

### RELEASE-255 — Release: tests follow the code (DL550)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**15 Dec ~18:25**</sub> | <sub>[PR #389](https://github.com/luis-mc/dev-standards/pull/389)</sub> | <sub>—</sub> |

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>Plugin smoke</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>17:40 UTC</sub> | <sub>0m 22s</sub> | <sub>[Plugin smoke run 49605371829 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/49605371829 "Plugin smoke run 49605371829 · push on main")</sub> |
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>17:40 UTC</sub> | <sub>0m 20s</sub> | <sub>[secret-scan run 49605372208 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/49605372208 "secret-scan run 49605372208 · push on main")</sub> |
| <sub>spec-lint</sub> | <sub>![Needs you](https://img.shields.io/badge/failed-cf222e?style=flat-square)</sub> | <sub>17:40 UTC</sub> | <sub>0m 14s</sub> | <sub>[spec-lint run 49605371845 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/49605371845 "spec-lint run 49605371845 · push on main")</sub> |
| <sub>Train cleanup</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>17:40 UTC</sub> | <sub>0m 15s</sub> | <sub>[Train cleanup run 49605378111 · pull request on DL550-integration](https://github.com/luis-mc/dev-standards/actions/runs/49605378111 "Train cleanup run 49605378111 · pull request on DL550-integration")</sub> |

<sub>CI as of 15 Dec 17:50 UTC · CI 4 workflows: 1 failed, 3 passed</sub>

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>17:30</sub> | <sub>18:05</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>18:05</sub> | <sub>18:10</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>18:10</sub> | <sub>18:20</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>18:20</sub> | <sub>18:25</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL550`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Tests follow the code: rule line, guidance, drop DL520 dup-check</sub> | <sub>15 Dec</sub> | <sub>CI 3 workflows: 3 passed</sub> |

</details>

</details>

## Waiting and on hold (1)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DS346`</sub> | <sub>Study: design-system parts proposed by a project</sub> | <sub>16 Dec ~10:00</sub> | <sub>weekly check whether the proposing project built its parts (owner, 09 Dec)</sub> |

</details>

## All tasks by feature (1071)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>1</sub> | <sub>1</sub> | <sub>532</sub> | <sub>550</sub> | <sub>99%</sub> |
| <sub>project</sub> | <sub>1</sub> | <sub>0</sub> | <sub>347</sub> | <sub>358</sub> | <sub>99%</sub> |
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
