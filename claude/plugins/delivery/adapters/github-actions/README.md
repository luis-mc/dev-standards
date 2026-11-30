# GitHub Actions adapter

An adapter holds the files and rules for one CI service. This one is GitHub Actions.
A later adapter for another CI service is a sibling folder under `adapters/`.

## Layout

- `<stack>/workflows/`: the workflow templates of one stack (`dotnet`, `go`, `rust`, `ts`) or of every stack (`shared`).
- `shared/actions/`: the composite actions the workflows call.
- `snippets/`: patterns to copy into a workflow by hand. The installer does not copy them.

The installer (`scripts/delivery_ci_install.py`) writes `<stack>/<path>` to `.github/<path>` in the project.
The other template files (scripts, `.delivery/config.json`, lifecycle) stay in `templates/`.

## Runner variables

Every `runs-on` reads a repository variable first and falls back to a hosted runner:

    runs-on: ${{ fromJSON(vars.RUNNER_JOB_<JOB> || vars.RUNNER_LINUX || <old names> || '"ubuntu-latest"') }}

- Per OS: `RUNNER_LINUX`, `RUNNER_WINDOWS`, `RUNNER_MACOS`. A sized Windows job reads `RUNNER_WINDOWS_<SIZE>` first.
- Per job: `RUNNER_JOB_<JOB>`. `<JOB>` is the job key in upper case, with every other character turned into `_`.
- The value is JSON: a quoted label (`"ubuntu-latest"`) or a list of labels (`["self-hosted","linux"]`).
- The older variable names stay readable as the fallback after the new ones.
