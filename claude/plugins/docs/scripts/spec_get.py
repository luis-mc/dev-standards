#!/usr/bin/env python3
"""spec_get: print one requirement or one section of a spec by ID, so an agent need not read the whole spec (DL624).

  spec_get.py R2.5                 the requirement R2.5, when one spec defines it
  spec_get.py DOCSPEC R2.5         name the spec when several define the ID (a name is a file stem or a feature folder)
  spec_get.py DOCSPEC §9           a section: its heading and text, up to the next heading of the same or a higher level
  spec_get.py DL-12                a rule of the delivery spec
  spec_get.py --list               the specs it searches
  --spec PATH   search this file only       --root R   the project root       --max-lines N   cap the text (default 60; 0 = no cap)

Searched: `references/*.md` of this plugin and of the sibling plugins (when installed beside it), `docs/features/*/spec.md`
and the other docs under `docs/architecture/`. History files (`*.history.md`) are skipped.
Exit 0 printed, 1 not found, 2 usage problem or an ID that several specs define and no spec named.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import docs_lib as D  # noqa: E402
import docs_reqs as Q  # noqa: E402

PLUGIN = Path(__file__).resolve().parents[1]
ID_RE = re.compile(r"^(?:" + Q.ID + r")$", re.I)


def spec_files(root: Path) -> list[tuple[str, Path]]:
    """(name, path) of each spec searched. The name is the upper-case stem (DOCSPEC) or the feature folder (docs)."""
    found: dict[Path, str] = {}
    for refs in [PLUGIN / "references"] + sorted(PLUGIN.parent.glob("*/references")) + [root / "claude/plugins" / p / "references" for p in ()]:
        for p in sorted(refs.glob("*.md")) if refs.is_dir() else []:
            if not p.name.endswith(".history.md"):
                found[p.resolve()] = p.stem.upper()
    for p in sorted((root / "docs/features").glob("*/spec.md")):
        found[p.resolve()] = p.parent.name
    arch = root / "docs/architecture"
    if arch.is_dir():
        for p in sorted(arch.rglob("*.md")):
            rel = D.posix(p.relative_to(root))
            if "/changes/" not in rel and not D.is_generated(rel) and not D.is_history(rel) and p.name != "README.md":
                found[p.resolve()] = p.stem.upper()
    return [(n, p) for p, n in found.items()]


def normalise(token: str) -> str:
    t = token.strip().lstrip("§").strip()
    return t.upper() if ID_RE.match(t) else t


def lookup(specs: list[tuple[str, Path]], name: str | None, key: str) -> list[tuple[str, Path, str]]:
    """(name, path, text) for each spec that has it. `key` is an ID or a section number."""
    hits = []
    for n, p in specs:
        if name and name.lower() not in (n.lower(), p.stem.lower(), p.parent.name.lower()):
            continue
        text = D.read(p)
        if ID_RE.match(key):
            for d in Q.definitions(text):
                if d["id"] == key:
                    hits.append((n, p, d["text"]))
                    break
        else:
            sec = Q.sections_text(text, key)
            if sec:
                hits.append((n, p, sec))
    return hits


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("words", nargs="*", help="[SPEC] ID  (ID is R2.5, DL-12 or a section such as §9.1)")
    ap.add_argument("--root", default=None)
    ap.add_argument("--spec", default=None, help="search this file only")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--max-lines", type=int, default=60)
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--" in argv:
        argv.remove("--")
    a = ap.parse_args(argv)
    root = D.repo_root(a.root)
    specs = [(Path(a.spec).stem.upper(), Path(a.spec))] if a.spec else spec_files(root)
    if a.spec and not Path(a.spec).is_file():
        print(f"spec_get: {a.spec} does not exist", file=sys.stderr)
        return 2
    if a.list:
        for n, p in specs:
            print(f"{n}\t{D.posix(p)}")
        return 0
    if not a.words or len(a.words) > 2:
        ap.print_usage(sys.stderr)
        return 2
    name = a.words[0] if len(a.words) == 2 else None
    key = normalise(a.words[-1])
    hits = lookup(specs, name, key)
    if not hits:
        print(f"spec_get: {key} not found" + (f" in {name}" if name else f" in {len(specs)} spec(s)"), file=sys.stderr)
        return 1
    if len(hits) > 1:
        print(f"spec_get: {key} is in {len(hits)} specs: {', '.join(h[0] for h in hits)}. Name one: spec_get.py <SPEC> {key}", file=sys.stderr)
        return 2
    n, p, text = hits[0]
    lines = text.split("\n")
    shown = lines if a.max_lines <= 0 else lines[:a.max_lines]
    try:
        rel = D.posix(p.relative_to(root))
    except ValueError:
        rel = D.posix(p)
    print(f"{n} {key} ({rel})")
    print("\n".join(shown))
    if len(shown) < len(lines):
        print(f"... {len(lines) - len(shown)} more line(s); --max-lines 0 prints all")
    return 0


if __name__ == "__main__":
    sys.exit(main())
