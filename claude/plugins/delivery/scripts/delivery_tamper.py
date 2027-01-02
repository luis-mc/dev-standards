#!/usr/bin/env python3
"""DL618: a test tamper check. It compares a branch with its base and WARNS; it never fails a build.

    delivery_tamper.py [--root DIR] [--base REF] [--head REF] [--json]

Looks for the ways a change can make a gate easier instead of the code right:
  deleted    a test file the branch deletes
  skip       a test skip the branch adds (skip, xfail, ignore, only-marks) and the base lacks
  assertions a test file that still exists but has fewer assertions than in the base
  gate       a gate or CI setting the branch edits (.delivery/config.json, gate.json, ci-areas.json, risk.json,
             the workflows, the git hooks, the change-note and suite lists)
One `WARN tamper <kind>: ...` line per finding, then a count. A finding is a question for the reviewer: a test
may be deleted with its code, and a gate may be edited on purpose. The base is origin/<default branch>, the head
is HEAD. Exit 0 always (2 only for a bad --root). Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*$|_test\.[a-z]+$|\.(test|spec)\.[a-z]+$", re.I)
SKIP_RE = re.compile(
    r"@unittest\.skip|\bskipTest\(|\bskipIf\(|\bskipUnless\(|pytest\.mark\.(skip|xfail)|pytest\.skip\(|"
    r"\b(it|test|describe)\.(skip|only|todo)\b|\b(xit|xdescribe|xtest|fit|fdescribe)\(|\bt\.Skip(Now|f)?\(|"
    r"#\[ignore\]|\[(Fact|Theory)\(Skip|\bIgnore\b\s*\]|@Disabled|@Ignore\b", re.I)
ASSERT_RE = re.compile(
    r"\bassert[A-Za-z_]*\b|\bexpect\(|\bcheck\(|\bt\.(Error|Errorf|Fatal|Fatalf|Fail)\b|\bassert!|\bassert_eq!|"
    r"\bassert_ne!|\bAssert\.|\b(should|verify)\(")
GATE_FILES = (".delivery/config.json", ".delivery/gate.json", ".delivery/ci-areas.json", ".delivery/risk.json",
              "tools/change-notes.json", ".claude/suites.json", ".pre-commit-config.yaml")
GATE_PREFIXES = (".github/workflows/", ".githooks/")


def git(root, *args):
    try:
        p = subprocess.run(["git", *args], cwd=str(root), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=120)
        return p.returncode, p.stdout
    except (OSError, subprocess.SubprocessError):
        return 1, ""


def default_base(root) -> str:
    rc, out = git(root, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if rc == 0 and out.strip():
        return out.strip()
    for ref in ("origin/main", "origin/master", "main", "master"):
        if git(root, "rev-parse", "--verify", "-q", ref)[0] == 0:
            return ref
    return "origin/main"


def show(root, ref, path) -> str:
    rc, out = git(root, "show", "%s:%s" % (ref, path))
    return out if rc == 0 else ""


def count(pattern, text) -> int:
    return len(pattern.findall(text))


def check(root, base, head) -> list:
    """[{kind, path, detail}] for the change from `base` to `head` (the merge base, as a pull request shows it)."""
    rc, mb = git(root, "merge-base", base, head)
    start = mb.strip() if rc == 0 and mb.strip() else base
    rc, out = git(root, "diff", "--name-status", "-M", start, head)
    found = []
    if rc != 0:
        return found
    for ln in out.splitlines():
        parts = ln.split("\t")
        status, paths = parts[0][:1], parts[1:]
        if not paths:
            continue
        path = paths[-1]
        old = paths[0]
        is_test = bool(TEST_PATH.search(path) or TEST_PATH.search(old))
        if is_test and status == "D":
            found.append({"kind": "deleted", "path": old, "detail": "test file deleted"})
        elif is_test and status in ("M", "R", "A"):
            before = show(root, start, old) if status != "A" else ""
            after = show(root, head, path)
            skips = count(SKIP_RE, after) - count(SKIP_RE, before)
            if skips > 0:
                found.append({"kind": "skip", "path": path, "detail": "%d new skip mark%s" % (skips, "" if skips == 1 else "s")})
            if status != "A":
                b, a = count(ASSERT_RE, before), count(ASSERT_RE, after)
                if a < b:
                    found.append({"kind": "assertions", "path": path, "detail": "%d assertions, base had %d" % (a, b)})
        if status in ("M", "D", "R") and (old in GATE_FILES or old.startswith(GATE_PREFIXES)):
            found.append({"kind": "gate", "path": old, "detail": "gate or CI setting %s" % ("deleted" if status == "D" else "edited")})
        elif status == "A" and path.startswith(GATE_PREFIXES):
            pass          # a new workflow or hook is an addition, not a loosening
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--base")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print("delivery_tamper: %s is not a folder" % root, file=sys.stderr)
        return 2
    found = check(root, args.base or default_base(root), args.head)
    if args.json:
        print(json.dumps({"findings": found, "warn_only": True}, indent=2))
    else:
        for f in found:
            print("WARN tamper %s: %s (%s)" % (f["kind"], f["path"], f["detail"]))
        print("tamper check: %d warning%s (warn only, nothing is blocked)" % (len(found), "" if len(found) == 1 else "s"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
