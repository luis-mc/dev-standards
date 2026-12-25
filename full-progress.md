# Full Progress
**dev-standards** · last update 25 Dec 2026, 12:17 UTC · generated from `docs/project/registry.json` by luismc-docs 2.50.2

| Needs you | Running | Built | Live in 24 h |
|:-:|:-:|:-:|:-:|
| <sub>**0**</sub> | <sub>**2**</sub> | <sub>**2**</sub> | <sub>**2**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (1)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-263
  R263 fix :active, r263p0, 2026-12-25T11:50, 2026-12-25T12:40
  R263 ci :r263p1, 2026-12-25T12:40, 2026-12-25T12:55
  R263 merge :r263p2, 2026-12-25T12:55, 2026-12-25T13:05
  R263 Live :milestone, r263m, 2026-12-25T13:05, 0m
```

### RELEASE-263 — Go gate step and test-cost lint in CI (peer crsp)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**25 Dec ~13:05**</sub> | <sub>[PR #397](https://github.com/luis-mc/dev-standards/pull/397)</sub> | <sub>two small installer fixes ~50 min; CI ~7 min; watcher merge ~5 min</sub> |

**RELEASE-263 CI as of 12:17 UTC** · CI 3 workflows: 1 running, 2 passed

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>12:13 UTC</sub> | <sub>in 25s</sub> | <sub>[secret-scan run 51783278317 · pull request on RELEASE-263-integration](https://github.com/luis-mc/dev-standards/actions/runs/51783278317 "secret-scan run 51783278317 · pull request on RELEASE-263-integration")</sub> |
| <sub>spec-lint</sub> | <sub>![Running](https://img.shields.io/badge/running-bf8700?style=flat-square)</sub> | <sub>12:13 UTC</sub> | <sub>elapsed 3m 23s</sub> | <sub>[spec-lint run 51783278303 · pull request on RELEASE-263-integration](https://github.com/luis-mc/dev-standards/actions/runs/51783278303 "spec-lint run 51783278303 · pull request on RELEASE-263-integration")</sub> |
| <sub>template-build</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>12:13 UTC</sub> | <sub>in 1m 15s</sub> | <sub>[template-build run 51783278272 · pull request on RELEASE-263-integration](https://github.com/luis-mc/dev-standards/actions/runs/51783278272 "template-build run 51783278272 · pull request on RELEASE-263-integration")</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Fix</sub> | <sub>11:50</sub> | <sub>12:40</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>12:40</sub> | <sub>12:55</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>12:55</sub> | <sub>13:05</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL572`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Installer: no unit-go when a Go test step exists; no flat -timeout</sub> | <sub>25 Dec</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL573`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>CI installer adds the test-cost lint to the lint job</sub> | <sub>25 Dec</sub> | <sub>CI 1 workflows: 1 passed</sub> |

</details>

</details>

## Running outside a release (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL562`</sub> | <sub>Watch delivery events for this session (wake watcher)</sub> | <sub>31 Dec ~23:59</sub> | <sub>runs until the session ends; owner chose a week-ahead Expected</sub> |

</details>

## Shipped in the last 48 hours (2)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL569`</sub> | <sub>RELEASE-262: claude-setup config key list matches the template</sub> | <sub>RELEASE-262</sub> | <sub>25 Dec 10:03</sub> |
| <sub>`DL570`</sub> | <sub>claude-setup: config key list and default zone match the template</sub> | <sub>DL569</sub> | <sub>25 Dec 10:03</sub> |

</details>

## All tasks by feature (1097)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>2</sub> | <sub>2</sub> | <sub>553</sub> | <sub>573</sub> | <sub>99%</sub> |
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
