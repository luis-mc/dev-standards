# claude-setup: offers and enforcement

Part of the `claude-setup` skill. `SKILL.md` says when to read this file.

## Offers and enforcement — after the Claude config

Turning a plugin on is not enforcing it. After the Claude config (steps 1-2),
go through every plugin and every other dev-standards setup and ask which to
start enforcing. The flow keeps the rules of `SKILL.md`: ask first, one change plan,
confirm once, never touch git, never overwrite `CLAUDE.md` or
`.delivery/config.json`. Everything here is a file in the working tree.

### Status mode — `claude-setup status`

When the owner asks for `claude-setup status`, run only the scan below and the
enforcement report (step 5). Ask no target question, write nothing, install
nothing.

### The status scan — no writes

Report each offer as **done**, **missing** or **broken**:

- **docs** — `docs/docs.json` present; run `docs_check.py` and note errors.
- **design system** — `docs/design-system/` present. Only when the project has a UI; otherwise "not applicable".
- **delivery** — `.delivery/config.json` present and `delivery_doctor.py` reports no FAIL.
- **project record** — `.claude/artifacts.json` present.
- **specs** — spec files present (nothing to install).
- **CI checks workflow** — GitHub Actions: `.github/workflows/dev-standards.yml` present. Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ci_pin.py"` and print its line: when the pin is older than the installed luismc-docs, generated docs fail G1 in CI. A missing file is "not installed". Another service: "not checked here".
- **time zone data** — when `.delivery/config.json` has a `tz`, run `python -c "import zoneinfo; zoneinfo.ZoneInfo('<tz>')"`. Print `tzdata: done` when it loads, `tzdata: missing (delivery_doctor FAILs until installed)` when it fails, and "not applicable" when there is no `tz`. Install nothing in status mode.
- **plugin updates** — run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/plugin_update_offer.py status` and print its text: the luismc plugins whose version differs from the one this project last applied (SO9). Nothing to apply prints "plugins in step".
- **repo gates** — `scripts/delivery/` and `.githooks/` present.
- **auth** — judged only after repo gates are done (auth-setup refuses a repo not set up by tech-stack-setup).

### The grouped questions — one AskUserQuestion round

Ask every question of every offer during setup, in one grouped round. Ask more
rounds only when an answer opens new questions. Each question carries its own
context. Leave out what is already done. If the owner answers with free text
(Other) such as "all", treat it as picking every option of that question.
AskUserQuestion allows at most 4 options per question, so split a list of more
than four options into more questions.

1. **Enforce** (multi-select): docs, design system, delivery, project record.
2. **Delivery mode**: `Warn first (Recommended)` listed first, preselected; `Block now` second. It sets `enforcement.mode` in `.delivery/config.json` only when that file is created in this run. The template carries `warn`: write `block` only when the owner picked `Block now`. Never change an existing file.
3. **CI service**: which CI service does the project use? `GitHub Actions` or `Another service`. The CI check workflow runs the docs check in strict mode, the design guard tests when present, and the spec check.
4. **Branch protection** (GitHub Actions only): make the dev-standards check required on the default branch? Yes or no. Skip it for `Another service`.
5. **Other setups** (multi-select, all off by default): a `tech-stack-setup` audit, `auth-setup`.
6. **Audits** (multi-select, all off by default, three separate options): security audit, compliance audit, performance audit.
7. **Progress branch** (only with project record): Publish Full Progress to a `progress` branch (a no-model page you can open from a clone)? `Yes (Recommended)` first, preselected; `No` second.

### What each yes adds to the one change plan (step 3)

After the owner's yes, the skill runs the step itself. It does not print it for
the owner. Steps only the owner can do go to the "Left for you" list.

- **docs** — run `docs_setup.py init --apply`; or in a repo with docs, run `migrate` (dry run), show the result, and ask before `migrate --apply`.
- **design system** — run `/luismc-docs:design-system-setup`: `init`, `guards`, style reading, review gallery. Then tell the owner how to open the gallery, what to look at and how to approve (the approval command or the words to say). Promotion to v1 only with the owner's approval date and evidence.
- **delivery** — `.delivery/config.json` (add if missing, with the chosen `enforcement.mode`), then `delivery_doctor.py`.
- **project record** — `.claude/artifacts.json` with `record_dir` `docs/project`. Then write the progress-branch answer: `python3 <luismc-docs>/scripts/project_artifacts.py progress-setting --progress-branch yes|no` (or `--progress-branch` on `init`). On a yes tell the owner to run `progress-branch --push` once. Never write the key unasked: a missing key stays off.
- **CI, GitHub Actions** — copy `assets/ci/github-actions/dev-standards.yml` to `.github/workflows/dev-standards.yml` and fill the placeholders. The workflow finds `docs_check.py` and `spec_check.py` through a pinned checkout of the dev-standards repo into `.dev-standards-tools/` (`{{DEV_STANDARDS_REPO}}`, `{{DEV_STANDARDS_REF}}`, `{{DOCS_SCRIPTS}}`, `{{SPEC_CHECK}}` is `claude/plugins/docs/skills/spec-check/assets/spec_check.py`, the luismc-docs spec-check skill's script). Fill `{{DEFAULT_BRANCH}}` from `gh repo view --json defaultBranchRef --jq .defaultBranchRef.name` (ask the owner when `gh` cannot tell); the workflow's push trigger and design-guard base use it. Take the repo from the marketplace source, read as in "Marketplace entry" in `references/plugins.md`. Ask the owner for the repo and a tag or commit if they cannot be read from the marketplace. Never overwrite an existing workflow file. Keep the pin in step with the installed plugins: `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/ci_pin.py" --bump` rewrites only the `ref:` value in the working tree (it never commits); `--check` exits 1 when the pin is stale. Tell the owner to commit the change. The job's runner comes from the repository variables in its `runs-on` line; with none set it is `ubuntu-latest`.
- **CI, Another service** — write no workflow. Add one item to "Left for you": the project's CI must run, on every pull request and on the default branch, (1) the docs check in strict mode (`docs_check.py --strict` of luismc-docs), (2) the design-system guard tests when `docs/design-system/` has them, and (3) the spec check (`spec_check.py` of the luismc-docs spec-check skill), all from a pinned dev-standards checkout. Then make that check required for merges. The steps, in tool-free words, are in `references/ci-checks.md`; point the owner to it. When the delivery scripts are wanted, run the luismc-delivery plugin's `scripts/delivery_ci_install.py install --service other --track <track>`: it installs only the neutral scripts and writes no `.github/` file.

**Plugin update offer (SO9).** A SessionStart hook of this plugin (`hooks/hooks.json`, `scripts/plugin_update_offer.py`) reads the installed plugin versions and the project's stamp `.claude/plugin-versions.json`. When a version differs, it hands the agent an offer: ask the owner once, with AskUserQuestion, whether to apply the new project config. On a yes run this skill (it adds what is missing and never overwrites), including `ci_pin.py --bump` for the CI pin. After a run that finished, or on that yes, run `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/plugin_update_offer.py apply`; on a no run `... decline`, which stops the offer until a plugin changes again. Add `.claude/plugin-versions.json` to the files the owner commits.
- **branch protection** (GitHub Actions only) — after a yes, check whether the workflow has run on the default branch: `gh run list --workflow dev-standards.yml --branch <default>`.
  - If it has run: read the current protection first with `gh api repos/<owner>/<repo>/branches/<default>/protection`. Merge the `checks` job of the `dev-standards` workflow into `required_status_checks` and keep all existing protection. Then run `gh api -X PUT repos/<owner>/<repo>/branches/<default>/protection --input -` with the merged body.
  - If it has not run yet: record the yes in `.delivery/config.json` as `pending_protection: true`. Add it only if the file is created this run or the key is missing. Never change other keys. `claude-setup status` or the next run applies it once the check exists.
  - Never commit or push.
- **other setups** — run the picked setups in the same session, after the config plan is applied, in this order:
  1. the `tech-stack-setup` audit;
  2. `auth-setup`, only when repo gates exist; otherwise say why it waits;
  3. each picked audit, by invoking `/luismc-audits:security-audit`, `/luismc-audits:compliance-audit` or `/luismc-audits:performance-audit`.

  Before each heavy one, measure memory and CPU. Hold the step when the machine is over 85% memory or 60% CPU. Say so, and list it as a held step in "Left for you".

### Docs Stop hook (D4)

The docs Stop hook stays warn-only. In the report, say that the block is the
required CI check.
