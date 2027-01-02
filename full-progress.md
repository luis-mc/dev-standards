# Full Progress
**dev-standards** · last update 02 Jan 2027, 17:54 UTC · generated from `docs/project/registry.json` by luismc-docs 2.52.0

| Needs you | Running | Built | Waiting | Live in 24 h |
|:-:|:-:|:-:|:-:|:-:|
| <sub>**0**</sub> | <sub>**7**</sub> | <sub>**17**</sub> | <sub>**3**</sub> | <sub>**36**</sub> |

![Live](https://img.shields.io/badge/nothing%20needs%20you-1a7f37?style=flat-square)

## Releases in flight (1)

<details open>
<summary><sub>Show / hide</sub></summary>

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'doneTaskBkgColor': '#DCEFE4', 'doneTaskBorderColor': '#17784A', 'activeTaskBkgColor': '#FBEBC8', 'activeTaskBorderColor': '#B26A00', 'taskBkgColor': '#DDE6FA', 'taskBorderColor': '#2D46C8', 'taskTextColor': '#141A23', 'taskTextDarkColor': '#141A23', 'taskTextOutsideColor': '#141A23', 'taskTextLightColor': '#141A23', 'todayLineColor': '#C0352B', 'gridColor': '#D5DAE1', 'sectionBkgColor': '#3D63DD', 'altSectionBkgColor': '#9A6BE8', 'sectionBkgColor2': '#3D63DD', 'fontSize': '12px'}, 'gantt': {'barHeight': 18, 'fontSize': 12, 'sectionFontSize': 12}}}%%
gantt
  dateFormat YYYY-MM-DDTHH:mm
  axisFormat %H:%M
  section RELEASE-274
  R274 agents :done, r274p0, 2027-01-02T16:34, 2027-01-02T17:45
  R274 join :active, r274p1, 2027-01-02T17:50, 2027-01-02T19:15
  R274 ci :r274p2, 2027-01-02T19:15, 2027-01-02T19:45
  R274 merge :r274p3, 2027-01-02T19:45, 2027-01-02T20:00
  R274 Live :milestone, r274m, 2027-01-02T20:00, 0m
```

### RELEASE-274 — Release: review wave 1, fast and trustworthy

<details open>
<summary><sub>Show / hide</sub></summary>

| Status | Expected live | Pull request | Basis |
|:--|:--|:--|:--|
| <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>**02 Jan ~20:00**</sub> | <sub>own run (not opened yet)</sub> | <sub>tenth agent joins and fills gaps</sub> |

| Phase | Start | End | State |
|:--|:-:|:-:|:--|
| <sub>Agents</sub> | <sub>16:34</sub> | <sub>17:45</sub> | <sub>![Live](https://img.shields.io/badge/done-1a7f37?style=flat-square)</sub> |
| <sub>Join</sub> | <sub>17:50</sub> | <sub>19:15</sub> | <sub>![Running](https://img.shields.io/badge/in%20progress-bf8700?style=flat-square)</sub> |
| <sub>Ci</sub> | <sub>19:15</sub> | <sub>19:45</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |
| <sub>Merge</sub> | <sub>19:45</sub> | <sub>20:00</sub> | <sub>![To do](https://img.shields.io/badge/next-57606a?style=flat-square)</sub> |

| Task | Status | Work | Expected | PR / CI |
|:--|:--|:--|:--|:--|
| <sub>`DL633`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Review gaps: tenth agent after the nine, before the join</sub> | <sub>02 Jan ~19:15</sub> | <sub>—</sub> |
| <sub>`DL634`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>agent-done ready should move the task row to Built; overdue row says so</sub> | <sub>02 Jan ~19:15</sub> | <sub>—</sub> |
| <sub>`DL635`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>QUIET wake counts no-push minutes from the wrong time</sub> | <sub>02 Jan ~19:15</sub> | <sub>—</sub> |
| <sub>`DL636`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>CI audit: three false positives and a 6000-file cap</sub> | <sub>02 Jan ~19:15</sub> | <sub>—</sub> |
| <sub>`DL637`</sub> | <sub>![Running](https://img.shields.io/badge/Running-bf8700?style=flat-square)</sub> | <sub>Progress branch page: feature links open a missing file</sub> | <sub>02 Jan ~19:15</sub> | <sub>—</sub> |
| <sub>`DL615`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Cheap hook entry, one full refusal, wake started from code</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL616`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>One dispatcher, async recorders, refusal report, typed launch, pre-flight</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL617`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Quiet wakes, default estimates extended by code, CI templates fixed</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL618`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Cost per task, test tamper check, merge mode by risk</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL619`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Docs hooks: early exit, cheap launcher, one stop check</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL620`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Code applies merge and CI events without a model turn</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL621`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Record status change under 1 s</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL622`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Record that merges cleanly across branches</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL623`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Docs checks: line endings, capped output, README claims</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL624`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Print a requirement, test links, context budget, major-change approval</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL625`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Audits: tracked files only, no false top findings, valid front matter</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL626`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Agent-tool audit, CI gates with SARIF, more rules, tool installer</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL627`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Status line, pre-commit and shipped CI files made fast</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL628`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Update offer only on real change, hardened preset</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL629`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Scripted claude-setup, one start command, scaffolder, doctor</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL630`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Hooks tested on Windows in CI</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |
| <sub>`DL631`</sub> | <sub>![Built](https://img.shields.io/badge/Built-0969da?style=flat-square)</sub> | <sub>Skill evals harness, release tags and pinning, cleanups</sub> | <sub>02 Jan</sub> | <sub>CI 1 workflows: 1 passed</sub> |

</details>

</details>

## Running outside a release (1)

<details open>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL562`</sub> | <sub>Watch delivery events for this session (wake watcher)</sub> | <sub>09 Jan ~23:59</sub> | <sub>runs until the session ends; owner chose a week-ahead Expected</sub> |

</details>

## Waiting and on hold (3)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Expected | Waiting on |
|:--|:--|:--|:--|
| <sub>`DL632`</sub> | <sub>Rerun the plugin review after wave 3</sub> | <sub>03 Jan ~02:00</sub> | <sub>after the review release is live</sub> |
| <sub>`DL638`</sub> | <sub>Research workflow layout; advisory check for too many runs and slow jobs</sub> | <sub>02 Jan ~22:30</sub> | <sub>agent after DL613 is live, about 2 h</sub> |
| <sub>`DL639`</sub> | <sub>Tree-match guard in CI templates: main skips runs the PR already passed</sub> | <sub>02 Jan ~22:30</sub> | <sub>agent after DL613 is live, about 2 h</sub> |

</details>

## Shipped in the last 48 hours (36)

<details>
<summary><sub>Show / hide</sub></summary>

| Task | Work | Release | Live since |
|:--|:--|:--|:--|
| <sub>`DL599`</sub> | <sub>Cloud agent create: require repo source; brief covers update, session list, id</sub> | <sub>DL603</sub> | <sub>02 Jan 17:10</sub> |
| <sub>`DL603`</sub> | <sub>Release: dead-code audit on large repos, delivery launch fixes</sub> | <sub>RELEASE-272</sub> | <sub>02 Jan 17:10</sub> |
| <sub>`DL604`</sub> | <sub>Dead-code audit: recursion crash, file cap, tool lookup, exclude .delivery</sub> | <sub>DL603</sub> | <sub>02 Jan 17:10</sub> |
| <sub>`DL605`</sub> | <sub>Launch checks: read-only agents exempt, check:branch mention, agent-eta, sources</sub> | <sub>DL603</sub> | <sub>02 Jan 17:10</sub> |
| <sub>`DL606`</sub> | <sub>Agent brief grants commit and push to its own branch in words</sub> | <sub>DL603</sub> | <sub>02 Jan 17:10</sub> |
| <sub>`DL608`</sub> | <sub>Performance audit: script collects, model judges</sub> | <sub>DL603</sub> | <sub>02 Jan 17:10</sub> |
| <sub>`DL609`</sub> | <sub>Compliance audit: script collects evidence, model judges</sub> | <sub>DL603</sub> | <sub>02 Jan 17:10</sub> |
| <sub>`DL610`</sub> | <sub>Dead-code audit: drop registry warnings; Rust test and interface attributes</sub> | <sub>DL603</sub> | <sub>02 Jan 17:10</sub> |
| <sub>`DL612`</sub> | <sub>Audit scripts crash on Windows on non-cp1252 text</sub> | <sub>DL603</sub> | <sub>02 Jan 17:10</sub> |
| <sub>`DL611`</sub> | <sub>Deep expert review of all plugins; report page</sub> | <sub>—</sub> | <sub>02 Jan 16:19</sub> |
| <sub>`DL600`</sub> | <sub>Release: CI audit points to the dead-code audit</sub> | <sub>RELEASE-271</sub> | <sub>02 Jan 15:16</sub> |
| <sub>`DL601`</sub> | <sub>CI audit skill: one line pointing to dead-code-audit</sub> | <sub>DL600</sub> | <sub>02 Jan 15:16</sub> |
| <sub>`DL602`</sub> | <sub>security-audit skill runs its script first (DL593 left the skill unchanged)</sub> | <sub>DL600</sub> | <sub>02 Jan 15:16</sub> |
| <sub>`DL596`</sub> | <sub>Release: dead and unconnected code audit</sub> | <sub>RELEASE-270</sub> | <sub>02 Jan 15:01</sub> |
| <sub>`DL597`</sub> | <sub>Code audit: unreached from shipped entry points, hidden lints, untested wiring</sub> | <sub>DL596</sub> | <sub>02 Jan 15:00</sub> |
| <sub>`DL593`</sub> | <sub>Security audit: script collects, model judges, finds become rules</sub> | <sub>DL594</sub> | <sub>02 Jan 14:07</sub> |
| <sub>`DL594`</sub> | <sub>Release: range secret scan and mixed security audit</sub> | <sub>RELEASE-269</sub> | <sub>02 Jan 14:07</sub> |
| <sub>`DL595`</sub> | <sub>CI audit script: unused builds, compile jobs with no cache, long steps per job</sub> | <sub>DL594</sub> | <sub>02 Jan 14:07</sub> |
| <sub>`DL598`</sub> | <sub>CI audit: report unit tests that launch a browser; add the test rule</sub> | <sub>DL594</sub> | <sub>02 Jan 14:07</sub> |
| <sub>`DL592`</sub> | <sub>Secret scan: new commits per push, full history nightly and on config change</sub> | <sub>DL594</sub> | <sub>02 Jan 14:06</sub> |
| <sub>`DL580`</sub> | <sub>RELEASE-267: CI speed rules and a CI optimization audit skill</sub> | <sub>RELEASE-267</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL581`</sub> | <sub>CI speed guidance in delivery and new ci-optimization-audit skill</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL583`</sub> | <sub>Refocus the CI audit on run speed, duplicate tests and e2e browser reuse</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL584`</sub> | <sub>Research CI speed and test quality checks for the audit skill</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL588`</sub> | <sub>Script that collects CI timings and check evidence for the audit, no model</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL589`</sub> | <sub>Add second-pass findings to the audit skill and script</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL590`</sub> | <sub>Study: how each audit runs (model, script, mix) and the best design</sub> | <sub>—</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL591`</sub> | <sub>CI templates: drop cargo check, prebuilt sqlx-cli, restore-only pnpm cache</sub> | <sub>DL580</sub> | <sub>02 Jan 13:00</sub> |
| <sub>`DL586`</sub> | <sub>RELEASE-268: Full Progress stays true (status from merges, no false Needs you)</sub> | <sub>RELEASE-268</sub> | <sub>02 Jan 11:48</sub> |
| <sub>`DL587`</sub> | <sub>Auto Built/Live, no auto Needs you, lock guard, drift check, pointer page</sub> | <sub>DL586</sub> | <sub>02 Jan 11:48</sub> |
| <sub>`DL585`</sub> | <sub>Find why Full Progress goes stale, shows wrong releases and false Needs you</sub> | <sub>—</sub> | <sub>02 Jan 10:36</sub> |
| <sub>`DL582`</sub> | <sub>Study a public Actions-savings skill for ideas for the CI audit</sub> | <sub>—</sub> | <sub>02 Jan 10:21</sub> |
| <sub>`DL578`</sub> | <sub>RELEASE-266: late rows keep their status, never auto Needs you</sub> | <sub>RELEASE-266</sub> | <sub>02 Jan 09:56</sub> |
| <sub>`DL579`</sub> | <sub>Overdue sweep marks rows late; Needs you only with an owner reason</sub> | <sub>DL578</sub> | <sub>02 Jan 09:56</sub> |
| <sub>`DL576`</sub> | <sub>RELEASE-265: DL-18 not applicable for repos with no production deploy</sub> | <sub>RELEASE-265</sub> | <sub>02 Jan 09:06</sub> |
| <sub>`DL577`</sub> | <sub>DL-18 smoke: per-repo not-applicable setting</sub> | <sub>DL576</sub> | <sub>02 Jan 09:05</sub> |

</details>

## All tasks by feature (1163)

<details>
<summary><sub>Show / hide</sub></summary>

| Feature | Open | Built | Live | Total | Done |
|:--|--:|--:|--:|--:|--:|
| <sub>delivery-speed</sub> | <sub>10</sub> | <sub>17</sub> | <sub>594</sub> | <sub>639</sub> | <sub>95%</sub> |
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
