# Full Progress
**dev-standards** · updated 12 Dec 2026, 09:24 UTC · generated from `docs/project/registry.json` by luismc-docs 2.46.1

| Running | Waiting | Built | Live | Dropped |
|:-:|:-:|:-:|:-:|:-:|
| <sub>**1**</sub> | <sub>**1**</sub> | <sub>**1**</sub> | <sub>**1038**</sub> | <sub>**28**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (1)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-254
  R254 ci :active, r254p0, 2026-12-12T09:14, 2026-12-12T09:25
  R254 merge :r254p1, 2026-12-12T09:25, 2026-12-12T09:35
  R254 Live :milestone, r254m, 2026-12-12T09:35, 0m
```

### RELEASE-254 — Release: wake no longer replays old events (DL547)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**12 Dec ~09:35**</sub> | <sub>[PR #388](https://github.com/luis-mc/dev-standards/pull/388)</sub> | <sub>CI rerun 3-5 min after note fix, then watcher merge</sub> |

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>Plugin smoke</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>09:20 UTC</sub> | <sub>0m 28s</sub> | <sub>[Plugin smoke run 48957152069 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/48957152069 "Plugin smoke run 48957152069 · push on main")</sub> |
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>09:20 UTC</sub> | <sub>0m 12s</sub> | <sub>[secret-scan run 48957152190 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/48957152190 "secret-scan run 48957152190 · push on main")</sub> |
| <sub>spec-lint</sub> | <sub>![Needs you](https://img.shields.io/badge/failed-cf222e?style=flat-square)</sub> | <sub>09:20 UTC</sub> | <sub>0m 17s</sub> | <sub>[spec-lint run 48957152071 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/48957152071 "spec-lint run 48957152071 · push on main")</sub> |
| <sub>Train cleanup</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>09:20 UTC</sub> | <sub>0m 19s</sub> | <sub>[Train cleanup run 48957152545 · pull request on DL547-integration](https://github.com/luis-mc/dev-standards/actions/runs/48957152545 "Train cleanup run 48957152545 · pull request on DL547-integration")</sub> |

<sub>CI as of 12 Dec 09:23 UTC · CI 4 workflows: 1 failed, 3 passed</sub>

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Ci</sub> | <sub>09:14</sub> | <sub>09:25</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>09:25</sub> | <sub>09:35</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL547`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Wake: a new or cleared session starts at the latest event, no replay</sub> | <sub>12 Dec</sub> | <sub>CI 3 workflows: 3 passed</sub> |

</details>

</details>

## Waiting and on hold (1)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DS346`</sub> | <sub>Study: design-system parts proposed by a project</sub> | <sub>16 Dec ~10:00</sub> | <sub>weekly check whether the proposing project built its parts (owner, 09 Dec)</sub> |

</details>

## Shipped in the last 48 hours (14)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL542`</sub> | <sub>Watcher re-arm: verify pid is a watcher on Windows; drop dead ledger rows</sub> | <sub>DL544</sub> | <sub>10 Dec 17:08</sub> |
| <sub>`DL543`</sub> | <sub>Refresh a release branch on main: change-note hook and join --create</sub> | <sub>DL544</sub> | <sub>10 Dec 17:08</sub> |
| <sub>`DL544`</sub> | <sub>RELEASE: test-cost baseline, pre-push gate check, re-arm and join fixes</sub> | <sub>RELEASE-253</sub> | <sub>10 Dec 17:08</sub> |
| <sub>`DL545`</sub> | <sub>Test-cost lint: dated baseline for existing findings at install</sub> | <sub>DL544</sub> | <sub>10 Dec 17:08</sub> |
| <sub>`DL546`</sub> | <sub>Pre-push refuses a push after a failed or stale gate result</sub> | <sub>DL544</sub> | <sub>10 Dec 17:08</sub> |
| <sub>`DL541`</sub> | <sub>Watcher refreshes CI and the progress page with no model</sub> | <sub>DS359</sub> | <sub>10 Dec 16:01</sub> |
| <sub>`DS359`</sub> | <sub>RELEASE: Full Progress CI snapshot fixes from peer</sub> | <sub>RELEASE-252</sub> | <sub>10 Dec 16:01</sub> |
| <sub>`DS360`</sub> | <sub>Full Progress: fresh or stale-marked CI, no Expected on hold, CI per release</sub> | <sub>DS359</sub> | <sub>10 Dec 16:01</sub> |
| <sub>`DL537`</sub> | <sub>RELEASE: CI installer fixes from peer CRSP801</sub> | <sub>RELEASE-251</sub> | <sub>10 Dec 15:41</sub> |
| <sub>`DL538`</sub> | <sub>Installer: reviewable merge for project-edited files with no install record</sub> | <sub>DL537</sub> | <sub>10 Dec 15:41</sub> |
| <sub>`DL539`</sub> | <sub>Gate TS steps follow the repo's task runner</sub> | <sub>DL537</sub> | <sub>10 Dec 15:41</sub> |
| <sub>`DL540`</sub> | <sub>Shipped files pass the pre-commit secret pattern scan</sub> | <sub>DL537</sub> | <sub>10 Dec 15:41</sub> |
| <sub>`DL535`</sub> | <sub>RELEASE: waiting on another project</sub> | <sub>RELEASE-250</sub> | <sub>10 Dec 15:04</sub> |
| <sub>`DL536`</sub> | <sub>Waiting on another project: waits_on project; status line honours it</sub> | <sub>DL535</sub> | <sub>10 Dec 15:04</sub> |

</details>

## All tasks by feature (1069)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>1</sub> | <sub>1</sub> | <sub>530</sub> | <sub>548</sub> | <sub>99%</sub> |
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
