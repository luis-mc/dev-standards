# CI checks for any CI service

Use this when the project's CI service is not the one setup has a ready workflow for. Setup writes no workflow for it. The project's CI runs these steps, in this order, on every pull request and on the default branch. Each step must fail the build when it fails.

1. Get a pinned copy of the dev-standards repository. Use a tag or a commit, never a moving branch. Keep it outside the project tree, for example `.dev-standards-tools/`.
2. Check the docs in strict mode: run `docs_check.py --strict` from the luismc-docs scripts in that copy, from the project root.
3. Check the design system, only when `docs/design-system/` has guard tests: run those tests.
4. Check the specs: run `spec_check.py` from the luismc-docs spec-check skill in that copy.
5. Run the project's own tests and gates (the files in `scripts/delivery/`, if the delivery scripts are installed with `delivery_ci_install.py --service other`).
   Include the test cost lint, the same check the branch gate runs: `python3 scripts/delivery/test_cost_lint.py --root .`, with `--base origin/<base branch>` on a pull request.
6. Write each step's result as a plain pass or fail and keep its output as a log the owner can open.

Then make the whole check required for merges, in the service's own settings.

Keep the pin current: when the installed luismc-docs is newer than the pinned copy, generated docs fail step 2. Move the pin forward and commit the change.

The delivery scripts need only: a way to run a script, a file to read a result from, and a file to write a result to. Give them those as plain files and environment values.
