#!/usr/bin/env python3
"""Fail when a shipped hook script can open a network connection other than through `gh`.

Hooks run with the user's rights on every tool call. So a hook script, and every module of its own
plugin that it imports, may not:
  - import a network module (socket, ssl, urllib.request, http.client, requests, httpx, ftplib, smtplib, ...);
  - run a network program (curl, wget, ssh, scp, nc, ...) or a git command that talks to a remote
    (fetch, pull, push, clone, ls-remote, remote update);
  - call a network function such as urlopen or create_connection.
`gh` is the one allowed way out: the user signed it in, and it carries the user's own token.
The hook scripts are the ones named in each plugin's hooks/hooks.json. The check reads the source (ast);
it runs no hook. A line that ends with `# network-ok: <reason>` is skipped, and is listed in the output.

Findings that existed when this check was added are listed in tools/hook-network-baseline.json, each with a
reason. The check fails on a finding that is not listed, and on a listed one that no longer occurs, so the
list only shrinks. Standard library only.

Usage: python tools/hook_network_check.py [PLUGINS_DIR] [--baseline FILE]
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

NET_MODULES = {
    "socket", "ssl", "socketserver", "http.client", "http.server", "urllib.request", "urllib3", "ftplib", "smtplib",
    "poplib", "imaplib", "telnetlib", "xmlrpc.client", "asyncio.streams", "websocket", "websockets", "requests",
    "httpx", "aiohttp", "paramiko", "pycurl", "grpc", "boto3", "botocore",
}
NET_PROGRAMS = {"curl", "wget", "ssh", "scp", "sftp", "nc", "ncat", "netcat", "telnet", "ftp", "rsync", "socat",
                "Invoke-WebRequest", "Invoke-RestMethod", "iwr", "irm"}
GIT_REMOTE = {"fetch", "pull", "push", "clone", "ls-remote", "remote update", "submodule update"}
NET_CALLS = {"urlopen", "create_connection", "getaddrinfo", "gethostbyname", "open_connection", "urlretrieve"}
SCRIPT_REF = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\.py)|\$CLAUDE_PLUGIN_ROOT/([\w./-]+\.py)")
OK_MARK = re.compile(r"#\s*network-ok:\s*\S")


def _commands(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "command" and isinstance(v, str):
                yield v
            else:
                yield from _commands(v)
    elif isinstance(node, list):
        for v in node:
            yield from _commands(v)


def hook_scripts(plugin: Path) -> list[Path]:
    path = plugin / "hooks" / "hooks.json"
    if not path.is_file():
        return []
    found = set()
    for cmd in _commands(json.loads(path.read_text(encoding="utf-8"))):
        for m in SCRIPT_REF.finditer(cmd):
            found.add(plugin / (m.group(1) or m.group(2)))
    return sorted(found)


def _imports(tree: ast.AST) -> list[tuple[str, int]]:
    out = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out += [(a.name, n.lineno) for a in n.names]
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            out.append((n.module, n.lineno))
            out += [("%s.%s" % (n.module, a.name), n.lineno) for a in n.names]
    return out


def _strings(node: ast.AST) -> list[str]:
    """The string constants of a list, tuple or f-string-free call argument, in order."""
    if isinstance(node, (ast.List, ast.Tuple)):
        return [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    return []


def _program_hits(words: list[str]) -> str | None:
    """A network program in an argv-like list of words, or None."""
    if not words:
        return None
    first = Path(words[0].replace("\\", "/")).name
    first = first[:-4] if first.lower().endswith(".exe") else first
    if first in NET_PROGRAMS:
        return first
    if first == "git":
        rest, skip = [], False
        for w in words[1:]:
            if skip:
                skip = False
            elif w in ("-C", "-c", "--git-dir", "--work-tree", "--namespace"):
                skip = True  # the next word is the option's value
            elif not w.startswith("-"):
                rest.append(w)
        sub = " ".join(rest[:2])
        if rest and (rest[0] in GIT_REMOTE or sub in GIT_REMOTE):
            return "git " + rest[0]
    return None


def scan_source(src: str, rel: str) -> tuple[list[str], list[str], set[str]]:
    """(problems, allowed notes, local module names imported) for one file."""
    tree = ast.parse(src)
    lines = src.splitlines()
    problems, allowed, local = [], [], set()

    def report(lineno: int, what: str):
        line = lines[lineno - 1] if 0 < lineno <= len(lines) else ""
        (allowed if OK_MARK.search(line) else problems).append("%s:%d: %s" % (rel, lineno, what))

    for mod, lineno in _imports(tree):
        head = mod.split(".")[0]
        local.add(head)
        if mod in NET_MODULES or head in NET_MODULES:
            report(lineno, "imports network module %s" % mod)
    for n in ast.walk(tree):
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
            if name in NET_CALLS:
                report(n.lineno, "calls %s" % name)
            if name in ("run", "Popen", "call", "check_call", "check_output", "system", "popen", "create_subprocess_exec") and n.args:
                hit = _program_hits(_strings(n.args[0]))
                if hit:
                    report(n.lineno, "runs network program %s" % hit)
                # shell string: "curl ..." or "git push ..."
                if isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str):
                    hit = _program_hits(n.args[0].value.split())
                    if hit:
                        report(n.lineno, "runs network program %s" % hit)
        # a helper that takes the argv as a list literal, such as git_out(["git", "fetch"])
        if isinstance(n, (ast.List, ast.Tuple)):
            words = _strings(n)
            if len(words) == len(n.elts) and len(words) >= 2 and words[0] in ("git",):
                hit = _program_hits(words)
                if hit:
                    report(n.lineno, "runs network program %s" % hit)
    return problems, allowed, local


def scan_plugin(plugin: Path) -> tuple[list[str], list[str]]:
    """Scan every hook script of a plugin and the sibling modules it imports."""
    problems, allowed, seen = [], [], set()
    todo = list(hook_scripts(plugin))
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        rel = "%s/%s" % (plugin.name, path.relative_to(plugin).as_posix())
        try:
            src = path.read_text(encoding="utf-8")
            p, a, local = scan_source(src, rel)
        except FileNotFoundError:
            problems.append("%s: hook script is missing" % rel)
            continue
        except (OSError, SyntaxError, UnicodeDecodeError) as e:
            problems.append("%s: cannot read (%s)" % (rel, e))
            continue
        problems += p
        allowed += a
        for name in local:
            sib = path.parent / (name + ".py")
            if sib.is_file():
                todo.append(sib)
    return sorted(problems), sorted(allowed)


def split_problem(line: str) -> tuple[str, str]:
    """('plugin/path.py', 'what') of 'plugin/path.py:LINE: what'. Line numbers are left out so an edit elsewhere keeps the match."""
    m = re.match(r"^(.*?):\d+: (.*)$", line)
    return (m.group(1), m.group(2)) if m else ("", line)


def apply_baseline(problems: list[str], baseline: list[dict]) -> tuple[list[str], list[str]]:
    """(new problems, stale baseline entries as text)."""
    listed = {(e["file"], e["what"]) for e in baseline}
    new = [p for p in problems if split_problem(p) not in listed]
    seen = {split_problem(p) for p in problems}
    stale = ["%s: %s" % k for k in sorted(listed - seen)]
    return new, stale


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    baseline_path = Path(__file__).resolve().parent / "hook-network-baseline.json"
    if "--baseline" in args:
        i = args.index("--baseline")
        baseline_path = Path(args[i + 1])
        del args[i:i + 2]
    root = Path(args[0]) if args else Path("claude/plugins")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))["allow"] if baseline_path.is_file() else []
    every: list[str] = []
    for plugin in sorted(p for p in root.iterdir() if p.is_dir()):
        problems, allowed = scan_plugin(plugin)
        every += problems
        if hook_scripts(plugin):
            print("scanned %s: %d hook script(s)" % (plugin.name, len(hook_scripts(plugin))))
        for line in allowed:
            print("       allowed in source: " + line)
    new, stale = apply_baseline(every, baseline)
    for line in new:
        print("FAIL " + line)
    for line in stale:
        print("FAIL baseline entry no longer occurs, remove it: " + line)
    print("hook network check: %d finding(s), %d in the baseline, %d new, %d stale"
          % (len(every), len(every) - len(new), len(new), len(stale)))
    return 1 if new or stale else 0


if __name__ == "__main__":
    sys.exit(main())
