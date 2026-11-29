# DS327 report: public files

## Applied

| Point | What | Files |
|---|---|---|
| 1 Licence (D347) | MIT text, copyright 2026 Luis Carvalho; `"license": "MIT"` in every plugin.json | `LICENSE`, `claude/plugins/*/.claude-plugin/plugin.json` |
| 2 Manifests (D348) | `homepage` (the plugin README on GitHub), `repository` (`https://github.com/luis-mc/dev-standards`, from `git remote get-url origin`), `keywords` (4 or 5 words), `author.url`. `network.hosts` for delivery (github.com, api.github.com), docs (api.github.com, cdn.jsdelivr.net) and project-setup (github.com, api.github.com). One description per plugin, 146 to 172 characters, use case first, the same in both files. `version` untouched. | `claude/plugins/*/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` |
| 3 Marketplace (D348) | New description without "Personal"; `owner.url`; `category` and `tags` per plugin. Marketplace `name` and every plugin `name` and `source` unchanged. A scratch test confirmed the validator flags an unknown entry key, and it does not flag `category`, `tags` or `$schema`. | `.claude-plugin/marketplace.json` |
| 4 Plugin READMEs (D348, D352, D354) | New: agents, audits, project-setup, transcript-folds. delivery and docs gain the same six sections on top, and their old detail sits under "Details". Each README was written from the plugin's hooks.json, hook docstrings and scripts. The project-setup README says claude-setup applies opinionated defaults (model split, output style, key bindings). RF-C10: the heading "0.3.0 (folded on the release branch)" became "Green trains, measured durations and one CI per release". "Defaults reproduce 0.1.0" and "New in 0.2.0" lost their version numbers too. | `claude/plugins/*/README.md` |
| 5 Root files | SECURITY.md: GitHub private vulnerability reporting, no email; in scope are the hooks, scripts, templates and manifests. CONTRIBUTING.md: tests, change notes, branch names, plain English; it links AGENTS.md. | `SECURITY.md`, `CONTRIBUTING.md` |
| 6 Root README | "private" removed. The page opens with a description, a plugin table with README links, install, requirements and licence. Applied RF-D7, RF-D8, RF-D9, RF-C4, RF-C5, RF-C11, RF-S12 and RF-S13 (removed along with the RF-D9 file list). No spec or plugin version number is left. | `README.md` |
| 7 CI (D348) | New step: `actions/setup-node@v4`, `npm install --global @anthropic-ai/claude-code@2.1.332`, then `claude plugin validate --strict` on the marketplace and five plugins. transcript-folds runs without `--strict` (see Not applied). Locally the step needed no login and no secret: it ran with `env -i`, an empty HOME and a fresh npm install. No workflow was started. | `.github/workflows/plugin-smoke.yml` |
| Notes | One change note per plugin, each naming its plugin.json, kind `patch` | `docs/architecture/changes/DS327-public-files-<plugin>.md` (6 files) |

## Not applied

- `$schema` in marketplace.json: the validator accepts the key, but the official docs give no schema URL, so it is left out.
- `--strict` for transcript-folds in CI: strict mode fails on TypeScript warnings (TS5097 `.ts` import paths, missing node types) in `hooks/` and `tests/` of that plugin. Those files are not owned by this task. The step validates it without `--strict` and has a comment saying when to add the flag.
- `icon` in plugin.json: `--profile directory` warns ICON_MISSING. No image was asked for. This warning appears only with `--profile directory`, which the CI step does not use.
- `engines`: left out, because Claude Code 2.0.15 to 2.1.75 reject a manifest that has it.
- Branch CI: `tools/ci_areas.py --branch-advice` says heavy (`gh workflow run spec-lint.yml --ref DS327-public-files -f areas=specs,delivery,artifacts,profiles,transcript-folds,docs`). The brief forbids starting workflows, so it was not run. The orchestrator should run it or let the ready PR run it.
- RF-C4 needs a check by the owner. The code (`docs/scripts/artifact_queue.py`) uses `docs/artifacts` as the default only when `.claude/artifacts.json` exists. With only `docs/docs.json`, the default is `docs/project`. The root README now says "`<record_dir>` (default `docs/artifacts`)" as the row says. The docs plugin README still says `record_dir` (default `docs/project`) for `docs/docs.json`, which matches the code.
- Pinned texts: no test pin needed a change. `test_ci_options.test_runner_texts_never_say_this_pc` reads the delivery README and still passes. `test_session_guard` reads the marketplace plugin names, which are unchanged.
- One fact for the owner: the old root README said the auto-compact window is 150000 tokens, but the claude-setup skill writes 350000. The RF-D9 summary removed that number.

## Tests run

- `python3 -m json.tool` on marketplace.json and the six plugin.json files: all ok.
- `python3 tools/plugin_smoke.py` (the check Plugin smoke runs today): 6 plugins, 0 failed.
- `python3 -I tools/test_plugin_smoke.py`: ok.
- `claude plugin validate --strict` (2.1.332, clean env): marketplace and five plugins pass. transcript-folds passes without `--strict` and fails with it (see above).
- `change_notes.py check --config tools/change-notes.json`: ok.
- `test_session_guard.py this_repo` (reads marketplace.json): 1 case, 0 failed.
- `test_ci_options.py` (reads the delivery README): OK.
- project-setup `test_claude_setup_plugins`, `test_so9_update_offer`, `test_project_setup_fixes`, `test_model_profiles`, and docs `test_dl239_badge_colour_fonts` (all read plugin.json): OK.
- `docs_check.py`: 0 errors, 0 warnings (the T2 date check was skipped because the clone is shallow).

READY
