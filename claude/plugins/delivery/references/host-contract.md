# Host contract

What a pull request host must offer so the delivery scripts can run on it (DL490, D391 stage 3).
Scope: hosts with pull requests. A host with no pull request object is out of scope.

The contract is a Python class with one method per operation. The GitHub adapter is
`GitHubForge` in `scripts/forge.py`, and it keeps the `gh` command line. A second host keeps
its own command line (for GitLab, `glab`). `scripts/forge_contract.py` lists the operations and
`tests/test_host_contract.py` checks that the adapter covers every one.

Rules:
- Results use the neutral names below, never the host's own JSON field names.
- Data the host does not give is `None`, not an error.
- A failed command raises `ForgeError`.
- `forge.py` has two more copies, in the project scripts and in the docs plugin. A test keeps them equal.

## Operations

| Operation | Result |
|---|---|
| `signed_in()` | bool |
| `pr_open(branch, base, title, body, draft)` | `{number, url}` |
| `pr_update(number, title, body, ready)` | nothing |
| `pr_get(number)` | pull request |
| `pr_list(state, head)` | list of pull requests |
| `pr_head_ref(number)` | the git ref to fetch (GitHub `refs/pull/N/head`) |
| `pr_behind(number)` | commits behind the base, or None |
| `pr_update_branch(number, head_sha)` | bool: started |
| `pr_merge(number, head_sha)` | `"merged"` or `"head_moved"` |
| `pr_close(number)` | nothing |
| `checks_for(sha)` | list of checks |
| `run_get(run_id)` | check plus `updated_at` and `jobs` |
| `run_cancel(run_id)` | nothing |
| `run_rerun(run_id, failed_only)` | nothing |
| `run_start(workflow, ref, inputs)` | run id or None |
| `artifacts_list(run_id)` | `[{id, name, size, expired, created_at}]` |
| `artifacts_delete(artifact_id)` | nothing |
| `variables_get(name)` | string or None |
| `variables_set(name, value)` | nothing |
| `quota()` | `{remaining, limit, reset}` or None |
| `rules_get(branch)` | `{required_checks}` or None |
| `release_create(tag, title, notes, draft)` | url |
| `release_edit(tag, title, notes)` | nothing |
| `release_view(tag)` | `{tag, title, draft, url}` or None |

## Shapes

- pull request: `number, state` (open, closed, merged), `draft, head_ref, head_sha, base_ref, merge_state` (lower case, None when unknown), `ready_at` (None when the host does not say), `url`.
- check: `id, name, workflow, event, status, conclusion` (None until done), `created_at, head_sha`.
- job in `run_get`: `name, status, conclusion, started_at, completed_at, steps` (each `name, status, conclusion`).

## Adapter descriptor

Static facts about a CI service live in `adapters/<service>/adapter.json` (keys: `workflow_dir`,
`ci_file`, `output_env`, `summary_env`, `pr_ref`, `merge_subject_re`, `required_check_source`).
The config key `ci.service` names the adapter; its default is `github-actions`.

## Reference host without a vendor

`adapters/shell-runner/` implements every operation from local files and git (DL525). `DELIVERY_FORGE_BIN` names its program (`shell_runner.py --make-launcher DIR`). `tests/test_shell_adapter.py` runs the watcher merge-on-green path on it.

## Not yet

No script calls these operations. Callers still use `forge.run` and `forge.json`; they move later.
