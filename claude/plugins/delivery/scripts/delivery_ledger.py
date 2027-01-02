#!/usr/bin/env python3
"""Delivery ledger: .delivery/ledger.json (DELIVERYSPEC section 2).

One file per repository, written only through this module: a lock file, a write to a
temp file in the same folder and an atomic rename. `phases.actual` of a train is derived
from its timestamps and never typed. `events` keeps the last 500 entries.

Module use (best effort for callers, see `record`):
    import delivery_ledger as L
    L.update(root, lambda led: ...)
CLI:
    delivery_ledger.py plan --branch release/29 --release-no 29 --cargo DV148:DV148-fix:409
    delivery_ledger.py hold --train T-... --reason "owner asked" [--until ISO] [--release]
    delivery_ledger.py agent-eta <agent id or task> --setup N --work N --checks N [--basis TEXT]
    delivery_ledger.py measure --train T-... --state clean|regressions|none [--report path]
    delivery_ledger.py show [--json]
    delivery_ledger.py smoke --pr N [--run ID|URL]   record the production smoke of a merged train (needs gh)
    delivery_ledger.py link --pr N [--sha SHA] [--branch B]   link a PR to its open train by hand (needs gh)
    delivery_ledger.py cleaned --pr N                record that a merged train's branches and worktrees are gone

Standard library only. Config: .delivery/config.json (tz, base, ...).
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import forge  # noqa: E402  the one place that starts the forge program (DS349)
import delivery_config  # noqa: E402  DL-18: the smoke opt-out accessors

SCHEMA = 1
EVENT_CAP = 500
DEFAULT_RETENTION_DAYS = 14   # DS156: finished rows older than this are dropped on write; config ledger_retention_days
DEFAULT_TZ = "Europe/Lisbon"
LOCK_STALE_SECONDS = 30
LOCK_WAIT_SECONDS = 10
DIR_NAME = ".delivery"
TRAIN_STATES = ("planned", "joining", "joined", "pushed", "ci", "green", "red", "merged",
                "live", "cleaned", "abandoned")


class LedgerError(Exception):
    pass


# --- paths, time, config ---------------------------------------------------------------

def _has_project_files(cand: Path) -> bool:
    d = cand / DIR_NAME
    return (d / "config.json").is_file() or (d / "ledger.json").is_file()


def main_checkout_of(cand: Path) -> Path | None:
    """DL90: when `cand` is a git worktree (its .git is a file naming .../worktrees/<name>), the main
    checkout that owns it, found by file reads only; None otherwise."""
    dot = cand / ".git"
    try:
        if not dot.is_file():
            return None
        text = dot.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r"^gitdir:\s*(.+?)\s*$", text, re.M)
    if not m:
        return None
    raw = m.group(1).strip()
    if "/worktrees/" not in raw.replace("\\", "/"):
        return None
    gitdir = Path(raw)
    if not gitdir.is_absolute():
        gitdir = cand / gitdir
    common = None
    try:
        rel = (gitdir / "commondir").read_text(encoding="utf-8", errors="replace").strip()
        if rel:
            common = Path(rel) if os.path.isabs(rel) else gitdir / rel
    except OSError:
        pass
    if common is None:
        common = gitdir.parent.parent
    try:
        common = common.resolve()
    except OSError:
        return None
    if common.name != ".git":
        return None
    return common.parent


def find_root(start: str | os.PathLike | None = None) -> Path | None:
    """The project folder up from `start`: the nearest one holding .delivery/ with a config.json or
    ledger.json (DL90: a git worktree resolves to its main checkout when that one holds them), else the
    nearest with .git, else None."""
    p = Path(start or os.getcwd()).resolve()
    chain = [p, *p.parents]
    for cand in chain:
        main = main_checkout_of(cand)
        if main is not None and main != cand and _has_project_files(main):
            return main
        if _has_project_files(cand):
            return cand
    for cand in chain:
        if (cand / DIR_NAME).is_dir():
            return cand
    for cand in chain:
        if (cand / ".git").exists():
            return cand
    return None


def ledger_path(root) -> Path:
    return Path(root) / DIR_NAME / "ledger.json"


def config_path(root) -> Path:
    return Path(root) / DIR_NAME / "config.json"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime | None = None) -> str:
    return (dt or utcnow()).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(text) -> datetime | None:
    if not isinstance(text, str) or not text:
        return None
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def load_config(root) -> dict:
    try:
        data = json.loads(config_path(root).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


_TZ_WARNED: set = set()


def owner_tz(root=None, cfg: dict | None = None):
    name = (cfg if cfg is not None else (load_config(root) if root else {})).get("tz") or DEFAULT_TZ
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception as exc:  # noqa: BLE001 - no tzdata: the ledger must still work, but never silently
        if name not in _TZ_WARNED:
            _TZ_WARNED.add(name)
            print("luismc-delivery: time zone %r cannot be loaded (%s: %s); using UTC. Install tzdata "
                  "(pip install tzdata) or fix `tz`; delivery_doctor.py reports this as a failure."
                  % (name, type(exc).__name__, exc), file=sys.stderr)
        return timezone.utc


def local_iso(text, root=None, cfg=None) -> str:
    dt = parse_iso(text)
    return dt.astimezone(owner_tz(root, cfg)).strftime("%Y-%m-%d %H:%M %Z") if dt else ""


# --- load, lock, atomic write ----------------------------------------------------------

def empty_ledger() -> dict:
    return {"schema": SCHEMA, "updated_at": iso(), "config_ref": ".delivery/config.json",
            "trains": [], "agents": [], "installs": [], "publishes": [],
            "watchers": [], "owner_questions": [], "events": []}


REPLACE_TRIES = 12
REPLACE_PAUSE = 0.05


def load(root) -> dict:
    """The ledger, or an empty one when absent or unreadable (a broken file is never fatal)."""
    try:
        data = json.loads(ledger_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty_ledger()
    if not isinstance(data, dict):
        return empty_ledger()
    base = empty_ledger()
    for key, value in base.items():
        data.setdefault(key, value)
    merge_agent_rows(data)        # DL96: a ledger that holds both ids as two agents reads as one
    overlay_beats(root, data)     # DL575: the watcher beats in its own file
    return data


def load_for_write(root) -> dict:
    """The ledger for a write. Absent: an empty one. Present but unreadable: keep a copy of the file and raise,
    so a write never replaces existing rows with an empty ledger (DL55 F2)."""
    path = ledger_path(root)
    if not path.exists():
        return empty_ledger()
    text = None
    for attempt in range(3):  # a reader or scanner may hold the file for a moment (Windows)
        try:
            text = path.read_text(encoding="utf-8")
            break
        except FileNotFoundError:
            return empty_ledger()
        except OSError as exc:
            if attempt == 2:
                raise LedgerError("ledger %s cannot be read (%s); nothing was written" % (path, exc))
            time.sleep(REPLACE_PAUSE * (attempt + 1))
    try:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("top level is not an object")
    except ValueError as exc:
        copy = path.with_name("%s.broken-%s" % (path.name, datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")))
        with contextlib.suppress(OSError):
            copy.write_text(text, encoding="utf-8", newline="")
        raise LedgerError("ledger %s is not valid JSON (%s); a copy is at %s and nothing was written. "
                          "Fix or remove the file." % (path, exc, copy.name))
    base = empty_ledger()
    for key, value in base.items():
        data.setdefault(key, value)
    return data


@contextlib.contextmanager
def locked(root, wait: float = LOCK_WAIT_SECONDS, stale: float = LOCK_STALE_SECONDS):
    """Exclusive lock through a lock file created with O_EXCL; a stale one is broken."""
    path = ledger_path(root).with_suffix(".json.lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + wait
    fd = None
    while fd is None:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > stale:
                    path.unlink()
                    continue
            except OSError:
                continue
            if time.monotonic() >= deadline:
                raise LockBusy("ledger lock busy: %s" % path)
            time.sleep(0.02)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            os.close(fd)
        with contextlib.suppress(OSError):
            path.unlink()




def replace_retry(tmp, path, replace=None, sleep=None) -> None:
    """os.replace that retries on Windows access denied (WinError 5 / EACCES, seen 31 Oct when a reader or
    scanner briefly holds the target). Other errors, and the last denial, are raised."""
    replace = replace or os.replace
    sleep = sleep or time.sleep
    for attempt in range(REPLACE_TRIES):
        try:
            replace(tmp, path)
            return
        except PermissionError as exc:
            if attempt == REPLACE_TRIES - 1 or getattr(exc, "winerror", 5) not in (5, None):
                raise
            sleep(REPLACE_PAUSE * (attempt + 1))


class LockBusy(LedgerError):
    """Another writer held the ledger lock for the whole wait."""


def write_atomic(root, data: dict) -> None:
    path = ledger_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="ledger.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        replace_retry(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def retention_days(cfg) -> int:
    """ledger_retention_days: whole days finished rows are kept (default 14); 0 keeps everything.
    A bad value (not a whole number, negative, a bool) falls back to the default."""
    v = cfg.get("ledger_retention_days") if isinstance(cfg, dict) else None
    if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
        return v
    return DEFAULT_RETENTION_DAYS


# Finished states: the same sets the hooks treat as closed (hooklib TERMINAL_TRAIN / TERMINAL_AGENT).
_TRAIN_DONE = ("cleaned", "abandoned", "closed")
_AGENT_DONE = ("done", "empty", "failed", "stopped", "disabled")
_INSTALL_DONE = ("done", "failed")


def _latest(row: dict, fields) -> datetime | None:
    stamps = [t for t in (parse_iso(row.get(f)) for f in fields) if t]
    return max(stamps) if stamps else None


def prune(led: dict, days: int, now: datetime | None = None) -> int:
    """DS156: drop finished rows older than `days` (0 = keep all). Returns how many rows went.
    Never drops an open row, a row with no readable timestamp, or a train with an active hold.
    Stop checks (DL-02/03/14/18/30/32/33/76) read only open trains, agents and installs,
    so finished rows are not needed by them. An answered owner question goes too (DL575): only open and recent
    ones are read. The highest-numbered question always stays, because the next id is that number + 1.
    Publishes and watchers are left alone."""
    if not days or days < 0:
        return 0
    from datetime import timedelta
    now = now or utcnow()
    cutoff = now - timedelta(days=days)

    def old(row, fields):
        t = _latest(row, fields)
        return t is not None and t < cutoff

    def question_no(q):
        m = re.fullmatch(r"Q(\d+)", str(q.get("id", "")))
        return int(m.group(1)) if m else -1

    questions = led.get("owner_questions")
    top = max((question_no(q) for q in questions if isinstance(q, dict)), default=-1) if isinstance(questions, list) else -1

    rules = (
        ("trains", lambda t: t.get("state") in _TRAIN_DONE and not hold_active(t, now)
         and old(t, ("created_at", "joined_at", "pushed_at", "green_at", "merged_at", "live_at", "cleaned_at"))),
        ("agents", lambda a: a.get("state") in _AGENT_DONE and old(a, ("started", "last_checked", "last_activity"))),
        ("installs", lambda i: i.get("state") in _INSTALL_DONE and old(i, ("started", "ended"))),
        ("events", lambda e: old(e, ("at",))),
        ("owner_questions", lambda q: q.get("answered_at") and question_no(q) != top
         and old(q, ("asked_at", "answered_at"))),
    )
    dropped = 0
    for key, is_old in rules:
        rows = led.get(key)
        if not isinstance(rows, list):
            continue
        kept = [r for r in rows if not (isinstance(r, dict) and is_old(r))]
        dropped += len(rows) - len(kept)
        led[key] = kept
    return dropped


def prune_watchers(led: dict, now: datetime, alive) -> int:
    """DL118: drop delivery_watch rows whose pid is not alive and whose heartbeat is over 24 hours old.
    A row with a fresh or unreadable heartbeat is kept. `alive(pid)` is injected. Returns how many went."""
    from datetime import timedelta
    rows = led.get("watchers")
    if not isinstance(rows, list):
        return 0
    cutoff = now - timedelta(hours=24)

    def dead(w):
        if not isinstance(w, dict) or w.get("kind") != "delivery_watch":
            return False
        beat = parse_iso(w.get("heartbeat_at"))
        return beat is not None and beat < cutoff and not alive(w.get("pid"))

    kept = [w for w in rows if not dead(w)]
    led["watchers"] = kept
    return len(rows) - len(kept)


# --- watcher heartbeats (DL575) -------------------------------------------------------------
# A beat a minute rewrote the whole ledger. Each watcher now beats in .delivery/state/watch-<pid>.json. Its ledger
# row stays, refreshed now and then, so hooks of an older plugin version still see a live watcher.

def beat_path(root, pid) -> Path:
    return Path(root) / DIR_NAME / "state" / ("watch-%d.json" % int(pid))


def write_beat(root, row: dict) -> None:
    """Replace this watcher's beat file. No fsync: a lost beat is written again a minute later."""
    path = beat_path(root, row["pid"])
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps(row), encoding="utf-8")
        replace_retry(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            tmp.unlink()
        raise


def read_beats(root) -> list:
    """Every readable beat file as a watcher row; a broken one is skipped."""
    out = []
    try:
        files = sorted((Path(root) / DIR_NAME / "state").glob("watch-*.json"))
    except OSError:
        return out
    for path in files:
        try:
            row = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(row, dict) and isinstance(row.get("pid"), int) and parse_iso(row.get("heartbeat_at")):
            out.append(row)
    return out


def overlay_beats(root, led: dict) -> None:
    """Put the newest beat of each watcher in led["watchers"] (in memory only). The ledger row wins when its own beat
    is newer (a watcher of an older version). A row marked `ended` stays ended unless it beat after that."""
    rows = led.get("watchers")
    if not isinstance(rows, list):
        return
    for beat in read_beats(root):
        at = parse_iso(beat["heartbeat_at"])
        same = [w for w in rows if isinstance(w, dict) and w.get("pid") == beat["pid"]]
        if any((parse_iso(w.get("heartbeat_at")) or at) > at for w in same):
            continue
        ended = [w["ended"] for w in same if w.get("started") == beat.get("started")
                 and parse_iso(w.get("ended")) and parse_iso(w["ended"]) >= at]
        new = dict(beat, ended=ended[0]) if ended else beat
        if same:
            rows[rows.index(same[0])] = new
            rows[:] = [w for w in rows if not any(w is s for s in same)]
        else:
            rows.append(new)


def drop_old_beats(root, now: datetime) -> None:
    """Remove beat files over 24 hours old (the age at which prune_watchers drops a dead row)."""
    for row in read_beats(root):
        if (now - parse_iso(row["heartbeat_at"])).total_seconds() > 24 * 3600:
            with contextlib.suppress(OSError):
                beat_path(root, row["pid"]).unlink()


def _guard_state(led: dict) -> tuple:
    ids = [t.get("id") for t in led.get("trains") or [] if isinstance(t, dict)]
    dup = {(i, ids.count(i)) for i in ids if ids.count(i) > 1}   # DL163: the count counts, a third copy is new
    bare = [a for a in led.get("agents") or [] if isinstance(a, dict) and not a.get("task")]
    return dup, [json.dumps(a, sort_keys=True, default=str) for a in bare]


def check_write_guards(led: dict, before: tuple) -> None:
    """DL156: refuse a write that adds a duplicate train id or an agent row without a task. Rows that were
    already wrong when the ledger was read stay loadable and writable."""
    dup_before, bare_before = before
    dup_now, bare_now = _guard_state(led)
    new_dup = sorted({str(i) for i, _ in dup_now - dup_before})
    if new_dup:
        raise LedgerError("train id %s is already in the ledger; nothing was written. Run `delivery_ledger.py plan` "
                          "again: it picks the next free id." % ", ".join(new_dup))
    fresh = [r for r in bare_now if r not in bare_before]
    if fresh:
        raise LedgerError("an agent row has no task; nothing was written. Name the task in the launch block "
                          "(`task: <ID>`) or set `task` on the row.")


def update(root, fn, **lock_kw) -> dict:
    """Lock, load, expire old finished rows, apply fn(ledger), derive phases, cap events, write. Returns the ledger.
    DL575: when nothing differs from the file as loaded, nothing is written and `updated_at` stays."""
    with locked(root, **lock_kw):
        exists = ledger_path(root).exists()
        led = load_for_write(root)
        loaded = json.dumps(led)          # before the merge and the prune, so what they change is still saved
        merge_agent_rows(led)
        prune(led, retention_days(load_config(root)))   # before fn: a row fn adds or changes now is never pruned in this write
        before = _guard_state(led)
        fn(led)
        check_write_guards(led, before)
        for train in led.get("trains", []):
            derive_phases(train)
        led["events"] = led.get("events", [])[-EVENT_CAP:]
        led["schema"] = SCHEMA
        if exists and json.dumps(led) == loaded:
            return led
        led["updated_at"] = iso()
        write_atomic(root, led)
        return led


def plugin_version() -> str:
    """The installed plugin's version (from its plugin.json next to these scripts); '' when unreadable."""
    try:
        meta = json.loads((Path(__file__).resolve().parent.parent / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        return str(meta.get("version") or "")
    except (OSError, ValueError, AttributeError):
        return ""


def version_key(text) -> tuple:
    """'1.11.0' -> (1, 11, 0); anything unreadable -> () which sorts before every real version."""
    try:
        return tuple(int(x) for x in str(text).strip().split("."))
    except ValueError:
        return ()


def agent_ids(row: dict) -> list:
    """Every id one agent entry answers to: its id, `trigger_id`, `run_ids` and the older `alt_ids`."""
    out = []
    for value in [row.get("id"), row.get("trigger_id")] + list(row.get("run_ids") or []) + list(row.get("alt_ids") or []):
        if isinstance(value, str) and value and value not in out:
            out.append(value)
    return out


def link_run_id(row: dict, run_id) -> bool:
    """DL96: store another id (a cse_ run of a trig_ launch) on the same entry. True when it was new."""
    if not isinstance(run_id, str) or not run_id or run_id in agent_ids(row):
        return False
    row["run_ids"] = list(row.get("run_ids") or []) + [run_id]
    return True


def find_agent(led: dict, key, open_only: bool = False):
    """The one agent entry that answers to `key` (any of its ids, or its task)."""
    for a in led.get("agents") or []:
        if isinstance(a, dict) and (not open_only or a.get("state") not in _AGENT_DONE) and _agent_matches(a, key):
            return a
    return None


def merge_agent_rows(led: dict) -> int:
    """DL52/DL96: one launch can leave two rows, the routine id (trig_...) and the run session id (cse_...).
    They are one agent when they share a task and branch, or when one names the other's id (`trigger_id`,
    `run_ids`). Merge into the first row; the other ids go to `run_ids`. Returns rows merged."""
    rows = led.get("agents")
    if not isinstance(rows, list):
        return 0
    kept, merged = [], 0
    for row in rows:
        twin = None
        if isinstance(row, dict):
            mine = set(agent_ids(row))
            for other in kept:
                if not isinstance(other, dict):
                    continue
                linked = bool(mine & set(agent_ids(other)))
                same = bool(row.get("task") and row.get("branch") and other.get("task") == row["task"]
                            and other.get("branch") == row["branch"]
                            and {_id_kind(other.get("id")), _id_kind(row.get("id"))} == {"trig", "cse"})
                if linked or same:
                    twin = other
                    break
        if twin is None:
            kept.append(row)
            continue
        for key, value in row.items():
            if key not in ("run_ids", "alt_ids") and twin.get(key) in (None, "", [], {}) and value not in (None, "", [], {}):
                twin[key] = value
        for value in agent_ids(row):
            link_run_id(twin, value)
        merged += 1
    for row in kept:
        if isinstance(row, dict) and row.get("alt_ids"):       # migrate the older field
            for value in row.pop("alt_ids"):
                link_run_id(row, value)
    if merged:
        led["agents"] = kept
    return merged


def _id_kind(value) -> str:
    text = str(value or "")
    return "trig" if text.startswith("trig_") else "cse" if text.startswith("cse_") else ""


def _agent_matches(a: dict, key: str) -> bool:
    return key in agent_ids(a) or a.get("task") == key


def add_event(led: dict, kind: str, ref: str = "", by: str = "ledger", at: str | None = None) -> None:
    led.setdefault("events", []).append({"at": at or iso(), "kind": kind, "ref": ref, "by": by})
    led["events"] = led["events"][-EVENT_CAP:]


# --- phases ----------------------------------------------------------------------------

# name, start field, end field. A gap between two phases is implied, never a phase (DL-17).
PHASE_RULES = (
    ("join", "created_at", "joined_at"),
    ("ci", "pushed_at", "green_at"),
    ("merge", "green_at", "merged_at"),
    ("deploy", "merged_at", "live_at"),
    ("smoke", "live_at", "smoke.at"),
    ("clean", "live_at", "cleaned_at"),
)


def _field(train: dict, dotted: str):
    cur = train
    for part in dotted.split("."):
        cur = cur.get(part) if isinstance(cur, dict) else None
    return cur


def derive_phases(train: dict) -> list[dict]:
    """Fill train['phases']['actual'] from timestamps: a phase exists once both ends do and
    end >= start. `clean` is not a spec phase name, so it is left out of the list."""
    actual = []
    for name, start_f, end_f in PHASE_RULES:
        if name == "clean":
            continue
        start, end = _field(train, start_f), _field(train, end_f)
        s, e = parse_iso(start), parse_iso(end)
        if s and e and e >= s:
            actual.append({"name": name, "start": start, "end": end})
    phases = train.setdefault("phases", {})
    phases.setdefault("planned", [])
    phases["actual"] = actual
    return actual


# --- trains ----------------------------------------------------------------------------

def next_train_id(led: dict, prefix: str) -> str:
    """DL156: the first free `<prefix>NN`, above every number already used (a count could repeat an id)."""
    used = 0
    for t in led.get("trains") or []:
        tail = str(t.get("id", ""))[len(prefix):] if str(t.get("id", "")).startswith(prefix) else ""
        if tail.isdigit():
            used = max(used, int(tail))
    return "%s%02d" % (prefix, used + 1)


def valid_branch(branch) -> bool:
    """DL382: a train needs a real branch head; an empty name, 'None' or a detached 'HEAD' is not one."""
    return isinstance(branch, str) and branch.strip() not in ("", "None", "null", "HEAD")


def new_train(led: dict, branch: str, release_no=None, cargo=None, cfg=None, planned=None,
              now: datetime | None = None) -> dict:
    if not valid_branch(branch):
        raise LedgerError("no train without a branch head (got %r)" % (branch,))
    now = now or utcnow()
    day = now.astimezone(owner_tz(cfg=cfg or {})).strftime("%Y-%m-%d")
    prefix = "T-%s-" % day
    train = {
        "id": next_train_id(led, prefix),
        "release_no": release_no, "branch": branch, "pr": None, "state": "planned",
        "hold": None, "cargo": cargo or [],
        "phases": {"planned": planned or [], "actual": []},
        "ci": {"head_sha": None, "run_ids": [], "state": "queued", "started_at": None},
        "measure": {"state": "none", "at": None, "report": None},
        "smoke": {"state": None, "at": None},
        "created_at": iso(now), "joined_at": None, "pushed_at": None, "green_at": None,
        "merged_at": None, "live_at": None, "cleaned_at": None,
    }
    led["trains"].append(train)
    add_event(led, "train.plan", train["id"], "delivery_ledger")
    return train


def find_train(led: dict, key=None, *, pr=None, branch=None) -> dict | None:
    """The train with this id, else with this PR, else on this branch (DL138: a PR number or a branch each match)."""
    if pr is not None and not key:
        for t in led.get("trains", []):
            if t.get("pr") == pr:
                return t
    for t in led.get("trains", []):
        if key and t.get("id") == key:
            return t
        if pr is not None and t.get("pr") == pr:
            return t
        if branch and t.get("branch") == branch:
            return t
    return None


def set_train_state(train: dict, state: str, at: str | None = None) -> None:
    """Move a train to `state` and stamp the matching timestamp (first stamp wins)."""
    at = at or iso()
    train["state"] = state
    stamp = {"joined": "joined_at", "pushed": "pushed_at", "green": "green_at",
             "merged": "merged_at", "live": "live_at", "cleaned": "cleaned_at"}.get(state)
    if stamp and not train.get(stamp):
        train[stamp] = at


def hold_active(train: dict, now: datetime | None = None) -> bool:
    hold = train.get("hold")
    if not hold:
        return False
    until = parse_iso(hold.get("until")) if isinstance(hold, dict) else None
    return not (until and until <= (now or utcnow()))


def _ci_train(led: dict, kw: dict):
    """DL156: the train a CI result belongs to, by PR number and head SHA, never by id alone. A train with a PR
    takes the result only for that PR; one whose head is known takes it only for that commit (or for a push it
    has not seen, when the PR matches)."""
    pr, sha = kw.get("pr"), str(kw.get("sha") or "")

    def head_ok(t):
        head = str((t.get("ci") or {}).get("head_sha") or "")
        return not (head and sha) or head.startswith(sha[:7]) or sha.startswith(head[:7])

    trains = led.get("trains") or []
    if pr is not None:
        rows = [t for t in trains if t.get("pr") == pr]
        rows = [t for t in rows if not kw.get("train") or t.get("id") == kw["train"]] or rows
        if rows:
            return next((t for t in rows if head_ok(t)), rows[0] if len(rows) == 1 else None)
    if sha:
        hit = next((t for t in trains if str((t.get("ci") or {}).get("head_sha") or "").startswith(sha[:7])), None)
        if hit:
            return hit
    t = find_train(led, kw.get("train"), branch=kw.get("branch"))
    if t is not None and (not sha or head_ok(t)) and (not kw.get("branch") or t.get("branch") == kw["branch"] or kw.get("train")):
        return t if not t.get("pr") or t.get("pr") == pr else None   # a train with another PR is not ours
    return None


# --- generic best-effort entry point for other scripts ---------------------------------

def record(root, op: str, **kw) -> bool:
    """Best effort: apply a named write; never raises, returns whether it wrote.

    ops: train_state(train|pr|branch, state, **fields), cargo(train|branch, task, **fields),
         ci(train|pr|branch, sha, state), event(kind, ref, by).
    """
    try:
        if root is None or not Path(root).is_dir():
            return False

        def fn(led):
            by = kw.get("by", "script")
            if op == "event":
                add_event(led, kw.get("kind", "event"), kw.get("ref", ""), by)
                return
            if op == "agents_done":
                # DL127: close the open agents of a shipped train's cargo (task) or of its branches
                t = find_train(led, kw.get("train"), pr=kw.get("pr"))
                tasks = {str(c.get("task")) for c in ((t or {}).get("cargo") or []) if isinstance(c, dict) and c.get("task")}
                tasks |= {str(x) for x in kw.get("tasks") or []}
                branches = {str(x) for x in kw.get("branches") or []}
                for a in led.get("agents") or []:
                    if not isinstance(a, dict) or a.get("state") in _AGENT_DONE:
                        continue
                    if str(a.get("task")) in tasks or (a.get("branch") and str(a["branch"]) in branches):
                        a["state"], a["done_by"], a["result"] = "done", by, "ready"
                        a["needs_check"], a["done_at"] = False, iso()
                        a.setdefault("finished_at", a["done_at"])   # DL168
                        add_event(led, "agent.done", "%s by %s (shipped)" % (a.get("task") or a.get("id"), by), by)
                return
            if op == "ci":
                train = _ci_train(led, kw)
            else:
                train = find_train(led, kw.get("train"), pr=kw.get("pr"), branch=kw.get("branch"))
            if train is None and op == "ci" and kw.get("sha") and not kw.get("pr") and not kw.get("train"):
                # DS97: fall back only to the one unheld pushed/ci train whose head is not known yet;
                # a held train, or a train whose head is another commit, never takes a stray result
                cands = [t for t in led["trains"] if t.get("state") in ("pushed", "ci") and not hold_active(t)
                         and not (t.get("ci") or {}).get("head_sha")]
                train = cands[0] if len(cands) == 1 else None
            if train is None and kw.get("create") and valid_branch(kw.get("branch")) and op in ("ci", "train_state", "cargo"):
                # DL138: no train for the branch or the PR head: make it, as `plan --branch` would
                train = new_train(led, str(kw["branch"]), cfg=load_config(root))
                if kw.get("pr") is not None:
                    train["pr"] = kw["pr"]
                if op == "ci":
                    set_train_state(train, "ci")
            if train is not None and op == "ci":
                if kw.get("pr") is not None and not train.get("pr"):
                    train["pr"] = kw["pr"]
            if train is None:
                add_event(led, "%s.unmatched" % op, str(kw.get("train") or kw.get("pr") or kw.get("branch")), by)
                return
            if op == "train_state":
                for k, v in (kw.get("fields") or {}).items():
                    train[k] = v
                if kw.get("state"):
                    set_train_state(train, kw["state"])
                add_event(led, "train.%s" % train["state"], train["id"], by)
            elif op == "cargo":
                row = next((c for c in train["cargo"] if c.get("task") == kw.get("task")), None)
                if row is None:
                    row = {"task": kw.get("task")}
                    train["cargo"].append(row)
                row.update(kw.get("fields") or {})
                add_event(led, "cargo.%s" % kw.get("task"), train["id"], by)
            elif op == "ci":
                train["ci"].update({"head_sha": kw.get("sha"), "state": kw.get("state")})
                for k in ("run_started_at", "run_completed_at"):   # DL168: wall time of the run
                    if kw.get(k):
                        train["ci"][k] = kw[k]
                if kw.get("state") == "success":
                    set_train_state(train, "green")
                elif kw.get("state") == "failure":
                    set_train_state(train, "red")
                add_event(led, "ci.%s" % kw.get("state"), train["id"], by)

        update(root, fn)
        return True
    except Exception:  # noqa: BLE001 - recording must never break the caller
        return False


# --- CLI ---------------------------------------------------------------------------------

def adopt_open_pr(led: dict, train_id: str, item: dict, by: str) -> bool:
    """CO688: a train whose branch already has an open pull request takes it: `pr`, the PR head as `ci.head_sha`
    when none is known, and state `ci` unless the PR is a draft. False when the train has a PR already."""
    t = find_train(led, train_id)
    if t is None or t.get("pr") or not isinstance(item, dict) or not item.get("number"):
        return False
    t["pr"] = int(item["number"])
    head = item.get("headRefOid")
    if head and not (t.get("ci") or {}).get("head_sha"):
        t.setdefault("ci", {})["head_sha"] = head
    if not item.get("isDraft") and t.get("state") in ("planned", "joining", "joined", "pushed"):
        set_train_state(t, "ci", iso())
    add_event(led, "train.pr_adopted", "%s #%s" % (t["id"], t["pr"]), by)
    return True


def open_prs_of(root, branch: str, run) -> list | None:
    """The open pull requests whose head is `branch` ([{number, headRefOid, isDraft}]); None when gh cannot say."""
    found = _forge_call(root, run, forge.prs_for_head, branch, "open")
    if not isinstance(found, list):
        return None
    return [{"number": p["number"], "headRefOid": p["head_sha"], "isDraft": p["draft"]} for p in found]


def _cmd_plan(root, args, run=None) -> int:
    cfg = load_config(root)
    cargo = []
    for spec in args.cargo or []:
        parts = spec.split(":")
        row = {"task": parts[0], "branch": parts[1] if len(parts) > 1 else None,
               "pr": int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else None,
               "sha": None, "gate": "none", "joined_sha": None, "paths": []}
        cargo.append(row)
    planned = []
    for spec in args.phase or []:  # name=minutes
        name, _, mins = spec.partition("=")
        if mins.isdigit():
            planned.append({"name": name, "minutes": int(mins), "basis": "plan"})
    out = {}

    def fn(led):
        # DL138: one open train per branch; a second plan for it returns the first
        t = next((x for x in led["trains"] if x.get("branch") == args.branch
                  and x.get("state") not in ("merged", "live", "cleaned", "abandoned")), None)
        if t is None:
            t = new_train(led, args.branch, args.release_no, cargo, cfg, planned)
        else:
            # DL528: a row made earlier (e.g. by the PR hook) may lack the release and cargo; fill only what is empty
            if t.get("release_no") is None and args.release_no is not None:
                t["release_no"] = args.release_no
            if not t.get("cargo") and cargo:
                t["cargo"] = cargo
        out["train"] = t
    update(root, fn)
    # CO688: the branch may already have an open pull request (opened before the train was planned): adopt it at
    # once, or the watcher never learns the number. One open PR only; none, several or no gh: leave it.
    found = open_prs_of(root, args.branch, run or _run)
    if found and len(found) == 1:
        tid = out["train"]["id"]
        update(root, lambda led: adopt_open_pr(led, tid, found[0], "delivery_ledger"))
    print(out["train"]["id"])
    return 0


def _cmd_hold(root, args) -> int:
    def fn(led):
        t = find_train(led, args.train)
        if t is None:
            raise LedgerError("no train %s" % args.train)
        if args.release:
            t["hold"] = None
            add_event(led, "hold.release", t["id"], "owner")
        else:
            if not args.reason:
                raise LedgerError("a hold needs --reason (the owner's reason)")
            t["hold"] = {"reason": args.reason, "by": args.by, "until": args.until}
            add_event(led, "hold.set", t["id"], args.by)
    update(root, fn)
    return 0


def _cmd_measure(root, args) -> int:
    def fn(led):
        t = find_train(led, args.train)
        if t is None:
            raise LedgerError("no train %s" % args.train)
        t["measure"] = {"state": args.state, "at": iso(), "report": args.report}
        add_event(led, "measure.%s" % args.state, t["id"], "measure")
    update(root, fn)
    return 0


# --- DL303: owns overlap between agents --------------------------------------------------------

def brief_owns(text: str) -> str:
    """The `owns:` value of a brief's delivery block (the first `owns:` line; '' when there is none)."""
    blk = re.search(r"```delivery\s*\n(.*?)```", text or "", re.S)
    m = re.search(r"^[ \t]*owns:[ \t]*(.+)$", blk.group(1) if blk else (text or ""), re.M)
    return m.group(1).strip() if m else ""


def _strip_parens(text: str) -> str:
    out, depth = [], 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")" and depth:
            depth -= 1
        elif not depth:
            out.append(ch)
    return "".join(out)


def owns_paths(text) -> list:
    """DL303: [(path, open)] from an owns line. Parenthetical notes go; '<...>' placeholders and globs cut the
    path to its fixed prefix (open=True); items that are prose, not paths, are dropped."""
    out = []
    for item in re.split(r"[,;]", _strip_parens(str(text or ""))):
        item = item.strip().strip("`'\"").replace("\\", "/")
        is_open = False
        m = re.search(r"[<*?\[{]", item)
        if m:
            item, is_open = item[:m.start()], True
        item = item.strip()
        if not item or re.search(r"\s", item) or ("/" not in item and "." not in item):
            continue
        out.append((item, is_open or item.endswith("/")))
    return out


def owns_overlap(a_text, b_text) -> list:
    """DL303: the overlapping paths of two owns lines: the same path, or one a prefix of the other."""
    hits = set()
    for pa, oa in owns_paths(a_text):
        for pb, ob in owns_paths(b_text):
            for x, ox, y in ((pa, oa, pb), (pb, ob, pa)):    # x may be the prefix of y
                if y == x or (y.startswith(x) and (ox or y[len(x)] == "/")):
                    hits.add(x)
                    break
    return sorted(hits)


def _agent_joined(led: dict, a: dict) -> bool:
    if a.get("joined"):
        return True
    task = a.get("task")
    for t in led.get("trains") or []:
        if t.get("state") in ("joined", "pushed", "ci", "green", "red", "merged", "live", "cleaned") and \
                any(isinstance(c, dict) and c.get("task") == task for c in t.get("cargo") or []):
            return True
    return False


def owns_warnings(led: dict, me: dict, owns) -> list:
    """DL303: one WARNING per running agent, or done agent not yet joined, whose owns overlaps `owns`."""
    out = []
    for o in led.get("agents") or []:
        if not isinstance(o, dict) or o is me or not o.get("owns"):
            continue
        if o.get("state") in _AGENT_DONE and (o.get("state") != "done" or _agent_joined(led, o)):
            continue
        hit = owns_overlap(owns, o["owns"])
        if hit:
            out.append("WARNING: agent %s (%s, %s) already owns %s; this brief may repeat its slice; consider merging these tasks into that agent's brief"
                       % (o.get("task") or o.get("id"), o.get("id") or "-", o.get("state"), ", ".join(hit)))
    return out


def _cmd_agent_eta(root, args) -> int:
    from datetime import timedelta
    bd = {"setup": args.setup, "work": args.work, "checks": args.checks}
    total = sum(bd.values())
    box = {}
    owns = getattr(args, "owns", None) or ""
    if getattr(args, "brief", None):
        try:
            owns = brief_owns(Path(args.brief).read_text(encoding="utf-8", errors="replace"))
        except OSError as exc:
            raise LedgerError("cannot read brief %s: %s" % (args.brief, exc))

    def fn(led):
        key = str(args.agent)
        rows = [a for a in led["agents"] if a.get("state") not in _AGENT_DONE and _agent_matches(a, key)]
        if not rows:
            raise LedgerError("no open agent %s" % key)
        a = rows[0]
        start = parse_iso(a.get("started")) or utcnow()
        a["eta"] = {"total_min": total, "breakdown": bd, "basis": args.basis, "due": iso(start + timedelta(minutes=total))}
        add_event(led, "agent.eta", str(a.get("task") or a.get("id") or ""), "delivery_ledger")
        box["eta"] = a["eta"]
        if owns:
            box["warn"] = owns_warnings(led, a, owns)
            a["owns"] = owns
    update(root, fn)
    for line in box.get("warn") or []:
        print(line, file=sys.stderr)
    print(json.dumps(box["eta"], indent=2))
    return 0


def _cmd_agent_done(root, args) -> int:
    """DL14: the session's fallback record for a cloud agent whose run it read with RemoteTrigger list_runs."""
    box = {}

    def fn(led):
        key = str(args.agent)
        rows = [a for a in led["agents"] if a.get("state") in ("queued", "running", "pushed", "stalled")
                and _agent_matches(a, key)]
        if not rows:
            if any(a.get("state") in _AGENT_DONE and _agent_matches(a, key) for a in led["agents"]):
                box["closed"] = True      # DL392: a closed row is not an error
                return
            raise LedgerError("no open agent %s" % key)
        a = rows[0]
        a["state"] = "failed" if args.result == "failed" else "done"
        a["done_by"] = args.by
        a["result"] = args.result
        a["needs_check"] = args.result == "not-ready"
        a["done_at"] = iso()
        a.setdefault("finished_at", a["done_at"])   # DL168
        add_event(led, "agent.%s" % a["state"], "%s by %s (%s)" % (a.get("task") or a.get("id"), args.by, args.result),
                  "delivery_ledger")
    update(root, fn)
    if box.get("closed"):
        print("agent %s is already closed" % args.agent)
    return 0


_PROJECT_ROW_RE = re.compile(r'<tr\b[^>]*\bdata-task="([^"]+)"[^>]*>(.*?)</tr>', re.S | re.I)
_PROJECT_CHIP_RE = re.compile(r'status-chip\s+status-([a-z-]+)', re.I)
CLOSED_STATUSES = ("live", "dropped", "built")


def _registry_statuses(root) -> dict | None:
    """DL151: {task id: status} from registry.json in the artifacts record_dir (default docs/project).
    None when there is no readable registry."""
    rec = "docs/project"
    try:
        cfg = json.loads((Path(root) / "docs" / "docs.json").read_text(encoding="utf-8"))
        if isinstance(cfg, dict) and isinstance(cfg.get("record_dir"), str) and cfg["record_dir"]:
            rec = cfg["record_dir"]
    except (OSError, ValueError, TypeError):
        pass
    try:
        data = json.loads((Path(root) / rec / "registry.json").read_text(encoding="utf-8"))
        rows = data.get("tasks") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            return None
        return {str(r["id"]): str(r.get("status") or "").lower() for r in rows if isinstance(r, dict) and r.get("id")}
    except (OSError, ValueError, TypeError):
        return None


def project_statuses(root) -> dict:
    """DL127/DL151: {task id: status} from the project record: registry.json first, then the data-task rows
    of docs/project/*.html. Read defensively: anything missing or unreadable is skipped; never raises."""
    reg = _registry_statuses(root)
    if reg:
        return reg
    out = {}
    try:
        d = Path(root) / "docs" / "project"
        files = sorted(d.glob("*.html"))
    except (OSError, TypeError, ValueError):
        return out
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
            for m in _PROJECT_ROW_RE.finditer(text):
                chip = _PROJECT_CHIP_RE.search(m.group(2))
                if chip:
                    out[m.group(1).strip()] = chip.group(1).lower()
        except Exception:  # noqa: BLE001
            continue
    return out


def stale_agents(root, record=None, led: dict | None = None) -> list:
    """DL151: open ledger agents whose task the project record shows as Live, Built or Dropped, as
    [{task, id, status}]. `record` is {task: status}; None reads the project record under `root`.
    `led` defaults to the ledger of `root`. No record, no ledger or any error: []."""
    try:
        if isinstance(record, dict) and "agents" in record:   # older call: (root, ledger)
            record, led = None, record
        status = project_statuses(root) if record is None else {str(k): str(v).lower() for k, v in record.items()}
        if not status:
            return []
        led = led if led is not None else load(root)
        return [{"task": str(a["task"]), "id": a.get("id") or "-", "status": status[str(a["task"])]}
                for a in led.get("agents") or []
                if isinstance(a, dict) and a.get("task") and a.get("state") not in _AGENT_DONE
                and status.get(str(a["task"])) in CLOSED_STATUSES]
    except Exception:  # noqa: BLE001
        return []


RECORD_CLOSE = {"live": "task-live", "dropped": "task-dropped"}


def close_by_record(led: dict, record: dict | None) -> list:
    """DL450 (D405): mark each open agent row done whose task the registry shows Live or Dropped:
    done_by task-live or task-dropped, done_at, needs_check false, event agent.closed_by_record.
    `record` is {task: status} from the registry; None or empty changes nothing. A row reopened with
    agent-check --reopen (it carries reopened_at) is left open. Returns the closed rows."""
    if not record:
        return []
    status = {str(k): str(v).lower() for k, v in record.items()}
    out = []
    for a in led.get("agents") or []:
        if not isinstance(a, dict) or not a.get("task") or a.get("state") in _AGENT_DONE or a.get("reopened_at"):
            continue
        by = RECORD_CLOSE.get(status.get(str(a["task"])))
        if not by:
            continue
        a["state"], a["done_by"], a["needs_check"], a["done_at"] = "done", by, False, iso()
        add_event(led, "agent.closed_by_record", str(a["task"]), by)
        out.append(a)
    return out


def close_by_record_on_disk(root) -> list:
    """DL450: close_by_record on the ledger file with the registry of `root`. No registry: nothing.
    Returns [{task, id, done_by}] of the rows it closed."""
    record = _registry_statuses(root)
    if not record:
        return []
    box = []

    def fn(led):
        box.extend({"task": str(a.get("task")), "id": a.get("id") or "-", "done_by": a["done_by"]}
                   for a in close_by_record(led, record))
    update(root, fn)
    return box


def _run_cmd(argv, root, timeout=25):
    """DL303: stdout of a command, None on any failure. Tests replace this with a fake. A forge argv goes through forge."""
    args = forge.args_of(argv)
    kw = dict(cwd=str(root), text=True, encoding="utf-8", errors="replace", timeout=timeout)
    try:
        p = forge.run(args, **kw) if args is not None else subprocess.run(argv, capture_output=True, **kw)
        return p.stdout if p.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


_REAL_RUN_CMD = _run_cmd


def branch_commit_time(root, branch) -> datetime | None:
    """DL303: the committer time of the newest commit on `origin/<branch>`; None when the branch is missing
    or every lookup fails. `git ls-remote` first, then the GitHub API, then a fetch and `git log`."""
    if not branch:
        return None
    ref = _run_cmd(["git", "ls-remote", "--heads", "origin", str(branch)], root)
    if ref is not None and not ref.strip():
        return None                                   # the branch does not exist (yet)
    if _run_cmd is _REAL_RUN_CMD:
        ctx = forge.scoped(cwd=root, timeout=25)
    else:       # a test replaced the seam: it answers the forge argv
        def runner(a):
            out = _run_cmd(forge.command(a), root)
            return (1, "") if out is None else (0, out)
        ctx = forge.scoped(runner=runner)
    try:
        with ctx:
            out = forge.commit_date(branch)
    except (forge.ForgeError, OSError, subprocess.SubprocessError, ValueError):
        out = None
    when = parse_iso((out or "").strip())
    if when is None and _run_cmd(["git", "fetch", "origin", str(branch)], root, 60) is not None:
        when = parse_iso((_run_cmd(["git", "log", "-1", "--format=%cI", "origin/%s" % branch], root) or "").strip())
    return when


def agent_liveness(root, a: dict, last_event_at=None):
    """DL303: (time, source) of an agent's last sign of life. The branch's last commit counts first (the run's
    last_event_at lags); last_event_at is the fallback when the branch is missing or the lookup fails. When both
    are known, the newer one wins."""
    branch_at = branch_commit_time(root, a.get("branch"))
    event_at = parse_iso(last_event_at)
    if branch_at is not None and (event_at is None or branch_at >= event_at):
        return branch_at, "branch"
    if event_at is not None:
        return event_at, "last_event_at"
    return None, "none"


def _agent_reopen(root, args) -> int:
    """DL396: agent-check --reopen <trigger> puts a closed agent row back to running and logs an event."""
    key = str(args.reopen)
    box = {}

    def fn(led):
        rows = [a for a in led["agents"] if _agent_matches(a, key)]
        if not rows:
            raise LedgerError("no agent %s" % key)
        closed = [a for a in rows if a.get("state") in _AGENT_DONE]
        if not closed:
            box["open"] = True
            return
        a = closed[-1]
        a["state"] = "running"
        for k in ("done_by", "done_at", "finished_at", "result"):
            a.pop(k, None)
        a["needs_check"] = False
        a["last_checked"] = iso()
        a["reopened_at"] = a["last_checked"]   # DL450: close_by_record leaves a reopened row open
        add_event(led, "agent.reopened", str(a.get("task") or a.get("id") or ""), "delivery_ledger")
    update(root, fn)
    print("agent %s is already open" % key if box.get("open") else "agent %s reopened" % key)
    return 0


def _cmd_agent_check(root, args) -> int:
    """DL127: record that the session looked at an open agent (sets last_checked), so nobody edits the JSON.
    DL303: also records the agent's liveness time and which source gave it."""
    box = {}
    if getattr(args, "reopen", None):
        return _agent_reopen(root, args)
    record = _registry_statuses(root)      # DL450: rows of Live or Dropped tasks close first
    seen = load(root)
    close_by_record(seen, record)          # in memory only: the write is in fn below
    rows = [a for a in seen["agents"] if a.get("state") not in _AGENT_DONE and _agent_matches(a, str(args.agent))]
    live_at, source = agent_liveness(root, rows[0], getattr(args, "last_event_at", None)) if rows else (None, "none")

    def fn(led):
        key = str(args.agent)
        close_by_record(led, record)
        rows = [a for a in led["agents"] if a.get("state") not in _AGENT_DONE and _agent_matches(a, key)]
        if not rows:
            if any(a.get("state") in _AGENT_DONE and _agent_matches(a, key) for a in led["agents"]):
                box["closed"] = True      # DL392
                return
            raise LedgerError("no open agent %s" % key)
        a = rows[0]
        prev = parse_iso(a.get("last_checked")) or parse_iso(a.get("started"))
        a["last_checked"] = iso()
        if getattr(args, "note", None):
            a["note"] = args.note          # DL392
        box["at"] = a["last_checked"]
        # DL564 (D460): a check that finds the agent alive clears a stall: a newer sign of life than the last
        # check, or a note given without --stalled. The Stop hook then ignores the older stall flag.
        flagged = a.get("state") == "stalled" or a.get("stalled") is True
        alive = not getattr(args, "stalled", False) and (
            bool(getattr(args, "note", None)) or (live_at is not None and (prev is None or live_at > prev)))
        if flagged and alive:
            if a.get("state") == "stalled":
                a["state"] = "running"
            a["stalled"] = False
            a.pop("check_note", None)
            a["alive_checked_at"] = a["last_checked"]
            add_event(led, "agent.stall_cleared", str(a.get("task") or a.get("id") or ""), "delivery_ledger")
        a["liveness_source"] = source
        if live_at is not None:
            a["liveness_at"] = iso(live_at)
        add_event(led, "agent.checked", str(a.get("task") or a.get("id") or ""), "delivery_ledger")
    update(root, fn)
    if box.get("closed"):
        print("agent %s is already closed" % args.agent)
        return 0
    print(box["at"] + " liveness=%s source=%s" % (iso(live_at) if live_at else "-", source))
    return 0


def agent_minutes(a: dict):
    """DL168: minutes from an agent's start to its finish (finished_at, else done_at); None when unknown."""
    start, end = parse_iso(a.get("started")), parse_iso(a.get("finished_at") or a.get("done_at"))
    if not start or not end or end < start:
        return None
    return (end - start).total_seconds() / 60.0


def eta_summary(led: dict, last: int = 20):
    """DL168: 'cloud agents: eta median X min vs actual median Y min (last 20)', or None without done cloud agents."""
    import statistics
    rows = [a for a in led.get("agents") or [] if isinstance(a, dict) and a.get("where") == "cloud"
            and a.get("state") == "done" and agent_minutes(a) is not None
            and isinstance(a.get("eta"), dict) and a["eta"].get("total_min")]
    rows = sorted(rows, key=lambda a: parse_iso(a.get("finished_at") or a.get("done_at")))[-last:]
    if not rows:
        return None
    return "cloud agents: eta median %.0f min vs actual median %.0f min (last %d)" % (
        statistics.median(float(a["eta"]["total_min"]) for a in rows),
        statistics.median(agent_minutes(a) for a in rows), last)


def _cmd_show(root, args) -> int:
    autoclose(root)
    led = load(root)
    if args.json:
        print(json.dumps(led, indent=2, ensure_ascii=False))
        return 0
    cfg = load_config(root)
    print("ledger updated %s" % local_iso(led.get("updated_at"), cfg=cfg))
    seen = [t.get("id") for t in led["trains"]]
    for tid in sorted({i for i in seen if seen.count(i) > 1}, key=str):
        print("WARNING: train id %s is used by %d rows. Give the newer rows free ids: run `delivery_ledger.py plan` "
              "for a new release, and edit the duplicate id in .delivery/ledger.json." % (tid, seen.count(tid)))
    for t in led["trains"]:
        hold = " HOLD(%s)" % t["hold"].get("reason") if t.get("hold") else ""
        print("train %s %s pr=%s state=%s ci=%s%s" % (t["id"], t.get("branch"), t.get("pr"), t.get("state"),
                                                       (t.get("ci") or {}).get("state"), hold))
        for ph in t.get("phases", {}).get("actual", []):
            print("  %-7s %s -> %s" % (ph["name"], local_iso(ph["start"], cfg=cfg), local_iso(ph["end"], cfg=cfg)))
    for a in led["agents"]:
        took = agent_minutes(a)
        eta_min = (a.get("eta") or {}).get("total_min") if isinstance(a.get("eta"), dict) else None
        extra = ""
        if a.get("state") == "done" and took is not None and eta_min:
            extra = " eta %s min, took %.0f min" % (eta_min, took)
        print("agent %s %s %s state=%s%s" % (a.get("task") or "-", a.get("id") or "-", a.get("branch") or "-", a.get("state") or "-", extra))
    line = eta_summary(led)
    if line:
        print(line)
    stale = stale_agents(root, led)
    if stale:
        print("open agents whose task the project record shows as finished: %s; close each with agent-done "
              "or record a look with agent-check" % ", ".join("%s (%s)" % (r["task"], r["status"].capitalize()) for r in stale))
    open_q = [q for q in led["owner_questions"] if not q.get("answered_at")]
    print("owner questions open: %d; events: %d" % (len(open_q), len(led["events"])))
    return 0


# --- sanctioned recording of the smoke and the cleanup (DL-14, DL-18) --------------------

DEFAULT_SMOKE_WORKFLOW = "Production smoke"


def _run(argv, root, timeout=60):
    """(returncode, stdout) of a command, (127, '') when it cannot run. The seam the tests replace.
    A forge argv goes through forge."""
    args = forge.args_of(argv)
    kw = dict(cwd=str(root), text=True, encoding="utf-8", errors="replace", timeout=timeout)
    try:
        p = forge.run(args, **kw) if args is not None else subprocess.run(argv, capture_output=True, **kw)
        return p.returncode, p.stdout
    except (OSError, subprocess.SubprocessError):
        return 127, ""


def _forge_call(root, run, fn, *args, timeout=60):
    """A neutral forge operation, None on any failure. `run` is the seam (argv, root) -> (code, stdout): the real
    one runs the operation as it is, a test one answers the forge argv the operation builds."""
    if run is _REAL_RUN:
        ctx = forge.scoped(cwd=root, timeout=timeout)
    else:
        ctx = forge.scoped(runner=lambda a: run(forge.command(a), root))
    try:
        with ctx:
            return fn(*args)
    except (forge.ForgeError, OSError, subprocess.SubprocessError, ValueError):
        return None


_REAL_RUN = _run


def _rows_for_pr(led: dict, pr: int) -> list:
    rows = [t for t in led.get("trains", []) if t.get("pr") == pr]
    if not rows:
        raise LedgerError("no train row with pr=%d in the ledger" % pr)
    return rows


def _run_id(text: str) -> str:
    m = re.search(r"/runs/(\d+)", text) or re.fullmatch(r"\s*(\d+)\s*", text)
    if not m:
        raise LedgerError("--run must be a run id or a run URL, got %r" % text)
    return m.group(1)


def smoke_result(root, pr: int, cfg: dict, run_id=None, run=_run):
    """(state, run_info) for the production smoke of PR `pr`: state is pass, fail or None (missing or unfinished),
    with a plain message in run_info['message'] when None."""
    name = cfg.get("smoke_workflow") or DEFAULT_SMOKE_WORKFLOW
    if run_id:
        rid = _run_id(run_id)
        info = _forge_call(root, run, forge.run_brief, rid)
        if not info:
            return None, {"message": "gh could not read run %s" % rid}
    else:
        merge = (_forge_call(root, run, forge.pr_merge_info, pr) or {}).get("merge_sha")
        if not merge:
            return None, {"message": "gh found no merge commit for PR %d (is it merged, and is gh signed in?)" % pr}
        runs = _forge_call(root, run, forge.runs_of, merge, name, 20) or []
        if not runs:
            return None, {"message": "no '%s' run found on merge commit %s of PR %d yet" % (name, merge[:9], pr)}
        info = sorted(runs, key=lambda r: str(r.get("created_at")))[-1]
    ref = str(info.get("url") or info.get("id"))
    if info.get("status") != "completed":
        return None, {"message": "the '%s' run %s is not finished (%s)" % (name, ref, info.get("status"))}
    info["ref"] = ref
    return ("pass" if info.get("conclusion") == "success" else "fail"), info


def _cmd_smoke(root, args, run=_run) -> int:
    cfg = load_config(root)
    pr = args.pr
    _rows_for_pr(load(root), pr)
    if not delivery_config.smoke_required(cfg):
        print("DL-18 smoke is not applicable in this repository (smoke.required is false): %s" % delivery_config.smoke_reason(cfg))
        return 0
    state, info = smoke_result(root, pr, cfg, args.run, run)
    if state is None:
        print("delivery_ledger: smoke not recorded: %s" % info["message"], file=sys.stderr)
        return 1
    at = iso()

    def fn(led):
        for t in _rows_for_pr(led, pr):
            t["smoke"] = {"state": state, "at": at, "run": info["ref"]}
            if state == "pass":
                t["live_at"] = t.get("live_at") or at
                if t.get("state") in ("merged", "pushed", "ci", "green"):
                    t["state"] = "live"
            add_event(led, "smoke.%s" % state, "%s pr=%d run=%s" % (t["id"], pr, info["ref"]), "delivery_ledger")
    update(root, fn)
    print("smoke %s recorded for PR %d (run %s)" % (state, pr, info["ref"]))
    return 0 if state == "pass" else 1


def train_branches(train: dict) -> list:
    names = [train.get("branch")] + [c.get("branch") for c in train.get("cargo") or [] if isinstance(c, dict)]
    return sorted({n for n in names if isinstance(n, str) and n})


def leftovers(root, train: dict, run=_run) -> list:
    """What still exists of a train: remote branches and worktrees (as text), [] when it is all gone."""
    left = []
    branches = train_branches(train)
    for b in branches:
        code, out = run(["git", "ls-remote", "--heads", "origin", b], root)
        if code != 0:
            raise LedgerError("git ls-remote origin failed for %s; cannot verify the cleanup" % b)
        if out.strip():
            left.append("remote branch %s" % b)
    code, out = run(["git", "worktree", "list", "--porcelain"], root)
    if code != 0:
        raise LedgerError("git worktree list failed; cannot verify the cleanup")
    path = None
    for line in out.splitlines() + [""]:
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line.startswith("branch ") and line[len("branch "):].replace("refs/heads/", "", 1) in branches:
            left.append("worktree %s (branch %s)" % (path, line.split("refs/heads/", 1)[-1]))
    return left


def _cmd_cleaned(root, args, run=_run) -> int:
    rows = _rows_for_pr(load(root), args.pr)
    left = []
    for t in rows:
        left += [x for x in leftovers(root, t, run) if x not in left]
    if left:
        print("delivery_ledger: cleanup not recorded; still present for PR %d:\n  - %s" % (args.pr, "\n  - ".join(left)),
              file=sys.stderr)
        return 1
    at = iso()

    def fn(led):
        for t in _rows_for_pr(led, args.pr):
            set_train_state(t, "cleaned", at)
            t["cleaned_at"] = t.get("cleaned_at") or at
            add_event(led, "cleaned", "%s pr=%d" % (t["id"], args.pr), "delivery_ledger")
    update(root, fn)
    print("cleanup recorded for PR %d (%d train row%s)" % (args.pr, len(rows), "" if len(rows) == 1 else "s"))
    return 0


def _record_script(root):
    """DS277: the project record script, or None: the project's own copy first, then the docs plugin next to this one."""
    here = Path(__file__).resolve()
    for p in (Path(root) / "claude" / "plugins" / "docs" / "scripts" / "project_artifacts.py",
              Path(root) / "scripts" / "project_artifacts.py",
              here.parents[2] / "docs" / "scripts" / "project_artifacts.py"):
        if p.is_file():
            return p
    return None


def set_release_prs(root, cargo_tasks, pr, runner=None) -> list:
    """DS277 (DL-131): set `pr` on the release of each Running or Built cargo task whose release has none, with the
    record script's set-task-status. Best effort: a missing script or record, or any failure, changes nothing.
    Returns the release task IDs it set."""
    done = []
    try:
        script = _record_script(root)
        reg = None
        for rel in ("docs/project/registry.json", "docs/artifacts/registry.json"):
            try:
                reg = json.loads((Path(root) / rel).read_text(encoding="utf-8"))
                break
            except (OSError, ValueError):
                continue
        tasks = reg.get("tasks") if isinstance(reg, dict) else None
        if script is None or not isinstance(tasks, list):
            return done
        by_id = {str(t["id"]): t for t in tasks if isinstance(t, dict) and t.get("id")}

        def number(t):
            n = t.get("release")
            return n if isinstance(n, int) and not isinstance(n, bool) and n > 0 else None
        for tid in cargo_tasks:
            t = by_id.get(str(tid))
            if not t or t.get("status") not in ("Running", "Built"):
                continue
            cur, seen = t, set()
            while cur is not None and number(cur) is None and str(cur.get("id")) not in seen:
                seen.add(str(cur.get("id")))
                cur = by_id.get(str(cur.get("rides") or ""))
            if cur is None or number(cur) is None or cur.get("pr") or str(cur["id"]) in done:
                continue
            cmd = [sys.executable, str(script), "set-task-status", str(cur["id"]), str(cur.get("status")), "--pr", str(pr)]
            res = (runner or subprocess.run)(cmd, cwd=str(root), capture_output=True, text=True, timeout=60)
            if getattr(res, "returncode", 1) == 0:
                done.append(str(cur["id"]))
    except Exception:  # noqa: BLE001
        pass
    return done


def _cmd_link(root, args, run=_run) -> int:
    """DL90: set an open train's pr and ci.head_sha by hand, for a PR the hook did not record."""
    info = _forge_call(root, run, forge.pr_get, args.pr)
    info = info if isinstance(info, dict) else {}
    sha = args.sha or info.get("head_sha")
    if not sha:
        raise LedgerError("cannot read the head of PR %d; pass --sha" % args.pr)
    picked = {}

    def fn(led):
        open_rows = [t for t in led.get("trains", []) if t.get("state") not in ("merged", "live", "cleaned", "abandoned")]
        want = args.branch or info.get("head_ref")
        rows = [t for t in open_rows if want and t.get("branch") == want]
        if not rows and want:
            # DL163: no row has this branch yet: a new row with a free id, never another branch's row
            t = new_train(led, want, cfg=load_config(root))
            set_train_state(t, "ci")
            rows = [t]
        if not rows:
            rows = open_rows
        if len(rows) != 1:
            raise LedgerError("%s; pass --branch" % (
                "no open train matches PR %d" % args.pr if not rows else
                "more than one open train could take PR %d (%s)" % (args.pr, ", ".join(t["id"] for t in rows))))
        t = rows[0]
        t["pr"] = args.pr
        t.setdefault("ci", {})["head_sha"] = sha
        add_event(led, "train.link", "%s #%d %s" % (t["id"], args.pr, str(sha)[:7]), "delivery_ledger")
        cargo = [str(c.get("task")) for c in t.get("cargo") or [] if isinstance(c, dict) and c.get("task")]
        m = re.match(r"[A-Z]{2,5}\d+", str(t.get("branch") or ""))
        picked.update(id=t["id"], cargo=cargo or ([m.group(0)] if m else []))
    update(root, fn)
    print("linked train %s pr=%d sha=%s" % (picked["id"], args.pr, sha))
    for rid in set_release_prs(root, picked.get("cargo") or [], args.pr):   # DS277
        print("set pr %d on %s in the project record" % (args.pr, rid))
    return 0


# --- DL382: close stale trains -------------------------------------------------------------

AUTOCLOSE_MAX_GH = 5          # trains that need `gh` calls per run; the rest wait for the next run
AUTOCLOSE_CACHE_HOURS = 6     # a train found still live is not asked about again for this long
AUTOCLOSE_GONE_HOURS = 24     # a young train may not be pushed yet: branch-gone needs this age
_NOT_OPEN = ("cleaned", "abandoned", "closed")


def close_train(led: dict, train: dict, reason: str, by: str = "delivery_ledger", at: str | None = None) -> None:
    at = at or iso()
    train["state"], train["closed_at"], train["close_reason"] = "closed", at, reason
    add_event(led, "train.closed", "%s %s" % (train.get("id"), reason), by)


def train_updated(t: dict):
    """The newest stamp of a train row (the ledger keeps no `updated_at` per row)."""
    return _latest(t, ("created_at", "joined_at", "pushed_at", "green_at", "merged_at", "live_at", "cleaned_at",
                       "closed_at"))


def _autoclose_cache_path(root) -> Path:
    return Path(root) / ".delivery" / "state" / "dl382-autoclose.json"


def _read_cache(root) -> dict:
    try:
        data = json.loads(_autoclose_cache_path(root).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_cache(root, cache: dict) -> None:
    try:
        path = _autoclose_cache_path(root)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache), encoding="utf-8")
    except OSError:
        pass


def _stale_verdict(root, t: dict, run, now: datetime):
    """'merged-elsewhere', 'branch-gone', 'live' or None (unknown: gh or git failed, so change nothing).
    One `gh` call per train."""
    branch, pr = t.get("branch"), t.get("pr")
    if pr:
        rows = _forge_call(root, run, forge.pr_get, pr)
        if not isinstance(rows, dict):
            return None
        rows = [rows]
    else:
        rows = _forge_call(root, run, forge.prs_for_head, str(branch), "all")
        if not isinstance(rows, list):
            return None
    states = {str(r.get("state", "")).upper() for r in rows if isinstance(r, dict)}
    if "OPEN" in states:
        return "live"
    if "MERGED" in states:
        return "merged-elsewhere"
    if not valid_branch(branch):
        return None
    born = _latest(t, ("created_at", "pushed_at"))
    if born is None or (now - born).total_seconds() < AUTOCLOSE_GONE_HOURS * 3600:
        return "live"
    code, out = run(["git", "ls-remote", "--heads", "origin", str(branch)], root)
    if code != 0:
        return None
    return "live" if out.strip() else "branch-gone"


LOCAL_AGENT_ETA_MIN = 60


def _local_agent_over(a: dict, now) -> str | None:
    """DS267, DL-123: why a `running` local agent row is finished, or None while it may still work. No hook sees
    the end of a local agent, so: its worktree or its output file is gone, or the row is a day old
    (a forgotten row; an agent past its eta is still checked by DL-32). Never leaves a row running for ever."""
    for key, why in (("worktree", "worktree-gone"), ("log_path", "output-gone")):
        path = a.get(key)
        if isinstance(path, str) and path and not os.path.exists(path):
            return why
    started = parse_iso(a.get("started"))
    if started and (now - started).total_seconds() > 24 * 3600:
        return "day-old"
    return None


def close_local_agents(root, now: datetime | None = None) -> list:
    """DS267, DL-123: mark finished local agent rows `done`. Returns [(task, id, reason)]. Never raises."""
    try:
        now = now or utcnow()
        todo = [(a.get("id"), a.get("task")) for a in load(root).get("agents", [])
                if isinstance(a, dict) and a.get("where") == "local" and a.get("state") == "running"
                and _local_agent_over(a, now)]
        if not todo:
            return []
        done = []

        def fn(led):
            for a in led["agents"]:
                if a.get("where") == "local" and a.get("state") == "running" and (a.get("id"), a.get("task")) in todo:
                    why = _local_agent_over(a, now)
                    if why:
                        a["state"] = "done"
                        a["last_activity"] = iso(now)
                        add_event(led, "agent.done", str(a.get("task") or a.get("id") or ""), "close_local_agents", iso(now))
                        done.append((a.get("task"), a.get("id"), why))
        update(root, fn)
        return done
    except Exception:  # noqa: BLE001 - fail safe: no change
        return []


def autoclose(root, run=_run, now: datetime | None = None) -> list:
    """DL382: close open trains whose PR merged elsewhere or whose branch is gone with no open PR. Returns
    [(train id, reason)]. Never raises; a failing gh or git changes nothing."""
    try:
        now = now or utcnow()
        led = load(root)
        cache = _read_cache(root)
        todo, calls = [], 0
        for t in led.get("trains", []):
            if t.get("state") in _NOT_OPEN or t.get("merged_at") or t.get("cleaned_at"):
                continue
            if not (t.get("pr") or valid_branch(t.get("branch"))):
                continue
            key = "%s|%s|%s" % (t.get("id"), t.get("pr"), t.get("branch"))
            seen = parse_iso((cache.get(key) or {}).get("at"))
            if seen and (now - seen).total_seconds() < AUTOCLOSE_CACHE_HOURS * 3600:
                continue
            if calls >= AUTOCLOSE_MAX_GH:
                break
            calls += 1
            verdict = _stale_verdict(root, t, run, now)
            if verdict in ("merged-elsewhere", "branch-gone"):
                todo.append((t["id"], verdict))
            elif verdict == "live":
                cache[key] = {"at": iso(now)}
        _write_cache(root, cache)
        if not todo:
            return []
        done = []

        def fn(led):
            for tid, reason in todo:
                t = next((x for x in led["trains"] if x.get("id") == tid), None)
                if t is not None and t.get("state") not in _NOT_OPEN:
                    close_train(led, t, reason)
                    done.append((tid, reason))
        update(root, fn)
        return done
    except Exception:  # noqa: BLE001 - fail safe: no change
        return []


def _cmd_close(root, args) -> int:
    reason = (args.reason or "").strip()
    if not reason:
        raise LedgerError("close needs --reason TEXT")
    out = {}

    def fn(led):
        t = find_train(led, args.train_id)
        if t is None:
            raise LedgerError("no train %s in the ledger" % args.train_id)
        if t.get("state") in _NOT_OPEN:
            out["already"] = t["state"]
            return
        close_train(led, t, reason)
    update(root, fn)
    print("train %s already %s" % (args.train_id, out["already"]) if out else "closed train %s (%s)" % (args.train_id, reason))
    return 0


def _cmd_close_stale(root, args) -> int:
    reason = (args.reason or "").strip()
    if not reason:
        raise LedgerError("close-stale needs --reason TEXT")
    day = datetime.strptime(args.before, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    hit = []

    def stale(led):
        return [t for t in led.get("trains", []) if t.get("state") not in _NOT_OPEN
                and (train_updated(t) is not None and train_updated(t) < day)]

    def fn(led):
        for t in stale(led):
            hit.append(t["id"])
            if not args.dry_run:
                close_train(led, t, reason)
    if args.dry_run:
        fn(load(root))
    else:
        update(root, fn)
    verb = "would close" if args.dry_run else "closed"
    for tid in hit:
        print("%s train %s" % (verb, tid))
    print("%s %d train%s last updated before %s" % (verb, len(hit), "" if len(hit) == 1 else "s", args.before))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--root", help="repository root (default: nearest folder with .delivery/ or .git)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--branch", required=True)
    p.add_argument("--release-no", type=int)
    p.add_argument("--cargo", action="append", metavar="TASK[:BRANCH[:PR]]")
    p.add_argument("--phase", action="append", metavar="NAME=MINUTES")
    p = sub.add_parser("hold")
    p.add_argument("--train", required=True)
    p.add_argument("--reason")
    p.add_argument("--by", default="owner", choices=("owner", "rule"))
    p.add_argument("--until")
    p.add_argument("--release", action="store_true")
    p = sub.add_parser("measure")
    p.add_argument("--train", required=True)
    p.add_argument("--state", required=True, choices=("none", "clean", "regressions"))
    p.add_argument("--report")
    p = sub.add_parser("smoke")
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--run", help="a run id or URL (default: the newest smoke run on the PR's merge commit)")
    p = sub.add_parser("link")
    p.add_argument("--pr", required=True, type=int)
    p.add_argument("--sha")
    p.add_argument("--branch")
    p = sub.add_parser("cleaned")
    p.add_argument("--pr", required=True, type=int)
    p = sub.add_parser("close")
    p.add_argument("train_id")
    p.add_argument("--reason", required=True)
    p = sub.add_parser("close-stale")
    p.add_argument("--before", required=True, metavar="YYYY-MM-DD")
    p.add_argument("--reason", required=True)
    p.add_argument("--dry-run", action="store_true")
    p = sub.add_parser("agent-eta")
    p.add_argument("agent", help="the agent id (routine or run session) or task of an open agent")
    for k in ("setup", "work", "checks"):
        p.add_argument("--" + k, required=True, type=float, metavar="MIN")
    p.add_argument("--basis")
    p.add_argument("--owns", help="the brief's owns: line; warns when another live agent owns the same paths")
    p.add_argument("--brief", help="a brief file; its delivery block's owns: line is used")
    p = sub.add_parser("agent-done")
    p.add_argument("agent", help="the agent id or task of an open agent")
    p.add_argument("--by", default="session", choices=("session",))
    p.add_argument("--result", required=True, choices=("ready", "not-ready", "failed"))
    p = sub.add_parser("agent-check")
    p.add_argument("agent", help="the agent id or task of an open agent")
    p.add_argument("--note", help="a short note stored on the agent row")
    p.add_argument("--reopen", metavar="TRIGGER", help="reopen a closed agent row (the trigger id or task); logs a reopen event")
    p.add_argument("--last-event-at", help="the run's last_event_at from RemoteTrigger list_runs (the fallback time)")
    p.add_argument("--stalled", action="store_true", help="DL564: this check does not clear a stall, even with a note")
    p = sub.add_parser("show")
    p.add_argument("--json", action="store_true")
    for sp in sub.choices.values():  # --root also works after the subcommand
        sp.add_argument("--root", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    root = Path(args.root) if args.root else find_root()
    if root is None:
        print("delivery_ledger: no repository root found", file=sys.stderr)
        return 2
    try:
        return {"plan": _cmd_plan, "hold": _cmd_hold, "measure": _cmd_measure, "show": _cmd_show,
                "agent-eta": _cmd_agent_eta, "agent-done": _cmd_agent_done, "agent-check": _cmd_agent_check, "smoke": _cmd_smoke, "cleaned": _cmd_cleaned, "link": _cmd_link,
                "close": _cmd_close, "close-stale": _cmd_close_stale}[args.cmd](root, args)
    except LedgerError as exc:
        print("delivery_ledger: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
