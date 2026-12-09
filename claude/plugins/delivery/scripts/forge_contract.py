#!/usr/bin/env python3
"""The host contract as data (DL490): operation names and the neutral fields they return.

references/host-contract.md explains each operation. forge.py holds the GitHub adapter
(GitHubForge). A host adapter is any object with one callable per operation.

  python3 forge_contract.py        checks forge.py against the contract; exit 1 when one is missing

No model calls. Python 3.9+, standard library only.
"""
from __future__ import annotations

import sys

PR_FIELDS = ("number", "state", "draft", "head_ref", "head_sha", "base_ref", "merge_state", "ready_at", "url")
CHECK_FIELDS = ("id", "name", "workflow", "event", "status", "conclusion", "created_at", "head_sha")

# operation -> the neutral result: a field tuple, a type word, or None (nothing returned)
CONTRACT = {
    "signed_in": "bool",
    "pr_open": ("number", "url"),
    "pr_update": None,
    "pr_get": PR_FIELDS,
    "pr_list": PR_FIELDS,
    "pr_head_ref": "str",
    "pr_behind": "int or None",
    "pr_update_branch": "bool",
    "pr_merge": "merged | head_moved",
    "pr_close": None,
    "checks_for": CHECK_FIELDS,
    "run_get": CHECK_FIELDS + ("updated_at", "jobs"),
    "run_cancel": None,
    "run_rerun": None,
    "run_start": "run id or None",
    "artifacts_list": ("id", "name", "size", "expired", "created_at"),
    "artifacts_delete": None,
    "variables_get": "str or None",
    "variables_set": None,
    "quota": ("remaining", "limit", "reset"),
    "rules_get": ("required_checks",),
    "release_create": "url",
    "release_edit": None,
    "release_view": ("tag", "title", "draft", "url"),
}


def missing(adapter, contract=None):
    """The operation names `adapter` lacks (no callable attribute of that name), in contract order."""
    return [op for op in (contract or CONTRACT) if not callable(getattr(adapter, op, None))]


def main():
    import forge
    gone = missing(forge)
    extra = [op for op in forge.OPERATIONS if op not in CONTRACT]
    for op in gone:
        print("missing: %s" % op)
    for op in extra:
        print("not in the contract: %s" % op)
    if not gone and not extra:
        print("ok: forge covers %d operations" % len(CONTRACT))
    return 1 if gone or extra else 0


if __name__ == "__main__":
    sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
    sys.exit(main())
