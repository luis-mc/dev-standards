# Full Progress
**dev-standards** · last update 17 Dec 2026, 15:42 UTC · generated from `docs/project/registry.json` by luismc-docs 2.50.1

| Needs you | Running | Built | Live in 24 h |
|:-:|:-:|:-:|:-:|
| <sub>**0**</sub> | <sub>**1**</sub> | <sub>**2**</sub> | <sub>**12**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (1)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-260
  R260 fix :r260p0, 2026-12-17T16:00, 2026-12-17T16:45
  R260 ci :r260p1, 2026-12-17T16:45, 2026-12-17T17:00
  R260 merge :r260p2, 2026-12-17T17:00, 2026-12-17T17:15
  R260 Live :milestone, r260m, 2026-12-17T17:15, 0m
```

### RELEASE-260 — e2e unmapped specs and cloud e2e-only

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**17 Dec ~17:15**</sub> | <sub>[PR #394](https://github.com/luis-mc/dev-standards/pull/394)</sub> | <sub>—</sub> |

**RELEASE-260 CI as of 15:42 UTC** · CI 4 workflows: 1 failed, 3 passed

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>Plugin smoke</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>15:42 UTC</sub> | <sub>in 39s</sub> | <sub>[Plugin smoke run 50091679424 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/50091679424 "Plugin smoke run 50091679424 · push on main")</sub> |
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>15:42 UTC</sub> | <sub>in 14s</sub> | <sub>[secret-scan run 50091679427 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/50091679427 "secret-scan run 50091679427 · push on main")</sub> |
| <sub>spec-lint</sub> | <sub>![Needs you](https://img.shields.io/badge/failed-cf222e?style=flat-square)</sub> | <sub>15:42 UTC</sub> | <sub>in 16s</sub> | <sub>[spec-lint run 50091679735 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/50091679735 "spec-lint run 50091679735 · push on main")</sub> |
| <sub>Train cleanup</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>15:42 UTC</sub> | <sub>in 18s</sub> | <sub>[Train cleanup run 50091682711 · pull request on DL561-integration](https://github.com/luis-mc/dev-standards/actions/runs/50091682711 "Train cleanup run 50091682711 · pull request on DL561-integration")</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Fix</sub> | <sub>16:00</sub> | <sub>16:45</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>16:45</sub> | <sub>17:00</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>17:00</sub> | <sub>17:15</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL558`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>e2e gate runs specs no e2e_map entry names; doctor and gate list them</sub> | <sub>17 Dec</sub> | <sub>—</sub> |
| <sub>`DL559`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Cloud e2e-only: --no-publish in e2e-push message; publish failure exits 0</sub> | <sub>17 Dec</sub> | <sub>—</sub> |

</details>

</details>

## Shipped in the last 48 hours (14)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL556`</sub> | <sub>Answer crsp e2e branch-gate questions (LOOK439 stale specs)</sub> | <sub>—</sub> | <sub>17 Dec 15:33</sub> |
| <sub>`DL557`</sub> | <sub>RELEASE-259: e2e unmapped specs and cloud e2e-only</sub> | <sub>RELEASE-259</sub> | <sub>17 Dec 15:20</sub> |
| <sub>`DL560`</sub> | <sub>Watcher: a later run on the same head never hides a failed run</sub> | <sub>DL557</sub> | <sub>17 Dec 15:20</sub> |
| <sub>`TF8`</sub> | <sub>RELEASE-258: transcript-folds unavailable-diff fold</sub> | <sub>RELEASE-258</sub> | <sub>17 Dec 14:51</sub> |
| <sub>`TF9`</sub> | <sub>Fold Bash diffs when bashEditDiff is unavailable</sub> | <sub>TF8</sub> | <sub>17 Dec 14:51</sub> |
| <sub>`DL554`</sub> | <sub>Large-file guard at commit and push</sub> | <sub>DL551</sub> | <sub>17 Dec 05:12</sub> |
| <sub>`DL555`</sub> | <sub>project_artifacts: errors to stderr only</sub> | <sub>DL551</sub> | <sub>17 Dec 05:12</sub> |
| <sub>`DL551`</sub> | <sub>Release: peer CI findings (tests touched, CI cache, guards)</sub> | <sub>RELEASE-257</sub> | <sub>17 Dec 05:11</sub> |
| <sub>`DL552`</sub> | <sub>Brief: tests your change touches; READY ignores squashed history</sub> | <sub>DL551</sub> | <sub>17 Dec 05:11</sub> |
| <sub>`DL553`</sub> | <sub>CI templates: no per-PR setup cache; needs follow downloads</sub> | <sub>DL551</sub> | <sub>17 Dec 05:11</sub> |
| <sub>`DS346`</sub> | <sub>Study: design-system parts proposed by a project</sub> | <sub>DS361</sub> | <sub>16 Dec 22:51</sub> |
| <sub>`DS361`</sub> | <sub>Release: 13 generic design-system parts, spec only (DS346, D419)</sub> | <sub>RELEASE-256</sub> | <sub>16 Dec 22:51</sub> |
| <sub>`DL549`</sub> | <sub>Release: tests follow the code (DL550)</sub> | <sub>RELEASE-255</sub> | <sub>15 Dec 17:51</sub> |
| <sub>`DL550`</sub> | <sub>Tests follow the code: rule line, guidance, drop DL520 dup-check</sub> | <sub>DL549</sub> | <sub>15 Dec 17:51</sub> |

</details>

## All tasks by feature (1085)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>1</sub> | <sub>2</sub> | <sub>542</sub> | <sub>561</sub> | <sub>99%</sub> |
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
