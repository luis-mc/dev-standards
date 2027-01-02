#!/usr/bin/env python3
"""Draw the plugin icons: a square 512 px PNG at <plugin>/.claude-plugin/icon.png.

`claude plugin validate` warns when a plugin has no icon. Each icon is a flat tile with one simple mark,
drawn here with the standard library only, so the files can be made again and come out the same.

Usage: python tools/make_plugin_icons.py [PLUGINS_DIR] [--check]
  --check   write nothing; exit 1 when an icon file differs from what this script draws
"""
from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

SIZE = 512
SS = 3  # samples per pixel side, for smooth edges
BG = (31, 41, 55)
INK = (243, 244, 246)
ACCENTS = {"agents": (96, 165, 250), "audits": (52, 211, 153), "transcript-folds": (251, 191, 36)}


def _seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return ((px - ax - t * dx) ** 2 + (py - ay - t * dy) ** 2) ** 0.5


def _line(x, y, pts, w):
    return any(_seg(x, y, *a, *b) <= w for a, b in zip(pts, pts[1:]))


def _mark(name):
    """A function (x, y) -> 0 background, 1 ink, 2 accent, on the unit square."""
    if name == "agents":  # a triangle with a dot: one point of view
        tri = [(0.5, 0.2), (0.8, 0.74), (0.2, 0.74), (0.5, 0.2)]
        return lambda x, y: 2 if (x - 0.5) ** 2 + (y - 0.56) ** 2 <= 0.055 ** 2 else int(_line(x, y, tri, 0.03))
    if name == "audits":  # a ring with a check mark
        def audits(x, y):
            if _line(x, y, [(0.34, 0.52), (0.46, 0.64), (0.68, 0.38)], 0.04):
                return 2
            return int(0.27 <= ((x - 0.5) ** 2 + (y - 0.5) ** 2) ** 0.5 <= 0.31)
        return audits
    if name == "transcript-folds":  # three lines, the middle one folded
        def folds(x, y):
            if _line(x, y, [(0.25, 0.3), (0.75, 0.3)], 0.025) or _line(x, y, [(0.25, 0.7), (0.75, 0.7)], 0.025):
                return 1
            return 2 if _line(x, y, [(0.25, 0.44), (0.5, 0.56), (0.75, 0.44)], 0.03) else 0
        return folds
    raise KeyError(name)


def draw(name: str) -> bytes:
    """The PNG bytes of one icon."""
    mark, accent = _mark(name), ACCENTS[name]
    palette = {0: BG, 1: INK, 2: accent}
    raw = bytearray()
    for j in range(SIZE):
        raw.append(0)  # filter: none
        for i in range(SIZE):
            acc = [0, 0, 0]
            for sj in range(SS):
                for si in range(SS):
                    c = palette[mark((i + (si + 0.5) / SS) / SIZE, (j + (sj + 0.5) / SS) / SIZE)]
                    acc = [a + b for a, b in zip(acc, c)]
            raw += bytes(round(a / (SS * SS)) for a in acc)

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    head = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)  # 8-bit RGB
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("plugins_dir", nargs="?", default="claude/plugins")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    bad = 0
    for name in ACCENTS:
        target = Path(args.plugins_dir) / name / ".claude-plugin" / "icon.png"
        data = draw(name)
        if args.check:
            same = target.is_file() and target.read_bytes() == data
            print("%s %s" % ("ok  " if same else "DIFF", target))
            bad += not same
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            print("wrote %s (%d bytes)" % (target, len(data)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
