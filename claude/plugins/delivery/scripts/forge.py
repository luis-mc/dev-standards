#!/usr/bin/env python3
"""The forge: the one place that starts the pull request host's command line (DS349).

Every delivery script that talks to the pull request host (pull requests, CI runs, the
REST API) goes through this module. Today the host is GitHub and the program is `gh`.
A later host can sit behind the same functions.

Two copies of this file exist and must stay equal (tests/test_forge.py checks it):
claude/plugins/delivery/scripts/forge.py runs from the plugin, and
claude/plugins/delivery/templates/shared/scripts/delivery/forge.py is copied into projects.

Configuration: one environment variable, DELIVERY_FORGE_BIN, names the program to start
(default `gh`). It is read on every call, so tests can set it. Nothing else is read.

Interface (arguments never include the program name):
  program()            the program name from DELIVERY_FORGE_BIN, else `gh`
  which()              the program's full path, or None when it is not installed
  available()          True when which() finds the program
  command(args)        the full argv: [program, *args]
  args_of(argv)        the arguments of a full argv that starts the program, else None
                       (lets a generic runner send forge commands through run())
  run(args, ...)       start the program; returns subprocess.CompletedProcess
                       (returncode, stdout, stderr). No new behaviour: it passes the caller's
                       options to subprocess.run unchanged.
  json(args, ...)      run(args) and parse stdout as JSON; ForgeError when it fails
  api_get_args(path, **query)  the arguments of a GET on the REST API with JSON accept

Python 3.9+, standard library only.
"""
from __future__ import annotations

import json as _json
import os
import shutil
import subprocess

BIN_ENV = "DELIVERY_FORGE_BIN"
DEFAULT_BIN = "gh"


class ForgeError(RuntimeError):
    """The program failed or gave output that is not JSON."""

    def __init__(self, message, returncode=None, stdout="", stderr=""):
        super().__init__(message)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def program():
    """The program to start: DELIVERY_FORGE_BIN, else `gh`."""
    return os.environ.get(BIN_ENV) or DEFAULT_BIN


def which():
    """The full path of the program, or None when it is not on PATH."""
    return shutil.which(program())


def available():
    """True when the program is on PATH."""
    return which() is not None


def command(args, *, prog=None, resolve=False):
    """The full argv for `args`.

    prog: a program (str) or a command prefix (list) to start instead of program(); a caller
    passes it only to keep an older seam of its own. resolve: use the full path from which()
    when it finds one (prog wins over resolve).
    """
    if prog is not None:
        head = list(prog) if isinstance(prog, (list, tuple)) else [prog]
    elif resolve:
        head = [which() or program()]
    else:
        head = [program()]
    return head + list(args)


def args_of(argv):
    """The arguments of `argv` when it starts the program (argv[0] == program()), else None."""
    argv = list(argv)
    if argv and argv[0] == program():
        return argv[1:]
    return None


def run(args, *, timeout=None, check=False, capture=True, prog=None, resolve=False, **options):
    """Start the program with `args`; returns subprocess.CompletedProcess.

    capture: capture stdout and stderr. timeout and check: as subprocess.run. Every other
    keyword (cwd, env, text, encoding, errors, input, stdin, creationflags) goes to
    subprocess.run unchanged. Errors (OSError, TimeoutExpired, CalledProcessError) are the
    caller's to handle, as before.
    """
    kw = {}
    if capture:
        kw["capture_output"] = True
    kw.update(options)
    if timeout is not None:
        kw["timeout"] = timeout
    if check:
        kw["check"] = True
    return subprocess.run(command(args, prog=prog, resolve=resolve), **kw)


def json(args, *, timeout=None, **options):
    """run(args) and parse stdout as JSON (empty output is None). ForgeError on a non-zero
    exit or output that is not JSON; OSError and TimeoutExpired pass through."""
    options.setdefault("text", True)
    p = run(args, timeout=timeout, **options)
    if p.returncode != 0:
        raise ForgeError("%s failed (%s): %s" % (" ".join(command(args[:2])), p.returncode,
                                                 (p.stderr or p.stdout or "").strip()[:300]),
                         p.returncode, p.stdout, p.stderr)
    try:
        return _json.loads(p.stdout or "null")
    except ValueError as exc:
        raise ForgeError("%s returned invalid JSON: %s" % (" ".join(command(args[:2])), exc),
                         p.returncode, p.stdout, p.stderr) from exc


def api_get_args(path, **query):
    """Arguments of a REST GET on `path` with the JSON accept header. Query parameters go as
    `-f key=value` fields, so no argument carries a shell metacharacter such as `&`."""
    args = ["api", "--method", "GET", "-H", "Accept: application/vnd.github+json", path]
    for key, value in query.items():
        args += ["-f", "%s=%s" % (key, value)]
    return args
