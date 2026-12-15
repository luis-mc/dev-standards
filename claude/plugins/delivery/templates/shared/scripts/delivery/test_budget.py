#!/usr/bin/env python3
"""Test budget check: how much did the tests grow against main? (no model, standard library only)

    test_budget.py BASE.json HEAD.json [--config .delivery/config.json] [--pr-line]
                   [--strict] [--pr-body TEXT|@FILE] [--unmapped-count N --unmapped-base M]

Input: two timing files, the base from main and the head from the branch. Each is either
  * a list of {"file": "a.spec.ts", "title": "name", "duration_ms": 1200}, or
  * a Playwright JSON report (suites > specs > tests > results[].duration; each test uses the sum of its results).
A missing or unreadable file is reported as a note and counts as no tests; the script never crashes on it.

Output: one line per spec file that changed (tests and test-minutes, with the delta), a WARN when a file grew
more than `test_budget.warn_pct` percent (default 25) and more than `test_budget.min_delta_min` test-minutes
(default 1), and a total line "tests: N (+d), test-min: M (+d) vs main". `--pr-line` prints only that total line.

Exit 0, unless `--strict`: then exit 1 when a file is over `test_budget.hard_cap_min` test-minutes (default 0 =
no cap), unless the `--pr-body` text has a line starting `Test-cost:`.

`--unmapped-count N --unmapped-base M` warns when N > M (the path map must not lose coverage).

Removed tests need no proof (DL550, D452): tests follow the code, so the old DL520 `--dup-check` is gone.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULTS = {"warn_pct": 25, "min_delta_min": 1, "hard_cap_min": 0}


def load_config(path):
    cfg = dict(DEFAULTS)
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        sec = data.get("test_budget") if isinstance(data, dict) else None
        if isinstance(sec, dict):
            for k in DEFAULTS:
                if isinstance(sec.get(k), (int, float)) and not isinstance(sec.get(k), bool):
                    cfg[k] = sec[k]
    except (OSError, ValueError):
        pass
    return cfg


def _walk(suite, file_hint, out):
    f = suite.get("file") or file_hint
    for spec in suite.get("specs") or []:
        sf = spec.get("file") or f or "?"
        for t in spec.get("tests") or []:
            ms = sum(float(r.get("duration") or 0) for r in (t.get("results") or []))
            out.append({"file": sf, "title": spec.get("title", ""), "duration_ms": ms})
    for sub in suite.get("suites") or []:
        _walk(sub, f, out)


def parse(data):
    """Returns a list of {"file", "title", "duration_ms"} from either shape."""
    rows = []
    if isinstance(data, list):
        for r in data:
            if isinstance(r, dict) and "file" in r:
                try:
                    ms = float(r.get("duration_ms") or 0)
                except (TypeError, ValueError):
                    ms = 0.0
                rows.append({"file": str(r["file"]), "title": r.get("title", ""), "duration_ms": ms})
    elif isinstance(data, dict):
        _walk(data, None, rows)
    return rows


def read_file(path, notes):
    try:
        return parse(json.loads(Path(path).read_text(encoding="utf-8")))
    except (OSError, ValueError) as e:
        notes.append("note: cannot read %s (%s); counted as no tests" % (path, type(e).__name__))
        return []


def sums(rows):
    out = {}
    for r in rows:
        n, ms = out.get(r["file"], (0, 0.0))
        out[r["file"]] = (n + 1, ms + r["duration_ms"])
    return {f: (n, ms / 60000.0) for f, (n, ms) in out.items()}


def compare(base, head, cfg):
    """Returns (files, total, warnings). files: list of dicts sorted by minute delta, largest first."""
    files = []
    for f in sorted(set(base) | set(head)):
        bn, bm = base.get(f, (0, 0.0))
        hn, hm = head.get(f, (0, 0.0))
        files.append({"file": f, "tests": hn, "d_tests": hn - bn, "min": hm, "d_min": hm - bm, "base_min": bm})
    files.sort(key=lambda r: (-r["d_min"], r["file"]))
    warns = []
    for r in files:
        if r["d_min"] <= cfg["min_delta_min"]:
            continue
        pct = (r["d_min"] / r["base_min"] * 100.0) if r["base_min"] > 0 else float("inf")
        if pct > cfg["warn_pct"]:
            r["over"] = True
            warns.append("WARN: %s grew %+.1f test-min (%s) over the budget (%s%% and %s min)"
                         % (r["file"], r["d_min"], "new file" if pct == float("inf") else "%+.0f%%" % pct,
                            cfg["warn_pct"], cfg["min_delta_min"]))
    total = {
        "tests": sum(r["tests"] for r in files), "d_tests": sum(r["d_tests"] for r in files),
        "min": sum(r["min"] for r in files), "d_min": sum(r["d_min"] for r in files),
    }
    return files, total, warns


def total_line(t):
    return "tests: %d (%+d), test-min: %.1f (%+.1f) vs main" % (t["tests"], t["d_tests"], t["min"], t["d_min"])


def has_test_cost(body):
    return any(ln.strip().startswith("Test-cost:") for ln in (body or "").splitlines())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("base", nargs="?")
    ap.add_argument("head", nargs="?")
    ap.add_argument("--config", default=".delivery/config.json")
    ap.add_argument("--pr-line", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--pr-body", default="", help="PR body text, or @FILE")
    ap.add_argument("--unmapped-count", type=int)
    ap.add_argument("--unmapped-base", type=int)
    a = ap.parse_args(argv)
    if not (a.base and a.head):
        ap.error("base and head are required")
    cfg = load_config(a.config)
    notes = []
    base = sums(read_file(a.base, notes))
    head = sums(read_file(a.head, notes))
    files, total, warns = compare(base, head, cfg)
    if a.unmapped_count is not None and a.unmapped_base is not None and a.unmapped_count > a.unmapped_base:
        warns.append("WARN: unmapped paths grew from %d to %d (path map coverage must not shrink)"
                     % (a.unmapped_base, a.unmapped_count))
    if a.pr_line:
        print(total_line(total))
        return 0
    for n in notes:
        print(n)
    for r in files:
        if r["d_tests"] or abs(r["d_min"]) >= 0.05:
            print("%s: tests %d (%+d), test-min %.1f (%+.1f)" % (r["file"], r["tests"], r["d_tests"], r["min"], r["d_min"]))
    for w in warns:
        print(w)
    print(total_line(total))
    if a.strict and cfg["hard_cap_min"] > 0:
        body = a.pr_body
        if body.startswith("@"):
            try:
                body = Path(body[1:]).read_text(encoding="utf-8")
            except OSError:
                body = ""
        over = [r for r in files if r["min"] > cfg["hard_cap_min"]]
        if over and not has_test_cost(body):
            for r in over:
                print("FAIL: %s is %.1f test-min, over the hard cap %s; add a line starting `Test-cost:` to the PR body"
                      % (r["file"], r["min"], cfg["hard_cap_min"]))
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
