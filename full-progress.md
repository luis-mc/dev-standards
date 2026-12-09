# Full Progress
**dev-standards** · updated 09 Dec 2026, 10:29 UTC · generated from `docs/project/registry.json` by luismc-docs 2.45.0

| Needs you | Waiting | Built | Live | Dropped |
|:-:|:-:|:-:|:-:|:-:|
| <sub>**2**</sub> | <sub>**3**</sub> | <sub>**2**</sub> | <sub>**962**</sub> | <sub>**28**</sub> |

![Needs you](https://img.shields.io/badge/2%20need%20you-cf222e?style=flat-square) `DS346` Study: design-system parts proposed by a project; `DS347` CI-tool neutral core with a GitHub Actions adapter (D391)

## Releases in flight (2)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-236
  R236 ci :done, r236p0, 2026-12-08T23:18, 2026-12-08T23:48
  R236 merge :done, r236p1, 2026-12-08T23:48, 2026-12-08T23:53
  R236 Live :milestone, r236m, 2026-12-08T23:53, 0m
  section RELEASE-237
  R237 ci :done, r237p0, 2026-12-08T23:22, 2026-12-08T23:52
  R237 merge :done, r237p1, 2026-12-08T23:52, 2026-12-08T23:57
  R237 Live :milestone, r237m, 2026-12-08T23:57, 0m
```

### RELEASE-236 — join after a squash merge, fast_guards, install phase

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Waiting](https://img.shields.io/badge/Waiting-8250df?style=flat-square)</sub> | <sub>**08 Dec ~23:53**</sub> | <sub>[PR #353](https://github.com/luis-mc/dev-standards/pull/353)</sub> | <sub>CI 30 min from the 23:18 PR, then the watcher merge</sub> |

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>23:18 UTC</sub> | <sub>0m 19s</sub> | <sub>[secret-scan run 48185400585 · pull request on DL482-integration](https://github.com/luis-mc/dev-standards/actions/runs/48185400585 "secret-scan run 48185400585 · pull request on DL482-integration")</sub> |
| <sub>spec-lint</sub> | <sub>![Needs you](https://img.shields.io/badge/failed-cf222e?style=flat-square)</sub> | <sub>23:18 UTC</sub> | <sub>4m 25s</sub> | <sub>[spec-lint run 48185400426 · pull request on DL482-integration](https://github.com/luis-mc/dev-standards/actions/runs/48185400426 "spec-lint run 48185400426 · pull request on DL482-integration")</sub> |

<sub>CI as of 08 Dec 23:28 UTC · CI 2 workflows: 1 failed, 1 passed</sub>

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Ci</sub> | <sub>23:18</sub> | <sub>23:48</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>23:48</sub> | <sub>23:53</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL480`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>join.py: own commits after a squash merge; install hint (peer 3, 5)</sub> | <sub>08 Dec</sub> | <sub>—</sub> |
| <sub>`DL481`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>fast_guards skips ignored tools; install phase name (peer 4, 6)</sub> | <sub>08 Dec</sub> | <sub>—</sub> |

</details>

### RELEASE-237 — project record commit (docs only)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Waiting](https://img.shields.io/badge/Waiting-8250df?style=flat-square)</sub> | <sub>**08 Dec ~23:57**</sub> | <sub>own run (not opened yet)</sub> | <sub>CI 30 min from the 23:22 PR, then the watcher merge</sub> |

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>23:19 UTC</sub> | <sub>0m 22s</sub> | <sub>[secret-scan run 48185608329 · pull request on DL483-integration](https://github.com/luis-mc/dev-standards/actions/runs/48185608329 "secret-scan run 48185608329 · pull request on DL483-integration")</sub> |
| <sub>spec-lint</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>23:19 UTC</sub> | <sub>0m 24s</sub> | <sub>[spec-lint run 48185608235 · pull request on DL483-integration](https://github.com/luis-mc/dev-standards/actions/runs/48185608235 "spec-lint run 48185608235 · pull request on DL483-integration")</sub> |
| <sub>Train cleanup</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>23:20 UTC</sub> | <sub>0m 16s</sub> | <sub>[Train cleanup run 48185802464 · pull request on DL483-integration](https://github.com/luis-mc/dev-standards/actions/runs/48185802464 "Train cleanup run 48185802464 · pull request on DL483-integration")</sub> |

<sub>CI as of 08 Dec 23:28 UTC · CI 3 workflows: 3 passed</sub>

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Ci</sub> | <sub>23:22</sub> | <sub>23:52</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>23:52</sub> | <sub>23:57</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |

</details>

</details>

## Needs you (2)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DS346`</sub> | <sub>Study: design-system parts proposed by a project</sub> | <sub>07 Dec ~09:00</sub> | <sub>proposal ready; waits on owner choice</sub> |
| <sub>`DS347`</sub> | <sub>CI-tool neutral core with a GitHub Actions adapter (D391)</sub> | <sub>03 Dec ~00:30</sub> | <sub>stages 1 and 2 live; any stage 3 needs the owner's go</sub> |

</details>

## Waiting and on hold (1)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL477`</sub> | <sub>Wake split: one writer per repo, per-session event reads</sub> | <sub>08 Dec ~22:30</sub> | <sub>RELEASE-236 merge, then spec; pane also shows waiting on you</sub> |

</details>

## Shipped in the last 48 hours (24)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL478`</sub> | <sub>RELEASE-235: Full Progress publisher uses the progress branch, repo-root paths</sub> | <sub>RELEASE-235</sub> | <sub>08 Dec 22:32</sub> |
| <sub>`DL479`</sub> | <sub>join.py: carry only own commits after a squash merge; install hint (peer 3, 5)</sub> | <sub>DL478</sub> | <sub>08 Dec 22:32</sub> |
| <sub>`DL474`</sub> | <sub>Release: progress branch</sub> | <sub>RELEASE-234</sub> | <sub>08 Dec 22:01</sub> |
| <sub>`DL476`</sub> | <sub>Progress branch build</sub> | <sub>DL474</sub> | <sub>08 Dec 22:01</sub> |
| <sub>`DL473`</sub> | <sub>Release: token plan part 3</sub> | <sub>RELEASE-233</sub> | <sub>08 Dec 21:53</sub> |
| <sub>`DL475`</sub> | <sub>Token plan part 3 build</sub> | <sub>DL473</sub> | <sub>08 Dec 21:53</sub> |
| <sub>`DL471`</sub> | <sub>Watcher pane polish from the peer</sub> | <sub>DL472</sub> | <sub>08 Dec 19:45</sub> |
| <sub>`DL472`</sub> | <sub>Release: watcher pane polish</sub> | <sub>RELEASE-232</sub> | <sub>08 Dec 19:45</sub> |
| <sub>`DL467`</sub> | <sub>Token plan part 2: cleanup, smoke, static text</sub> | <sub>DL466</sub> | <sub>08 Dec 19:41</sub> |
| <sub>`DL468`</sub> | <sub>Turn on watcher.auto_close here</sub> | <sub>DL469</sub> | <sub>08 Dec 19:41</sub> |
| <sub>`DL469`</sub> | <sub>Release: publisher loop fix, pane polish</sub> | <sub>RELEASE-231</sub> | <sub>08 Dec 19:41</sub> |
| <sub>`DL470`</sub> | <sub>Publisher: no republish on its own write</sub> | <sub>DL469</sub> | <sub>08 Dec 19:41</sub> |
| <sub>`DL461`</sub> | <sub>Release: token plan</sub> | <sub>RELEASE-228</sub> | <sub>08 Dec 19:40</sub> |
| <sub>`DL462`</sub> | <sub>Join: peer cloud reader, status line, publisher module</sub> | <sub>DL461</sub> | <sub>08 Dec 19:40</sub> |
| <sub>`DL463`</sub> | <sub>Ship the Full Progress publisher module in luismc-docs</sub> | <sub>DL461</sub> | <sub>08 Dec 19:40</sub> |
| <sub>`DL466`</sub> | <sub>Release: token plan, part 2</sub> | <sub>RELEASE-230</sub> | <sub>08 Dec 19:40</sub> |
| <sub>`DL460`</sub> | <sub>Token plan: no model turn when nothing changed</sub> | <sub>DL461</sub> | <sub>08 Dec 19:39</sub> |
| <sub>`DL464`</sub> | <sub>Release: tracker gap</sub> | <sub>RELEASE-229</sub> | <sub>08 Dec 19:05</sub> |
| <sub>`DL465`</sub> | <sub>Tracker: --release none and merge-into</sub> | <sub>DL464</sub> | <sub>08 Dec 19:05</sub> |
| <sub>`DL458`</sub> | <sub>Wake: cloud run check and shared-branch agents</sub> | <sub>DL457</sub> | <sub>08 Dec 18:32</sub> |
| <sub>`DL459`</sub> | <sub>Join: peer wake status, Watcher pane, corner window</sub> | <sub>DL457</sub> | <sub>08 Dec 18:32</sub> |
| <sub>`DL457`</sub> | <sub>Release: wake run check</sub> | <sub>RELEASE-227</sub> | <sub>08 Dec 18:31</sub> |
| <sub>`DL456`</sub> | <sub>RELEASE: agent wake script</sub> | <sub>RELEASE-226</sub> | <sub>08 Dec 09:14</sub> |
| <sub>`DS353`</sub> | <sub>Agent wake script (from a peer)</sub> | <sub>DL456</sub> | <sub>08 Dec 09:14</sub> |

</details>

## All tasks by feature (997)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>3</sub> | <sub>2</sub> | <sub>462</sub> | <sub>483</sub> | <sub>98%</sub> |
| <sub>project</sub> | <sub>2</sub> | <sub>0</sub> | <sub>339</sub> | <sub>351</sub> | <sub>99%</sub> |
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
