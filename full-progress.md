# Full Progress
**dev-standards** · last update 28 Dec 2026, 00:54 UTC · generated from `docs/project/registry.json` by luismc-docs 2.50.2

| Needs you | Running | Built |
|:-:|:-:|:-:|
| <sub>**0**</sub> | <sub>**2**</sub> | <sub>**1**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (1)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-264
  R264 fix :active, r264p0, 2026-12-28T00:44, 2026-12-28T01:29
  R264 ci :r264p1, 2026-12-28T01:29, 2026-12-28T01:39
  R264 merge :r264p2, 2026-12-28T01:39, 2026-12-28T01:46
  R264 Live :milestone, r264m, 2026-12-28T01:46, 0m
```

### RELEASE-264 — far fewer ledger writes (watcher and hooks)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**28 Dec ~01:46**</sub> | <sub>[PR #398](https://github.com/luis-mc/dev-standards/pull/398)</sub> | <sub>one branch: 4 ledger pieces, tests, spec; then CI and merge</sub> |

**RELEASE-264 CI as of 00:54 UTC** · CI 2 workflows: 1 running, 1 queued

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>secret-scan</sub> | <sub>![Running](https://img.shields.io/badge/running-bf8700?style=flat-square)</sub> | <sub>00:54 UTC</sub> | <sub>elapsed 0s</sub> | <sub>[secret-scan run 52198303782 · pull request on RELEASE-264-integration](https://github.com/luis-mc/dev-standards/actions/runs/52198303782 "secret-scan run 52198303782 · pull request on RELEASE-264-integration")</sub> |
| <sub>spec-lint</sub> | <sub>![Waiting](https://img.shields.io/badge/queued-8250df?style=flat-square)</sub> | <sub>00:54 UTC</sub> | <sub>—</sub> | <sub>[spec-lint run 52198303800 · pull request on RELEASE-264-integration](https://github.com/luis-mc/dev-standards/actions/runs/52198303800 "spec-lint run 52198303800 · pull request on RELEASE-264-integration")</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Fix</sub> | <sub>00:44</sub> | <sub>01:29</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>01:29</sub> | <sub>01:39</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>01:39</sub> | <sub>01:46</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL575`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Ledger: prune old questions, skip no-op writes, heartbeat file, batch</sub> | <sub>28 Dec</sub> | <sub>CI 1 workflows: 1 passed</sub> |

</details>

</details>

## Running outside a release (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL562`</sub> | <sub>Watch delivery events for this session (wake watcher)</sub> | <sub>31 Dec ~23:59</sub> | <sub>runs until the session ends; owner chose a week-ahead Expected</sub> |

</details>

## All tasks by feature (1099)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>2</sub> | <sub>1</sub> | <sub>556</sub> | <sub>575</sub> | <sub>99%</sub> |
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
