# DS329 report: delivery plugin

Status: in progress.

## Applied

1. D349 commands become skills. `git mv` of `commands/delivery-ci-setup.md` and `commands/delivery-onboard.md` to `skills/<name>/SKILL.md`. Front matter now has `name` and `description`. Script paths use `${CLAUDE_PLUGIN_ROOT}/scripts/`. The empty `commands/` folder is gone. README "What it adds" says Skill. The docstring of `delivery_ci_setup.py` names the skill file. plugin.json lists no commands, so it is unchanged. Note: `docs/architecture/changes/DS329-delivery-skills.md`; feature note `docs/features/delivery/changes/DS329.md`.
2. D352 hooks are portable. The official hooks reference lists `shell` ("bash" or "powershell") as a command hook field. Every command hook in `hooks/hooks.json` now has `"shell": "bash"`. `claude plugin validate claude/plugins/delivery` passes. Note: `DS329-delivery-hook-shell.md`.
3. D353 owner values. `hook_cloud_setup.py` now derives `DEFAULT` from `ds_scripts.CHECKOUT` (derived, not read from config). The value is the same as before. The delivery-ci-setup skill section 3a says the pool, WSL and shared Windows runner steps are optional, for self-hosted runners only. Note: `DS329-delivery-owner-values.md`.

## Not applied

## Not mine

- `docs/features/delivery/spec.md` front matter line 13: old `  - claude/plugins/delivery/commands/*.md`, new `  - claude/plugins/delivery/skills/*/SKILL.md`. The join then rebuilds `docs/docs-map.json`.
- `docs/features/delivery/spec.md` R13.12: old "`/delivery-ci-setup` (command of `luismc-delivery`)", new "`/delivery-ci-setup` (skill of `luismc-delivery`)".

## Tests run

- Baseline after D352: `python3 -I -m unittest discover -s claude/plugins/delivery/tests -t claude/plugins/delivery/tests`: OK (skipped=6), 3 min.
- `python3 tools/plugin_smoke.py`: 6 plugins, 0 failed.
- `test_ds296_cloud_setup` after D353: OK.
