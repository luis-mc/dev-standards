# Contributing

The rules for every change are in [AGENTS.md](AGENTS.md). Read it first. This page points to the parts you need most.

## Run the tests

- Test only what you touch. [docs/guides/testing.md](docs/guides/testing.md) says how.
- `python tools/ci_areas.py --branch-advice` says whether your change is light or heavy, and what to run.
- `python tools/plugin_smoke.py` checks that every plugin still loads.

## Versions: add a change note

- Never edit a `**Version:**` line, a change log or a plugin's `"version"`.
- Add a change note in `docs/architecture/changes/` instead. Its [README](docs/architecture/changes/README.md) gives the format.
- A change to a plugin's files needs a note that names that plugin's `plugin.json`.
- The release fold on `main` writes the versions.

## Branches

- Name the branch `<task-id>-<slug>`, for example `DS123-fix-links`.
- Push only your branch. Never push to `main`.

## Writing

- Write plain, short English: one idea per sentence, no marketing words.
- A change to behaviour updates its doc in the same branch, or says `Docs: none, <reason>` in a commit message.
