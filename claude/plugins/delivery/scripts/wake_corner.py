#!/usr/bin/env python3
"""A small always-on-top window in the screen's top-right corner: the delivery watcher's last 5 checks.

    wake_corner.py [--root DIR] [--every SECONDS] [--lines N]

It reads .delivery/state/wake-status.log (written by delivery_wake.py after every check) every few seconds and
shows the last checks with their times and news lines. No model, no tokens: plain Python and tkinter. Drag it to
move; double-click to close. Standard library only.
"""
from __future__ import annotations

import argparse
import sys
import tkinter as tk
from pathlib import Path


def entries(text: str, n: int):
    out = []
    for raw in text.splitlines():
        if not raw.strip():
            continue
        if raw.startswith("  ") and out:
            out[-1][1].append(raw.strip())
        else:
            out.append((raw.strip(), []))
    return out[-n:]


def find_root(start: Path):
    for d in [start, *start.parents]:
        if (d / ".delivery").is_dir():
            return d
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root")
    ap.add_argument("--every", type=float, default=5)
    ap.add_argument("--lines", type=int, default=5)
    args = ap.parse_args(argv)
    root = Path(args.root) if args.root else find_root(Path.cwd())
    if root is None:
        print("wake_corner: no .delivery/ folder found", file=sys.stderr)
        return 2
    log = root / ".delivery" / "state" / "wake-status.log"

    win = tk.Tk()
    win.title("Watcher - %s" % root.name)
    win.overrideredirect(True)
    win.attributes("-topmost", True)
    win.attributes("-alpha", 0.9)
    bg, ok, news, dim = "#1e1f29", "#50fa7b", "#f1fa8c", "#8b8fa8"
    win.configure(bg=bg)
    head = tk.Label(win, text="Watcher · %s" % root.name, bg=bg, fg=dim, font=("Consolas", 9), anchor="w")
    head.pack(fill="x", padx=8, pady=(6, 0))
    body = tk.Text(win, bg=bg, fg=ok, font=("Consolas", 9), width=64, height=args.lines * 2,
                   relief="flat", highlightthickness=0, wrap="none")
    body.pack(padx=8, pady=(2, 8))
    body.tag_configure("ok", foreground=ok)
    body.tag_configure("news", foreground=news)
    body.tag_configure("dim", foreground=dim)

    def place():
        win.update_idletasks()
        win.geometry("+%d+%d" % (win.winfo_screenwidth() - win.winfo_width() - 16, 16))

    drag = {}
    win.bind("<ButtonPress-1>", lambda e: drag.update(x=e.x, y=e.y))
    win.bind("<B1-Motion>", lambda e: win.geometry("+%d+%d" % (e.x_root - drag["x"], e.y_root - drag["y"])))
    win.bind("<Double-Button-1>", lambda e: win.destroy())
    for w in (head, body):
        w.bind("<ButtonPress-1>", lambda e: drag.update(x=e.x, y=e.y))
        w.bind("<B1-Motion>", lambda e: win.geometry("+%d+%d" % (e.x_root - drag["x"], e.y_root - drag["y"])))
        w.bind("<Double-Button-1>", lambda e: win.destroy())

    last = [None]

    def refresh():
        try:
            text = log.read_text(encoding="utf-8")
        except OSError:
            text = ""
        if text != last[0]:
            last[0] = text
            body.configure(state="normal")
            body.delete("1.0", "end")
            got = entries(text, args.lines)
            if not got:
                body.insert("end", "No checks yet.\n", "dim")
            rows = 0
            for line, more in got:
                body.insert("end", line + "\n", "news" if " news: " in line else "ok")
                rows += 1
                for m in more:
                    body.insert("end", "  " + m + "\n", "dim")
                    rows += 1
            body.configure(height=max(1, rows), state="disabled")
            place()
        win.after(int(args.every * 1000), refresh)

    refresh()
    place()
    win.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
