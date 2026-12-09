#!/usr/bin/env python3
"""Skip a job whose tree an earlier green run of this workflow already proved (DL488, D420).

Used by the plugin-smoke, secret-scan and template-build workflows. It is the same-tree
idea of same_tree_pass.py and ci_skip_check.py, and it reuses their helpers: the answer
is "pass" only when the tree of GITHUB_SHA equals the tree of the head of an earlier run
of this same workflow file that completed with conclusion `success` and had a job that
passed and none that failed. A failed, cancelled or still running run never counts.

Writes `passed=true|false` and `reason=...` to $GITHUB_OUTPUT (the keys of
same_tree_pass.py). The workflow still reports a green job when passed is true: the
later steps carry `if: steps.same.outputs.passed != 'true'`, so branch protection is
satisfied. Fail closed: any doubt or error means `passed=false` and the work runs.
Always exits 0. Python 3.11+, standard library only; `gh` and `git` are the external tools.
"""
from __future__ import annotations

import os
import posixpath
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "claude", "plugins", "delivery", "templates",
                                "shared", "scripts", "delivery"))
from ci_skip_check import (  # noqa: E402  one set of helpers for every skip check
    Undecided, ensure_commit, gh_api, run_really_passed, tree_of, workflow_path)

FULL_SHA = re.compile(r"[0-9a-f]{40}")
MAX_RUNS = 30  # newest successful runs looked at


def proven_by(repo: str, wf_file: str, sha: str, own_run: str) -> str:
    """The id and head of an earlier green run on the same tree. Raises Undecided."""
    here = tree_of(sha)
    if not here:
        raise Undecided(f"no tree for {sha[:10]}")
    data = gh_api(f"repos/{repo}/actions/workflows/{wf_file}/runs", status="success",
                  per_page=str(MAX_RUNS))
    if not isinstance(data, dict) or not isinstance(data.get("workflow_runs"), list):
        raise Undecided(f"unreadable run list for {wf_file}")
    seen: set[str] = set()
    for r in data["workflow_runs"]:
        if not isinstance(r, dict) or str(r.get("id")) == own_run:
            continue
        head = str(r.get("head_sha") or "")
        # A run that did not complete as success never counts, whatever the filter said.
        if r.get("status") != "completed" or r.get("conclusion") != "success":
            continue
        if not FULL_SHA.fullmatch(head) or head in seen:
            continue
        seen.add(head)
        try:
            ensure_commit(head, None)
            same = tree_of(head) == here
        except Undecided:
            continue
        if same and run_really_passed(repo, r.get("id")):
            return f"same tree as run {r.get('id')} at {head}"
    raise Undecided(f"no earlier green run of {wf_file} on tree {here[:10]}")


def decide(env: dict[str, str]) -> tuple[bool, str]:
    sha, repo = env.get("GITHUB_SHA", ""), env.get("GITHUB_REPOSITORY", "")
    wf_ref = env.get("GITHUB_WORKFLOW_REF", "")
    missing = [n for n, v in (("GITHUB_SHA", sha), ("GITHUB_REPOSITORY", repo),
                              ("GITHUB_WORKFLOW_REF", wf_ref)) if not v]
    if missing:
        raise Undecided("missing environment: " + ", ".join(missing))
    if not FULL_SHA.fullmatch(sha):
        raise Undecided(f"GITHUB_SHA {sha!r} is not a full sha")
    wf_file = posixpath.basename(workflow_path(wf_ref, repo))
    return True, proven_by(repo, wf_file, sha, env.get("GITHUB_RUN_ID", ""))


def emit(passed: bool, reason: str) -> None:
    reason = " ".join(reason.split())
    print(f"same_tree_gate: skip ({reason})" if passed else f"same_tree_gate: runs ({reason})")
    target = os.environ.get("GITHUB_OUTPUT")
    if not target:
        return
    try:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(f"passed={'true' if passed else 'false'}\nreason={reason}\n")
    except OSError as exc:
        print(f"same_tree_gate: could not write {target}: {exc}", file=sys.stderr)


def main() -> int:
    try:
        passed, reason = decide(dict(os.environ))
    except Undecided as exc:
        passed, reason = False, str(exc)
    except Exception as exc:  # fail closed: the work runs
        passed, reason = False, f"unexpected {type(exc).__name__}: {exc}"
    emit(passed, reason)
    return 0


if __name__ == "__main__":
    sys.exit(main())
