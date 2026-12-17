#!/usr/bin/env python3
"""Refuse a commit or push that adds a large file or a build-output binary (DL-135).

    large_files.py --staged                  the files the commit in progress adds or changes (pre-commit)
    large_files.py --commit SHA --base REF   the files SHA adds or changes since REF (pre-push)

Only files added or changed by that commit or push are read, never the history. A file is a
hit when it is
  (a) larger than large_files.max_kb (default 5120, 5 MB), or
  (b) a binary under dist/, build/, out/, target/, bin/ or obj/, or a file with the extension
      .exe .dll .so .dylib .msi .zip .tar .tgz .gz .7z .jar .whl.
A file that matches a large_files.allow glob passes. A Git LFS pointer file is small and passes.
Config is .delivery/config.json (a missing file means the defaults):
    "large_files": {"max_kb": 5120, "allow": []}      max_kb 0 turns the size check off
One line per hit: path, size, why, how to fix. Exit 0 pass, 1 a hit, 2 usage or config error.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True

DEFAULT_MAX_KB = 5120
BUILD_DIRS = ("dist", "build", "out", "target", "bin", "obj")
BINARY_EXTS = (".exe", ".dll", ".so", ".dylib", ".msi", ".zip", ".tar", ".tgz", ".gz", ".7z", ".jar", ".whl")
LFS_PREFIX = b"version https://git-lfs.github.com/spec"
CONFIG_PATH = ".delivery/config.json"


class ConfigError(Exception):
    pass


def load_settings(root: Path) -> tuple[int, list[str]]:
    """(max_kb, allow) from .delivery/config.json, with the defaults for what is missing."""
    try:
        data = json.loads((root / CONFIG_PATH).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return DEFAULT_MAX_KB, []
    except (OSError, ValueError) as e:
        raise ConfigError("%s is not readable JSON: %s" % (CONFIG_PATH, e))
    sec = data.get("large_files", {}) if isinstance(data, dict) else {}
    if not isinstance(sec, dict):
        raise ConfigError("large_files must be an object")
    max_kb = sec.get("max_kb", DEFAULT_MAX_KB)
    if isinstance(max_kb, bool) or not isinstance(max_kb, (int, float)) or max_kb < 0:
        raise ConfigError("large_files.max_kb must be a number of KB, 0 or more")
    allow = sec.get("allow", [])
    if not isinstance(allow, list) or not all(isinstance(x, str) for x in allow):
        raise ConfigError("large_files.allow must be a list of glob patterns")
    return max_kb, allow


def glob_to_regex(pat: str) -> "re.Pattern[str]":
    """`*` and `?` stay in one directory, `**` crosses directories. A pattern with no
    slash matches in any directory, as in .gitignore."""
    pat = pat.replace("\\", "/").lstrip("/")
    if "/" not in pat:
        pat = "**/" + pat
    out, i = [], 0
    while i < len(pat):
        if pat.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif pat.startswith("**", i):
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    return re.compile("".join(out) + r"\Z")


def _git(root: Path, args: list[str], data: bytes | None = None) -> bytes:
    p = subprocess.run(["git", *args], cwd=str(root), input=data, capture_output=True)
    if p.returncode != 0:
        raise ConfigError("git %s failed: %s" % (" ".join(args[:2]), p.stderr.decode("utf-8", "replace").strip()))
    return p.stdout


def changed(root: Path, diff_args: list[str]) -> list[tuple[str, bool]]:
    """(path, is_binary) of each file added, copied, modified or renamed. Git says a binary
    file with "-" in the numstat columns."""
    out = _git(root, ["diff", "--numstat", "-z", "--diff-filter=ACMR", "--no-renames", *diff_args])
    files = []
    for rec in out.decode("utf-8", "replace").split("\0"):
        if rec.count("\t") >= 2:
            added, _removed, path = rec.split("\t", 2)
            files.append((path, added == "-"))
    return files


def sizes(root: Path, spec_of: dict[str, str]) -> dict[str, int | None]:
    """Blob size of each path, one git process. `spec_of` maps path to a git object name."""
    paths = list(spec_of)
    if not paths:
        return {}
    out = _git(root, ["cat-file", "--batch-check=%(objectsize)"], ("\n".join(spec_of[p] for p in paths) + "\n").encode())
    result: dict[str, int | None] = {}
    for p, line in zip(paths, out.decode().splitlines()):
        result[p] = int(line) if line.strip().isdigit() else None
    return result


def is_lfs_pointer(root: Path, spec: str) -> bool:
    p = subprocess.run(["git", "cat-file", "blob", spec], cwd=str(root), capture_output=True)
    return p.returncode == 0 and p.stdout.startswith(LFS_PREFIX)


def human(n: int) -> str:
    return "%.1f MB" % (n / 1048576) if n >= 1048576 else "%.0f KB" % (n / 1024)


def check(root: Path, diff_args: list[str], tree: str, max_kb: float, allow: list[str]) -> list[str]:
    """One line per hit. `tree` is the git object prefix of the new content: "" for the index
    (":path"), or "<sha>:" for a commit."""
    allowed = [glob_to_regex(g) for g in allow]
    files = [(p, b) for p, b in changed(root, diff_args) if not any(r.match(p) for r in allowed)]
    spec_of = {p: (tree + p if tree else ":" + p) for p, _ in files}
    size_of = sizes(root, spec_of)
    lines = []
    for path, binary in files:
        size = size_of.get(path)
        if size is None:
            continue
        reasons = []
        if max_kb and size > max_kb * 1024:
            reasons.append("over the %s limit" % human(int(max_kb * 1024)))
        parts = path.split("/")
        if path.lower().endswith(BINARY_EXTS):
            reasons.append("a binary or archive file that .gitignore does not cover")
        elif binary and any(d in BUILD_DIRS for d in parts[:-1]):
            reasons.append("a build-output binary under %s/ that .gitignore does not cover" % next(d for d in parts[:-1] if d in BUILD_DIRS))
        if reasons and size < 1024 and is_lfs_pointer(root, spec_of[path]):
            continue  # a Git LFS pointer is small and passes
        if reasons:
            lines.append("large-files: %s, %s, %s. Fix: add it to .gitignore and remove it from the commit, "
                         "or add its path to large_files.allow in %s" % (path, human(size), "; ".join(reasons), CONFIG_PATH))
    return lines


def run(root: Path, diff_args: list[str], tree: str) -> int:
    try:
        max_kb, allow = load_settings(root)
        lines = check(root, diff_args, tree, max_kb, allow)
    except ConfigError as e:
        print("large-files: %s" % e, file=sys.stderr)
        return 2
    for ln in lines:
        print(ln)
    if lines:
        print("large-files: %d file%s refused." % (len(lines), "" if len(lines) == 1 else "s"))
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="large_files.py", description=__doc__.split("\n\n")[0])
    ap.add_argument("--staged", action="store_true", help="check the files the commit in progress changes")
    ap.add_argument("--commit", metavar="SHA", help="commit to check")
    ap.add_argument("--base", metavar="REF", help="what SHA is compared with (default: its first parent)")
    ap.add_argument("--root", default=".", help="repository root (default: the current directory)")
    args = ap.parse_args(argv)
    root = Path(args.root).resolve()
    if args.staged == bool(args.commit):
        ap.error("give --staged or --commit")
    if args.staged:
        return run(root, ["--cached"], "")
    base = args.base or args.commit + "^"
    return run(root, [base, args.commit], args.commit + ":")


if __name__ == "__main__":
    sys.exit(main())
