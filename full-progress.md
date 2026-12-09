# Full Progress
**dev-standards** · updated 09 Dec 2026, 14:53 UTC · generated from `docs/project/registry.json` by luismc-docs 2.46.1

| Needs you | Running | Waiting | To do | Built | Live | Dropped |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| <sub>**3**</sub> | <sub>**8**</sub> | <sub>**1**</sub> | <sub>**1**</sub> | <sub>**11**</sub> | <sub>**995**</sub> | <sub>**28**</sub> |

![Needs you](https://img.shields.io/badge/3%20need%20you-cf222e?style=flat-square) `DL523` D391 piece G: spec wording neutral, host contract section; `DL525` D391 piece I: shell-runner adapter; `DL528` Fold commit names the release, not the train ID

## Releases in flight (3)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-245
  R245 agents :active, r245p0, 2026-12-09T14:40, 2026-12-09T17:00
  R245 join :r245p1, 2026-12-09T17:00, 2026-12-09T17:20
  R245 ci :r245p2, 2026-12-09T17:20, 2026-12-09T17:40
  R245 merge :r245p3, 2026-12-09T17:40, 2026-12-09T17:45
  R245 install :r245p4, 2026-12-09T17:45, 2026-12-09T17:50
  R245 Live :milestone, r245m, 2026-12-09T17:50, 0m
  section RELEASE-246
  R246 agents :active, r246p0, 2026-12-09T14:20, 2026-12-09T15:45
  R246 join :r246p1, 2026-12-09T15:45, 2026-12-09T16:00
  R246 ci :r246p2, 2026-12-09T16:00, 2026-12-09T16:20
  R246 merge :r246p3, 2026-12-09T16:20, 2026-12-09T16:25
  R246 install :r246p4, 2026-12-09T16:25, 2026-12-09T16:30
  R246 Live :milestone, r246m, 2026-12-09T16:30, 0m
  section RELEASE-247
  R247 agents :active, r247p0, 2026-12-09T14:40, 2026-12-09T15:45
  R247 join :r247p1, 2026-12-09T15:45, 2026-12-09T15:55
  R247 ci :r247p2, 2026-12-09T15:55, 2026-12-09T16:10
  R247 merge :r247p3, 2026-12-09T16:10, 2026-12-09T16:15
  R247 install :r247p4, 2026-12-09T16:15, 2026-12-09T16:20
  R247 Live :milestone, r247m, 2026-12-09T16:20, 0m
```

### RELEASE-245 — RELEASE: D391 stage 3 rest (C rest, D, F, H, I, G)

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**09 Dec ~17:50**</sub> | <sub>own run (not opened yet)</sub> | <sub>wave 2 (H, I) waits on DL510's forge; G last</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>14:40</sub> | <sub>17:00</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>17:00</sub> | <sub>17:20</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>17:20</sub> | <sub>17:40</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>17:40</sub> | <sub>17:45</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Install</sub> | <sub>17:45</sub> | <sub>17:50</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL510`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>C1 rest: delivery_watch raw gh calls to neutral</sub> | <sub>09 Dec ~15:45</sub> | <sub>—</sub> |
| <sub>`DL511`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>C3 rest: seams to neutral shapes, then move 4 scripts</sub> | <sub>09 Dec ~15:45</sub> | <sub>—</sub> |
| <sub>`DL529`</sub> | <sub>![To do](https://img.shields.io/badge/To%20do-57606a?style=flat-square)</sub> | <sub>False 'ended with no push' for background agents</sub> | <sub>09 Dec ~17:00</sub> | <sub>—</sub> |
| <sub>`DL523`</sub> | <sub>![Needs you](https://img.shields.io/badge/Needs%20you-cf222e?style=flat-square)</sub> | <sub>D391 piece G: spec wording neutral, host contract section</sub> | <sub>09 Dec ~16:00</sub> | <sub>—</sub> |
| <sub>`DL525`</sub> | <sub>![Needs you](https://img.shields.io/badge/Needs%20you-cf222e?style=flat-square)</sub> | <sub>D391 piece I: shell-runner adapter</sub> | <sub>09 Dec ~16:05</sub> | <sub>—</sub> |
| <sub>`DL521`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>D391 piece D: hook command matching from an adapter table</sub> | <sub>09 Dec</sub> | <sub>—</sub> |
| <sub>`DL522`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>D391 piece F: one ci_output helper for step outputs</sub> | <sub>09 Dec</sub> | <sub>—</sub> |
| <sub>`DL524`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>D391 piece H: claude-setup path for another CI service</sub> | <sub>09 Dec</sub> | <sub>—</sub> |

</details>

### RELEASE-246 — RELEASE: test-cost checks from the peer study

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**09 Dec ~16:30**</sub> | <sub>own run (not opened yet)</sub> | <sub>DL528 last agent ~15:45, CI ~15-20 min</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>14:20</sub> | <sub>15:45</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>15:45</sub> | <sub>16:00</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>16:00</sub> | <sub>16:20</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>16:20</sub> | <sub>16:25</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Install</sub> | <sub>16:25</sub> | <sub>16:30</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL528`</sub> | <sub>![Needs you](https://img.shields.io/badge/Needs%20you-cf222e?style=flat-square)</sub> | <sub>Fold commit names the release, not the train ID</sub> | <sub>09 Dec ~15:45</sub> | <sub>—</sub> |
| <sub>`DL513`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>CI report: gate time, cache fallback count, shard max/mean ratio</sub> | <sub>09 Dec</sub> | <sub>—</sub> |
| <sub>`DL514`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Shard check fails above 1.25 and refreshes weights</sub> | <sub>09 Dec</sub> | <sub>—</sub> |
| <sub>`DL515`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Lint: silent \|\| fallback and upload with no download</sub> | <sub>09 Dec</sub> | <sub>—</sub> |
| <sub>`DL516`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>PR test-budget line on by default</sub> | <sub>09 Dec</sub> | <sub>—</sub> |
| <sub>`DL517`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Check the timing artifact is uploaded</sub> | <sub>09 Dec</sub> | <sub>—</sub> |
| <sub>`DL518`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Test-cost guidance: six lines from the peer study</sub> | <sub>09 Dec</sub> | <sub>—</sub> |
| <sub>`DL519`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Template ci.yml: release runs start slow jobs at once</sub> | <sub>09 Dec</sub> | <sub>—</sub> |
| <sub>`DL520`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Lint: test removal needs a Dup-test line</sub> | <sub>09 Dec</sub> | <sub>—</sub> |

</details>

### RELEASE-247 — RELEASE: Full Progress md and html agree

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**09 Dec ~16:20**</sub> | <sub>own run (not opened yet)</sub> | <sub>agents ~60 min, CI ~15 min measured</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>14:40</sub> | <sub>15:45</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>15:45</sub> | <sub>15:55</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>15:55</sub> | <sub>16:10</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>16:10</sub> | <sub>16:15</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Install</sub> | <sub>16:15</sub> | <sub>16:20</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DS354`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Full Progress md and html: one clock, one bucket set, same counters</sub> | <sub>09 Dec ~15:45</sub> | <sub>—</sub> |
| <sub>`DS357`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Clear the deleted Full Progress URL from the manifest</sub> | <sub>09 Dec ~15:20</sub> | <sub>—</sub> |

</details>

</details>

## Running outside a release (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DS355`</sub> | <sub>Watch delivery events for this session</sub> | <sub>09 Dec ~18:00</sub> | <sub>runs until the session ends</sub> |

</details>

## Waiting and on hold (1)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DS346`</sub> | <sub>Study: design-system parts proposed by a project</sub> | <sub>16 Dec ~10:00</sub> | <sub>weekly check whether the proposing project built its parts (owner, 09 Dec)</sub> |

</details>

## Shipped in the last 48 hours (57)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL503`</sub> | <sub>RELEASE-244: D391 callers C1 to C6 on neutral forge</sub> | <sub>RELEASE-244</sub> | <sub>09 Dec 10:31</sub> |
| <sub>`DL504`</sub> | <sub>C1 watcher: delivery_watch, ci_runs, delivery_wake on neutral forge</sub> | <sub>DL503</sub> | <sub>09 Dec 10:31</sub> |
| <sub>`DL505`</sub> | <sub>C2 hooks: hook_stop, hooklib, delivery_ledger on neutral forge</sub> | <sub>DL503</sub> | <sub>09 Dec 10:31</sub> |
| <sub>`DL506`</sub> | <sub>C3 template scripts on neutral forge</sub> | <sub>DL503</sub> | <sub>09 Dec 10:31</sub> |
| <sub>`DL507`</sub> | <sub>C4 join, cleanup, delivery_log, ci_skip_check on neutral forge</sub> | <sub>DL503</sub> | <sub>09 Dec 10:31</sub> |
| <sub>`DL508`</sub> | <sub>C5 artifact_prune, carry_plan, ci_rerun_first on neutral forge</sub> | <sub>DL503</sub> | <sub>09 Dec 10:31</sub> |
| <sub>`DL509`</sub> | <sub>C6 docs plugin ci_live, session start, pr_links on forge</sub> | <sub>DL503</sub> | <sub>09 Dec 10:31</sub> |
| <sub>`DL512`</sub> | <sub>Study: peer test speed and quality learnings for test-cost rule</sub> | <sub>—</sub> | <sub>09 Dec 09:18</sub> |
| <sub>`DL484`</sub> | <sub>Progress branch on by default, asked in plugin setup (D433)</sub> | <sub>DL501</sub> | <sub>09 Dec 01:18</sub> |
| <sub>`DL501`</sub> | <sub>RELEASE-243: progress branch on by default</sub> | <sub>RELEASE-243</sub> | <sub>09 Dec 01:18</sub> |
| <sub>`DL497`</sub> | <sub>RELEASE-242: wire test-cost checks, config defaults</sub> | <sub>RELEASE-242</sub> | <sub>09 Dec 01:07</sub> |
| <sub>`DL498`</sub> | <sub>Wire test-cost lint (strict) and budget into the gate and a write-time hook</sub> | <sub>DL497</sub> | <sub>09 Dec 01:07</sub> |
| <sub>`DL499`</sub> | <sub>Clear the 36 existing test-cost findings</sub> | <sub>DL497</sub> | <sub>09 Dec 01:07</sub> |
| <sub>`DL500`</sub> | <sub>Declare every config key's default (D434)</sub> | <sub>DL497</sub> | <sub>09 Dec 01:07</sub> |
| <sub>`DL502`</sub> | <sub>Switch this project's progress branch on</sub> | <sub>DL497</sub> | <sub>09 Dec 01:07</sub> |
| <sub>`DL492`</sub> | <sub>RELEASE-241: fewer and cheaper tests guidance</sub> | <sub>RELEASE-241</sub> | <sub>09 Dec 00:51</sub> |
| <sub>`DL493`</sub> | <sub>Test-cost guidance: rule and reference for fewer, cheaper tests</sub> | <sub>DL492</sub> | <sub>09 Dec 00:50</sub> |
| <sub>`DL494`</sub> | <sub>Test-cost lint: cross-product tests, time waits, tier timeouts</sub> | <sub>DL492</sub> | <sub>09 Dec 00:50</sub> |
| <sub>`DL495`</sub> | <sub>Test budget from timing artifacts and PR test line</sub> | <sub>DL492</sub> | <sub>09 Dec 00:50</sub> |
| <sub>`DL489`</sub> | <sub>RELEASE-240: CI host contract, stage 3 first pieces (D391)</sub> | <sub>RELEASE-240</sub> | <sub>09 Dec 00:36</sub> |
| <sub>`DL490`</sub> | <sub>Host contract, neutral forge functions, adapter descriptor (D391 A,B,E)</sub> | <sub>DL489</sub> | <sub>09 Dec 00:36</sub> |
| <sub>`DL491`</sub> | <sub>Progress branch refreshes on every record change</sub> | <sub>DL489</sub> | <sub>09 Dec 00:36</sub> |
| <sub>`DL496`</sub> | <sub>Progress md and html show the same tasks</sub> | <sub>DL489</sub> | <sub>09 Dec 00:36</sub> |
| <sub>`DL487`</sub> | <sub>RELEASE-239: same-tree gate for CI jobs (D420)</sub> | <sub>RELEASE-239</sub> | <sub>09 Dec 00:17</sub> |
| <sub>`DL488`</sub> | <sub>Same-tree gate for plugin-smoke, secret-scan, template-build (D420)</sub> | <sub>DL487</sub> | <sub>09 Dec 00:17</sub> |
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

## All tasks by feature (1047)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>8</sub> | <sub>11</sub> | <sub>494</sub> | <sub>529</sub> | <sub>96%</sub> |
| <sub>project</sub> | <sub>5</sub> | <sub>0</sub> | <sub>340</sub> | <sub>355</sub> | <sub>98%</sub> |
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
