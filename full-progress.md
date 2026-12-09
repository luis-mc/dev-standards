# Full Progress
**dev-standards** · updated 09 Dec 2026, 00:12 UTC · generated from `docs/project/registry.json` by luismc-docs 2.42.1

| Needs you | Running | Waiting | To do | Built | Live | Dropped |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| <sub>**1**</sub> | <sub>**1**</sub> | <sub>**1**</sub> | <sub>**2**</sub> | <sub>**1**</sub> | <sub>**970**</sub> | <sub>**28**</sub> |

![Needs you](https://img.shields.io/badge/1%20need%20you-cf222e?style=flat-square) `DL490` Host contract, neutral forge functions, adapter descriptor (D391 A,B,E)

## Releases in flight (2)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-239
  R239 ci :active, r239p0, 2026-12-09T00:10, 2026-12-09T00:40
  R239 merge :r239p1, 2026-12-09T00:40, 2026-12-09T00:45
  R239 Live :milestone, r239m, 2026-12-09T00:45, 0m
  section RELEASE-240
  R240 agents :r240p0, 2026-12-09T00:15, 2026-12-09T00:50
  R240 join :r240p1, 2026-12-09T00:50, 2026-12-09T00:55
  R240 ci :r240p2, 2026-12-09T00:55, 2026-12-09T01:25
  R240 merge :r240p3, 2026-12-09T01:25, 2026-12-09T01:30
  R240 Live :milestone, r240m, 2026-12-09T01:30, 0m
```

### RELEASE-239 — same-tree gate for CI jobs (D420)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Waiting](https://img.shields.io/badge/Waiting-8250df?style=flat-square)</sub> | <sub>**09 Dec ~00:45**</sub> | <sub>own run (not opened yet)</sub> | <sub>CI 30 min from the 00:10 PR, then the watcher merge</sub> |

| CI workflow | State | Started | Time | Run |
|:--|:--|:-:|--:|:-:|
| <sub>secret-scan</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>00:09 UTC</sub> | <sub>0m 22s</sub> | <sub>[secret-scan run 48193476181 · pull request on DL487-integration](https://github.com/luis-mc/dev-standards/actions/runs/48193476181 "secret-scan run 48193476181 · pull request on DL487-integration")</sub> |
| <sub>spec-lint</sub> | <sub>![Running](https://img.shields.io/badge/running-bf8700?style=flat-square)</sub> | <sub>00:09 UTC</sub> | <sub>elapsed 2m 47s</sub> | <sub>[spec-lint run 48193476205 · pull request on DL487-integration](https://github.com/luis-mc/dev-standards/actions/runs/48193476205 "spec-lint run 48193476205 · pull request on DL487-integration")</sub> |
| <sub>template-build</sub> | <sub>![Live](https://img.shields.io/badge/passed-1a7f37?style=flat-square)</sub> | <sub>00:09 UTC</sub> | <sub>1m 18s</sub> | <sub>[template-build run 48193476124 · pull request on DL487-integration](https://github.com/luis-mc/dev-standards/actions/runs/48193476124 "template-build run 48193476124 · pull request on DL487-integration")</sub> |

<sub>CI as of 09 Dec 00:12 UTC · CI 3 workflows: 1 running, 2 passed</sub>

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Ci</sub> | <sub>00:10</sub> | <sub>00:40</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>00:40</sub> | <sub>00:45</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL488`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Same-tree gate for plugin-smoke, secret-scan, template-build (D420)</sub> | <sub>09 Dec</sub> | <sub>—</sub> |

</details>

### RELEASE-240 — CI host contract, stage 3 first pieces (D391)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**09 Dec ~01:30**</sub> | <sub>own run (not opened yet)</sub> | <sub>agent 35 min from 00:15, CI 30 min after the join</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>00:15</sub> | <sub>00:50</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>00:50</sub> | <sub>00:55</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>00:55</sub> | <sub>01:25</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>01:25</sub> | <sub>01:30</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL490`</sub> | <sub>![Needs you](https://img.shields.io/badge/Needs%20you-cf222e?style=flat-square)</sub> | <sub>Host contract, neutral forge functions, adapter descriptor (D391 A,B,E)</sub> | <sub>09 Dec ~00:40</sub> | <sub>—</sub> |

</details>

</details>

## Needs you (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL490`</sub> | <sub>Host contract, neutral forge functions, adapter descriptor (D391 A,B,E)</sub> | <sub>09 Dec ~00:40</sub> | <sub>default ETA, other: 30 min</sub> |

</details>

## Waiting and on hold (1)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL487`</sub> | <sub>RELEASE-239: same-tree gate for CI jobs (D420)</sub> | <sub>09 Dec ~00:45</sub> | <sub>CI 30 min from the 00:10 PR, then the watcher merge</sub> |

</details>

## To do (2)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL484`</sub> | <sub>Progress branch on by default, asked in plugin setup (D433)</sub> | <sub>—</sub> | <sub>—</sub> |
| <sub>`DS346`</sub> | <sub>Study: design-system parts proposed by a project</sub> | <sub>09 Dec ~06:00</sub> | <sub>decided D419; after DS347</sub> |

</details>

## Shipped in the last 48 hours (32)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DS347`</sub> | <sub>CI-tool neutral core with a GitHub Actions adapter (D391)</sub> | <sub>—</sub> | <sub>09 Dec 00:10</sub> |
| <sub>`DL477`</sub> | <sub>Wake split: one writer per repo, per-session event reads</sub> | <sub>DL486</sub> | <sub>09 Dec 00:09</sub> |
| <sub>`DL486`</sub> | <sub>RELEASE-238: wake split, one writer per repo</sub> | <sub>RELEASE-238</sub> | <sub>09 Dec 00:09</sub> |
| <sub>`DL485`</sub> | <sub>Audit: every config key has a declared default (D434)</sub> | <sub>—</sub> | <sub>08 Dec 23:59</sub> |
| <sub>`DL480`</sub> | <sub>join.py: own commits after a squash merge; install hint (peer 3, 5)</sub> | <sub>DL482</sub> | <sub>08 Dec 23:37</sub> |
| <sub>`DL481`</sub> | <sub>fast_guards skips ignored tools; install phase name (peer 4, 6)</sub> | <sub>DL482</sub> | <sub>08 Dec 23:37</sub> |
| <sub>`DL482`</sub> | <sub>RELEASE-236: join after a squash merge, fast_guards, install phase</sub> | <sub>RELEASE-236</sub> | <sub>08 Dec 23:37</sub> |
| <sub>`DL483`</sub> | <sub>RELEASE-237: project record commit (docs only)</sub> | <sub>RELEASE-237</sub> | <sub>08 Dec 23:26</sub> |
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

## All tasks by feature (1004)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>4</sub> | <sub>1</sub> | <sub>469</sub> | <sub>490</sub> | <sub>98%</sub> |
| <sub>project</sub> | <sub>1</sub> | <sub>0</sub> | <sub>340</sub> | <sub>351</sub> | <sub>99%</sub> |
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
