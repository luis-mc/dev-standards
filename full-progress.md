# Full Progress
**dev-standards** · last update 17 Dec 2026, 21:57 UTC · generated from `docs/project/registry.json` by luismc-docs 2.50.1

| Needs you | Running | Built | Live in 24 h |
|:-:|:-:|:-:|:-:|
| <sub>**1**</sub> | <sub>**1**</sub> | <sub>**5**</sub> | <sub>**15**</sub> |

![Needs you](https://img.shields.io/badge/1%20need%20you-cf222e?style=flat-square) `DL563` RELEASE-261: overdue loop, stalled flag, progress sync, e2e enforcement

## Releases in flight (1)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-261
  R261 agents :done, r261p0, 2026-12-17T18:39, 2026-12-17T19:12
  R261 join :done, r261p1, 2026-12-17T19:12, 2026-12-17T19:20
  R261 ci :done, r261p2, 2026-12-17T19:20, 2026-12-17T19:40
  R261 merge :done, r261p3, 2026-12-17T19:40, 2026-12-17T19:50
  R261 Live :milestone, r261m, 2026-12-17T19:50, 0m
```

### RELEASE-261 — overdue loop, stalled flag, progress sync, e2e enforcement

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Needs you](https://img.shields.io/badge/Needs%20you-cf222e?style=flat-square)</sub> | <sub>**17 Dec ~19:50**</sub> | <sub>[PR #395](https://github.com/luis-mc/dev-standards/pull/395)</sub> | <sub>agents done; PR #395 CI ~15-20 min heavy areas, then watcher merge and fold</sub> |

**RELEASE-261 CI as of 21:57 UTC** · CI 4 workflows: 1 failed, 3 passed

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>Plugin smoke</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>19:45 UTC</sub> | <sub>in 33s</sub> | <sub>[Plugin smoke run 50141792334 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/50141792334 "Plugin smoke run 50141792334 · push on main")</sub> |
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>19:45 UTC</sub> | <sub>in 16s</sub> | <sub>[secret-scan run 50141792088 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/50141792088 "secret-scan run 50141792088 · push on main")</sub> |
| <sub>spec-lint</sub> | <sub>![Needs you](https://img.shields.io/badge/failed-cf222e?style=flat-square)</sub> | <sub>19:45 UTC</sub> | <sub>in 20s</sub> | <sub>[spec-lint run 50141792243 · push on main](https://github.com/luis-mc/dev-standards/actions/runs/50141792243 "spec-lint run 50141792243 · push on main")</sub> |
| <sub>Train cleanup</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>19:45 UTC</sub> | <sub>in 25s</sub> | <sub>[Train cleanup run 50141794246 · pull request on RELEASE-261-integration](https://github.com/luis-mc/dev-standards/actions/runs/50141794246 "Train cleanup run 50141794246 · pull request on RELEASE-261-integration")</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>18:39</sub> | <sub>19:12</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>19:12</sub> | <sub>19:20</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>19:20</sub> | <sub>19:40</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>19:40</sub> | <sub>19:50</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL564`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>agent-check clears a stalled agent found alive</sub> | <sub>17 Dec</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL565`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Overdue: wake at Expected+5, re-arm loop, sweep finds docs plugin</sub> | <sub>17 Dec</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL566`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Progress branch redraws within ~30 s of a record change</sub> | <sub>17 Dec</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL567`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>e2e enforced: smoke gate runs full e2e; join refuses required-not-run</sub> | <sub>17 Dec</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL568`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Merge catch-up: no repeat after clear, no Live before release</sub> | <sub>17 Dec</sub> | <sub>CI 1 workflows: 1 failed</sub> |

</details>

</details>

## Running outside a release (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL562`</sub> | <sub>Watch delivery events for this session (wake watcher)</sub> | <sub>17 Dec ~23:59</sub> | <sub>runs until the session ends</sub> |

</details>

## Shipped in the last 48 hours (15)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL558`</sub> | <sub>e2e gate runs specs no e2e_map entry names; doctor and gate list them</sub> | <sub>DL561</sub> | <sub>17 Dec 15:43</sub> |
| <sub>`DL559`</sub> | <sub>Cloud e2e-only: --no-publish in e2e-push message; publish failure exits 0</sub> | <sub>DL561</sub> | <sub>17 Dec 15:43</sub> |
| <sub>`DL561`</sub> | <sub>RELEASE-260: e2e unmapped specs and cloud e2e-only</sub> | <sub>RELEASE-260</sub> | <sub>17 Dec 15:43</sub> |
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

</details>

## All tasks by feature (1092)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>2</sub> | <sub>5</sub> | <sub>545</sub> | <sub>568</sub> | <sub>98%</sub> |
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
