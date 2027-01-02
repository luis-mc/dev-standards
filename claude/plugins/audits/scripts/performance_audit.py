#!/usr/bin/env python3
"""Performance audit collector (DL608). Step 1 (collect), the scope for step 3 (discover)
and the two writes of steps 4 and 5 (ratchet, baseline). Same design as security_audit.py.

    python3 performance_audit.py [scan] [--root DIR] [--no-scanners] [--discover] [--limit N]
                                 [--max-files N] [--json FILE|-] [--timeout S]
    python3 performance_audit.py baseline --id ID[,ID] --status confirmed|dismissed --reason TEXT --yes
    python3 performance_audit.py add-rule --id proj-NAME --re REGEX --sev P2 --msg TEXT
                                 --file PATH --sample LINE [--ext js,ts] --yes

It measures nothing. It reads code and finds places where a cost is likely: a round trip per
loop item, a query with no limit, a pool or call with no bound, a retry with no cap, a foreign
key with no index, a heavy asset. Each hit says where to measure. No finding states a gain.

It runs ruff (PERF, ASYNC and S113 rules) when it is installed and the project has Python. It
installs nothing and opens no connection. Writes: `baseline` and `add-rule` write
.audit/performance-baseline.json and .audit/performance-rules.json, and only with --yes.
`scan` writes only the --json file (default: one file in the temp folder).
Python 3.11+, standard library only.
"""
from __future__ import annotations

import bisect
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import audit_common as ac  # noqa: E402

AUDIT = "performance"
RULES_FILE = HERE.parent / "rules" / "performance.json"
LIMIT = 40
JS_EXT = {"js", "jsx", "ts", "tsx", "mjs", "cjs"}
BRACE_EXT = JS_EXT | {"go", "java", "kt", "cs", "rs", "php", "scala"}
ONE_OFF = re.compile(r"(?i)(?:^|/)(?:migrations?|seeds?|scripts?|fixtures?|bin|cli|tools?|examples?|docs?|benchmarks?)(?:/|$)")
HANDLER_PATH = re.compile(r"(?i)(?:^|/)(?:routes?|handlers?|controllers?|api|middleware|server|pages/api|app/api)(?:/|\.)")
NOT_HANDLER = re.compile(r"(?i)(?:^|/)(?:scripts?|bin|cli|tools?|config|migrations?|seeds?|setup|build)(?:/|\.)|\.config\.\w+$")

NOT_CHECKED = [
    "nothing is measured: no timing, no query plan, no bundle size from a build, no Lighthouse or Web Vitals run",
    "a query in a loop is found only in the same function (a helper that queries, called in a loop, is not); `while` loops are not judged (cursor paging is normal)",
    "missing indexes: only foreign keys are checked (Prisma, SQL, Drizzle, SQLAlchemy). Columns in where, order by and join are for the model pass",
    "how big a loop or a table is, what the traffic is, and whether a round trip is on a hot path",
    "ORM lazy loading, serverless cold starts and a connection opened per invocation, keep-alive of HTTP clients, streaming and hydration",
    "a cache or compression set outside this repository (a CDN, a proxy): the project signals below only say none was found in the files read",
]

# ---------- scanners ----------

RUFF_SEV = {"ASYNC": "P2", "S113": "P2", "PERF203": "P3"}


def parse_ruff(out, root):
    data = ac.jloads(out)
    if not isinstance(data, list):
        raise ValueError("expected a list")
    res = []
    for d in data:
        code = str(d.get("code", ""))
        f = str(d.get("filename", "")).replace("\\", "/")
        f = f[len(str(root)) + 1:] if f.startswith(str(root) + "/") else f
        line = int((d.get("location") or {}).get("row") or 0)
        lines = (ac.read_text(root, f) or "").splitlines()
        raw = lines[line - 1] if 0 < line <= len(lines) else code
        sev = next((v for k, v in RUFF_SEV.items() if code.startswith(k)), "P3")
        res.append(ac.make_finding("ruff-" + code, "ruff", sev, f, ac.snippet_of(raw),
                                   ac.norm(str(d.get("message", "")))[:100], "measure: a profile of the code path", line))
    return res


def _has_python(files):
    def applies(root):
        return None if any(f.endswith(".py") for f in files) else "no Python files"
    return applies


def build_scanners(files):
    return [ac.Scanner("ruff", "ruff", _has_python(files),
                       lambda r: ["ruff", "check", "--isolated", "--no-cache", "--select", "PERF,ASYNC,S113",
                                  "--output-format", "json", "--exit-zero", "."], parse_ruff, "")]


# ---------- stack and scope ----------

STACK_HINTS = {
    "package.json": ["pg", "mysql2", "prisma", "drizzle-orm", "express", "fastify", "next", "react", "vue", "axios", "ioredis",
                     "redis", "mongoose", "sequelize", "typeorm", "knex", "@nestjs/core", "styled-components"],
    "pyproject.toml": ["django", "flask", "fastapi", "sqlalchemy", "celery", "psycopg2", "requests", "httpx", "redis"],
    "requirements.txt": ["django", "flask", "fastapi", "sqlalchemy", "celery", "psycopg2", "requests", "httpx", "redis"],
    "go.mod": ["gin-gonic", "echo", "gorm", "chi", "pgx", "sqlx"],
    "Cargo.toml": ["axum", "actix-web", "sqlx", "diesel"],
}
_P = re.compile
SCOPE_EXT = {"js", "jsx", "ts", "tsx", "mjs", "cjs", "py", "go", "java", "kt", "cs", "rb", "php", "rs", "sql", "prisma", "html", "vue", "svelte"}
DISCOVER_PROFILE = [
    ("route", _P(r"(?i)(?:^|/)(?:routes?|controllers?|handlers?|api|endpoints?|views|pages/api|app/api)(?:/|\.)"),
     _P(r"(?:\b(?:app|router|server)\.(?:get|post|put|patch|delete|use|all)\(|@(?:app|router|bp)\.route|@(?:Get|Post|Put|Delete|Patch|Request)Mapping|\[Http(?:Get|Post|Put|Delete|Patch)|\bhttp\.HandleFunc)"), 3),
    ("data", _P(r"(?i)(?:^|/)(?:repositor(?:y|ies)|dao|models?|db|data|store|queries|migrations?)(?:/|\.)|\.sql$|\.prisma$|schema\.\w+$"),
     _P(r"(?i)\b(?:db\.(?:select|insert|update|delete|query)|\.findMany\(|\.findUnique\(|session\.query\(|objects\.(?:filter|get|all)\(|sqlx::query|SELECT\s.+\sFROM)"), 3),
    ("pool-config", _P(r"(?i)(?:^|/)[\w.-]*(?:pool|database|redis|cache|queue|worker|server)[\w.-]*\.\w+$"),
     _P(r"\b(?:new\s+(?:pg\.)?Pool\(|createPool\(|create_engine\(|sql\.Open\(|new\s+Redis\()"), 2),
    ("client", _P(r"(?i)(?:^|/)(?:pages|app|components|views)/"), _P(r"\b(?:useEffect|fetch\(|axios\.|useQuery)\b"), 1),
]

# ---------- block finder: what is inside a loop or a call ----------

_KEYWORD = re.compile(r"\b(?:for|foreach|while|loop)\b")
_METHOD = re.compile(r"\.(?:map|forEach|flatMap|reduce|filter|some|every)\s*\(")
_INFINITE = re.compile(r"\bwhile\s*\(\s*true\s*\)|\bwhile\s+(?:true|True)\b|\bfor\s*\(\s*;\s*;\s*\)|^\s*for\s*\{|\bloop\s*\{")
_TXN = re.compile(r"(?:\$transaction|\.transaction|\.begin|\bBeginTx|\.beginTransaction)\s*\(")
_FIXED_LIST = re.compile(r"\[\s*['\"\d]|\brange\(\s*\d+\s*\)")
_PY_LOOP = re.compile(r"^(\s*)(?:async\s+)?(for|while)\b.*:\s*$")
_PY_TXN = re.compile(r"^(\s*)(?:async\s+)?with\s+.*(?:atomic|\.begin|transaction)\b.*:\s*$")
_PY_COMP = re.compile(r"\[[^\]]*\bfor\s+\w+\s+in\b")

DB_CALL = {
    "js": re.compile(r"\bprisma\.\w+\.\w+\(|\b(?:db|knex|sequelize|pool|conn|connection|trx|tx|em|manager|redis|collection|client|\w*[Rr]epo(?:sitory)?)\."
                     r"\$?(?:query|queryRaw|execute|raw|select|insert|update|delete|find\w*|count|aggregate|create\w*|upsert|save|remove|destroy|hget|hgetall|hset|mget|get|set|exec)\("),
    "py": re.compile(r"\b(?:cursor|cur|conn|connection|session|db|database|engine|redis|collection|tx)\.(?:execute|executemany|query|scalar|scalars|get|filter|first|all|fetchone|fetchall|fetchmany|find|find_one|insert_one|update_one|delete_one|hget|hgetall)\("
                     r"|\.objects\.(?:get|filter|all|create|exclude|update|delete|first|count|exists|get_or_create)\(|\bsession\.query\("),
    "go": re.compile(r"\b(?:db|tx|conn|pool|repo|store|rdb|redisClient)\.(?:Query|QueryRow|Exec|QueryContext|QueryRowContext|ExecContext|Get|GetContext|Select|SelectContext|First|Find|Take|Create|Save|Delete|Updates?|Count|Scan|Raw|HGet|HSet)\("),
    "jvm": re.compile(r"\b\w*(?:[Rr]epository|[Rr]epo|[Dd]ao|[Mm]apper)\.\w+\(|\bjdbcTemplate\.\w+\(|\bentityManager\.(?:find|createQuery|persist|merge)\(|\.(?:executeQuery|executeUpdate)\(|\b\w*[cC]ontext\.\w+\.(?:ToList|First|FirstOrDefault|Single|SingleOrDefault|Find|Where|Count|Any)\w*\("),
}
HTTP_CALL = {
    "js": re.compile(r"\b(?:fetch|got|ky)\s*\(|\baxios(?:\.\w+)?\s*\(|\b(?:http|https)\.(?:get|request|post)\("),
    "py": re.compile(r"\b(?:requests|httpx|aiohttp)\.(?:get|post|put|patch|delete|head|request)\(|\burlopen\("),
    "go": re.compile(r"\bhttp\.(?:Get|Post|Head)\(|\bclient\.(?:Do|Get|Post)\("),
    "jvm": re.compile(r"\b(?:httpClient|_httpClient|restTemplate|webClient)\.\w+\("),
}
SLEEP = re.compile(r"(?i)\bsleep\s*\(|\bsetTimeout\s*\(|\bThread\.Sleep|\bTask\.Delay|\btime\.Sleep|\bdelay\s*\(|\bawait\s+new\s+Promise")
RETRY_WORD = re.compile(r"(?i)retr(?:y|ies)|attempt|backoff")
BOUND = re.compile(r"(?i)\b\w*(?:attempt|retr(?:y|ies)|tries|count|max|limit|deadline|elapsed)\w*\s*(?:[<>]=?|==|!=)"
                   r"|(?:[<>]=?|==)\s*\w*(?:attempt|retr(?:y|ies)|tries|max|limit)\w*|ctx\.Done\(\)|context\.WithTimeout|AbortSignal")
BACKOFF = re.compile(r"(?i)backoff|jitter|\*\s*=|\*\*|\bpow\(|exponential|\bMath\.pow|<<\s*=")


def family(ext):
    if ext in JS_EXT:
        return "js"
    if ext == "py":
        return "py"
    if ext == "go":
        return "go"
    if ext in ("java", "kt", "cs", "scala"):
        return "jvm"
    return ""


def mask(line, ext):
    """Blank string contents and the trailing comment, same length. One line at a time."""
    out, i, q = [], 0, None
    hash_comment = ext in ("py", "rb", "php")
    n = len(line)
    while i < n:
        c = line[i]
        if q:
            if c == "\\" and i + 1 < n:
                out.append("  ")
                i += 2
                continue
            if c == q:
                q = None
                out.append(c)
            else:
                out.append(" ")
        elif c in "'\"`" and not (c == "'" and ext in ("rs",)):
            q = c
            out.append(c)
        elif (c == "/" and line[i:i + 2] == "//") or (hash_comment and c == "#"):
            out.append(" " * (n - i))
            break
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _match_close(text, i, pairs="(){}[]"):
    """Index of the bracket that closes text[i], or -1."""
    depth = 0
    for j in range(i, len(text)):
        ch = text[j]
        if ch in "({[":
            depth += 1
        elif ch in ")}]":
            depth -= 1
            if depth == 0:
                return j
    return -1


class Source:
    """A file as masked text with line lookup."""

    def __init__(self, text, ext):
        self.raw = text.splitlines()
        self.masked = [mask(l[:ac.MAX_LINE], ext) for l in self.raw]
        self.text = "\n".join(self.masked)
        self.rawtext = "\n".join(l[:ac.MAX_LINE] for l in self.raw)  # same offsets as text
        self.starts, pos = [], 0
        for l in self.masked:
            self.starts.append(pos)
            pos += len(l) + 1

    def line_of(self, pos):
        return bisect.bisect_right(self.starts, pos) - 1


def brace_blocks(src, header_rx, array_method):
    """(header line index, header text, body start, body end) for each header match.
    array_method: the parenthesised group after the match is the body. Else the header is the
    keyword, an optional (...) group, then a {...} block, or one statement."""
    t = src.text
    for m in header_rx.finditer(t):
        if array_method:
            i = t.find("(", m.start())
            j = _match_close(t, i)
            if j < 0:
                continue
            yield src.line_of(m.start()), t[m.start():i], i + 1, j
            continue
        i = m.end()
        while i < len(t) and t[i] in " \t":
            i += 1
        head_end = i
        if i < len(t) and t[i] == "(":
            j = _match_close(t, i)
            if j < 0:
                continue
            head_end = j + 1
            i = head_end
        eol = t.find("\n", i)
        eol = len(t) if eol < 0 else eol
        j = i
        while j < len(t) and t[j] in " \t\n":
            j += 1
        if j < len(t) and t[j] == "{":
            k = j
        elif head_end == m.end():  # no (...) group (Go, Rust): the block opens on this line
            k = t.find("{", i, eol + 1)
        else:
            k = -1
        if k >= 0:
            j = _match_close(t, k)
            if j < 0:
                continue
            yield src.line_of(m.start()), t[m.start():k], k + 1, j
        else:
            yield src.line_of(m.start()), t[m.start():head_end], head_end, eol


def py_blocks(src, header_rx):
    """(header line index, header text, first body line index, last body line index) by indentation."""
    lines = src.masked
    for idx, l in enumerate(lines):
        m = header_rx.match(l)
        if not m:
            continue
        ind = len(m.group(1).expandtabs())
        end = idx
        for k in range(idx + 1, len(lines)):
            s = lines[k]
            if not s.strip():
                continue
            if len(s) - len(s.lstrip()) <= ind:
                break
            end = k
        if end > idx:
            yield idx, l, idx + 1, end


def detect_blocks(rel, text, found):
    """n-plus-one, db-polling, retry loops, io-in-transaction, sequential-awaits for one file."""
    ext = rel.rsplit(".", 1)[-1].lower()
    fam = family(ext)
    if not fam:
        return
    src = Source(text, ext)
    db, http = DB_CALL[fam], HTTP_CALL[fam]
    seen = set()

    def add(rule, sev, idx, msg, ref, n=1):
        raw = src.raw[idx] if 0 <= idx < len(src.raw) else ""
        f = ac.make_finding(rule, "rule", sev, rel, ac.snippet_of(raw), msg, ref, idx + 1)
        f["n"] = n
        found.append(f)

    blocks = []  # (kind, header text, header idx, lo, hi) where lo..hi are char offsets or line indexes
    if ext == "py":
        for idx, head, a, b in py_blocks(src, _PY_LOOP):
            blocks.append(("loop", head, idx, a, b, "lines"))
        for idx, head, a, b in py_blocks(src, _PY_TXN):
            blocks.append(("txn", head, idx, a, b, "lines"))
    else:
        for idx, head, a, b in brace_blocks(src, _KEYWORD, False):
            blocks.append(("loop", head, idx, a, b, "chars"))
        for idx, head, a, b in brace_blocks(src, _METHOD, True):
            blocks.append(("loop", head, idx, a, b, "chars"))
        for idx, head, a, b in brace_blocks(src, _TXN, True):
            blocks.append(("txn", head, idx, a, b, "chars"))

    def body_text(a, b, unit):
        return "\n".join(src.masked[a:b + 1]) if unit == "lines" else src.text[a:b]

    def raw_text(a, b, unit):
        return "\n".join(src.raw[a:b + 1]) if unit == "lines" else src.rawtext[a:b]

    def find_line(rx, a, b, unit):
        if unit == "lines":
            for k in range(a, b + 1):
                if rx.search(src.masked[k]):
                    return k
            return -1
        m = rx.search(src.text, a, b)
        return src.line_of(m.start()) if m else -1

    for kind, head, idx, a, b, unit in blocks:
        body = body_text(a, b, unit)
        words = raw_text(a, b, unit)  # strings and comments kept: "retrying" in a log line counts
        head_line = src.masked[idx] if 0 <= idx < len(src.masked) else ""
        infinite = bool(_INFINITE.search(head_line) or _INFINITE.search(head))
        if kind == "txn":
            k = find_line(http, a, b, unit)
            if k >= 0 and (rel, "io", k) not in seen:
                seen.add((rel, "io", k))
                add("io-in-transaction", "P1", k, "A network call inside a transaction holds a pooled connection and its locks while it waits.",
                    "measure: transaction time, pool wait time")
            continue
        if re.search(r"\bwhile\b", head) and not infinite and not re.search(r"\bfor\b", head):
            continue  # a plain while: cursor paging is normal, not judged
        if infinite:
            if SLEEP.search(body):
                k = find_line(db, a, b, unit)
                if k >= 0 and (rel, "poll", k) not in seen:
                    seen.add((rel, "poll", k))
                    add("db-polling", "P2", k, "A loop that queries, then sleeps: constant query load and lock churn. Consider LISTEN/NOTIFY or a queue.",
                        "measure: queries per second from this loop")
            if RETRY_WORD.search(words) and SLEEP.search(body) and not BOUND.search(body):
                add("retry-unbounded", "P1", idx, "A retry loop with no attempt, time or context limit. Against a failing dependency it never stops.",
                    "read: the loop's exit conditions")
            continue
        if kind == "loop" and RETRY_WORD.search(words) and SLEEP.search(body) and not BACKOFF.search(body + head):
            add("retry-no-backoff", "P3", idx, "A retry loop that waits a constant time, with no backoff or jitter: clients retry in step.",
                "read: the wait between attempts")
        if _FIXED_LIST.search(head) or _FIXED_LIST.search(head_line):
            continue  # a fixed short list, not data-sized
        k = find_line(db, a, b, unit)
        cls = "db"
        if k < 0:
            k = find_line(http, a, b, unit)
            cls = "http"
        if k >= 0 and (rel, "n1", k) not in seen:
            seen.add((rel, "n1", k))
            if cls == "db":
                add("n-plus-one", "P1", k, "A query inside a loop: one round trip per item. Confirm the list is not small and fixed, then batch, join or prefetch.",
                    "measure: queries per request (query log), EXPLAIN")
            else:
                add("http-in-loop", "P2", k, "An HTTP call inside a loop: one round trip per item, and a network latency each.",
                    "measure: calls per request, p95 of the callee")
    if ext == "py":
        for idx, l in enumerate(src.masked):
            if _PY_COMP.search(l) and (db.search(l) or http.search(l)) and not _FIXED_LIST.search(l) and (rel, "n1", idx) not in seen:
                seen.add((rel, "n1", idx))
                add("n-plus-one" if db.search(l) else "http-in-loop", "P1" if db.search(l) else "P2", idx,
                    "A call inside a comprehension: one round trip per item.", "measure: queries per request")
    # sequential awaits: three or more independent awaited calls close together
    if fam in ("js", "py"):
        call = re.compile(r"\bawait\b")
        members = [i for i, l in enumerate(src.masked) if call.search(l) and (db.search(l) or http.search(l))
                   and not re.search(r"\b(?:tx|trx|txn|transaction)\.", l)]
        group = []

        def flush():
            if len(group) >= 3:
                add("sequential-awaits", "P2", group[0], f"{len(group)} independent awaited calls in a row. Run them together (Promise.all, asyncio.gather) or join them.",
                    "measure: round trips per request, time in each call", n=len(group))
            group.clear()

        assigned = set()
        for i in members:
            line = src.masked[i]
            if group and (i - group[-1] > 3 or any(re.search(r"\b" + re.escape(v) + r"\b", line.split("=", 1)[-1] if "=" in line else line) for v in assigned)):
                flush()
                assigned = set()
            group.append(i)
            am = re.match(r"\s*(?:const|let|var)?\s*\[?\{?\s*([\w$, ]+?)\s*\}?\]?\s*=(?!=)", line)
            if am:
                assigned |= {v.strip() for v in am.group(1).split(",") if v.strip()}
        flush()


# ---------- schema: foreign keys without an index ----------

def _cols(s):
    out = []
    for part in s.split(","):
        tok = re.sub(r"[\"`'\[\]]", "", part).strip().split("(")[0].split()
        if tok:
            out.append(tok[0])
    return out


def _covered(cols, indexes):
    return any(ix[:len(cols)] == cols for ix in indexes)


def index_findings(root, files):
    found = []

    def add(rel, line, snippet):
        f = ac.make_finding("fk-without-index", "rule", "P2", rel, snippet,
                            "A foreign key column with no index in the files read: a join or a delete on the parent scans this table. The index may live in a migration outside the repository.",
                            "measure: EXPLAIN (ANALYZE, BUFFERS)", line)
        found.append(f)

    sql_indexes, sql_fks = {}, []
    for rel in files:
        ext = rel.rsplit(".", 1)[-1].lower() if "." in rel.rsplit("/", 1)[-1] else ""
        if ext not in ("prisma", "sql", "ts", "js", "py") or ac.is_test_path(rel):
            continue
        text = ac.read_text(root, rel)
        if not text:
            continue
        if ext == "prisma":
            for m in re.finditer(r"^model\s+(\w+)\s*\{(.*?)^\}", text, re.S | re.M):
                body = m.group(2)
                idx = [_cols(x) for x in re.findall(r"@@(?:index|unique|id)\(\s*\[([^\]]*)\]", body)]
                single = {mm.group(1) for mm in re.finditer(r"^\s*(\w+)\s+[^\n]*@(?:id|unique)\b", body, re.M)}
                idx += [[c] for c in single]
                for rm in re.finditer(r"@relation\([^)]*?fields:\s*\[([^\]]+)\]", body):
                    cols = _cols(rm.group(1))
                    if not _covered(cols, idx):
                        line = text.count("\n", 0, m.start(2) + rm.start()) + 1
                        add(rel, line, f"model {m.group(1)}: {', '.join(cols)}")
        elif ext == "sql":
            for m in re.finditer(r"CREATE\s+(?:UNIQUE\s+)?INDEX\s+(?:CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?\S*\s*ON\s+(?:ONLY\s+)?[\"`]?(\w+)[\"`]?\s*(?:USING\s+\w+\s*)?\(([^)]*)\)", text, re.I):
                sql_indexes.setdefault(m.group(1).lower(), []).append(_cols(m.group(2)))
            for m in re.finditer(r"ALTER\s+TABLE\s+(?:ONLY\s+)?[\"`]?(\w+)[\"`]?\s+ADD\s+(?:CONSTRAINT\s+\S+\s+)?(?:PRIMARY\s+KEY|UNIQUE)\s*\(([^)]*)\)", text, re.I):
                sql_indexes.setdefault(m.group(1).lower(), []).append(_cols(m.group(2)))
            for m in re.finditer(r"ALTER\s+TABLE\s+(?:ONLY\s+)?[\"`]?(\w+)[\"`]?\s+ADD\s+(?:CONSTRAINT\s+\S+\s+)?FOREIGN\s+KEY\s*\(([^)]*)\)", text, re.I):
                sql_fks.append((rel, text.count("\n", 0, m.start()) + 1, m.group(1).lower(), _cols(m.group(2))))
            for m in re.finditer(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[\"`]?(\w+)[\"`]?\s*\((.*?)\n?\)\s*;", text, re.I | re.S):
                tbl, body = m.group(1).lower(), m.group(2)
                ix = sql_indexes.setdefault(tbl, [])
                for c in re.finditer(r"^\s*[\"`]?(\w+)[\"`]?\s+[^,\n]*\b(?:PRIMARY\s+KEY|UNIQUE)\b", body, re.I | re.M):
                    ix.append([c.group(1)])
                for c in re.finditer(r"(?:PRIMARY\s+KEY|UNIQUE)\s*\(([^)]*)\)", body, re.I):
                    ix.append(_cols(c.group(1)))
                base = text.count("\n", 0, m.start(2))
                for c in re.finditer(r"^\s*[\"`]?(\w+)[\"`]?\s+[^,\n]*\bREFERENCES\b", body, re.I | re.M):
                    sql_fks.append((rel, base + body.count("\n", 0, c.start()) + 1, tbl, [c.group(1)]))
                for c in re.finditer(r"FOREIGN\s+KEY\s*\(([^)]*)\)", body, re.I):
                    sql_fks.append((rel, base + body.count("\n", 0, c.start()) + 1, tbl, _cols(c.group(1))))
        elif ext == "ts" and "drizzle-orm" in text:
            for m in re.finditer(r"^\s*(\w+):\s*\w+\([^)]*\)[^,\n]*\.references\(", text, re.M):
                prop = m.group(1)
                line_txt = text[m.start():text.find("\n", m.start()) if text.find("\n", m.start()) > 0 else len(text)]
                if re.search(r"\.(?:primaryKey|unique)\(", line_txt) or re.search(r"\.on\([^)]*\b" + re.escape(prop) + r"\b", text):
                    continue
                add(rel, text.count("\n", 0, m.start()) + 1, line_txt.strip())
        elif ext == "py" and "sqlalchemy" in text.lower():
            for m in re.finditer(r"^\s*(\w+)\s*(?::[^=]+)?=\s*(?:mapped_column|Column)\([^\n]*ForeignKey\(", text, re.M):
                line_txt = text[m.start():text.find("\n", m.start()) if text.find("\n", m.start()) > 0 else len(text)]
                if re.search(r"index\s*=\s*True|primary_key\s*=\s*True|unique\s*=\s*True", line_txt) or \
                        re.search(r"Index\([^)]*['\"]" + re.escape(m.group(1)) + r"['\"]", text):
                    continue
                add(rel, text.count("\n", 0, m.start()) + 1, line_txt.strip())
    for rel, line, tbl, cols in sql_fks:
        if not _covered(cols, sql_indexes.get(tbl, [])):
            add(rel, line, f"table {tbl}: {', '.join(cols)}")
    return found


# ---------- project signals and assets ----------

SERVER = re.compile(r"\bexpress\(\)|\bfastify\(|\bFlask\(|\bFastAPI\(|\bhttp\.ListenAndServe|WebApplication\.CreateBuilder|@SpringBootApplication|new\s+Koa\(|NestFactory\.create")
COMPRESSION = re.compile(r"(?i)compression|gzip|brotli|GZipMiddleware|UseResponseCompression|mod_deflate|@fastify/compress")
CACHING = re.compile(r"(?i)cache-control|max-age|s-maxage|\betag\b|lru_cache|cachetools|@cache\b|redis|memcache|cache-manager|node-cache|@Cacheable|IMemoryCache|IDistributedCache|ResponseCache|stale-while-revalidate")
IMG_EXT = (".png", ".jpg", ".jpeg", ".gif")


def project_signals(root, files):
    hit, has_comp, has_cache = None, False, False
    for rel in files:
        if ac.is_test_path(rel):
            continue
        text = ac.read_text(root, rel) or ""
        if hit is None and SERVER.search(text):
            hit = rel
        has_comp = has_comp or bool(COMPRESSION.search(text))
        has_cache = has_cache or bool(CACHING.search(text))
    found = []
    if hit and not has_comp:
        found.append(ac.make_finding("no-compression-signal", "rule", "P3", "(project)", "HTTP server code found, no compression setting found",
                                     "An HTTP server is here and no compression setting is in the files read. A proxy or CDN may do it: check the response headers.",
                                     "measure: response size and Content-Encoding"))
    if hit and not has_cache:
        found.append(ac.make_finding("no-cache-signal", "rule", "P3", "(project)", "HTTP server code found, no cache header or cache store found",
                                     "An HTTP server is here and no Cache-Control, ETag or cache store is in the files read. A CDN or proxy may set it: check the response headers.",
                                     "measure: cache hit rate, Cache-Control on slow-changing responses"))
    return found


def asset_findings(root, all_files):
    found = []
    for rel in all_files:
        low = rel.lower()
        if not low.endswith(IMG_EXT + (".woff", ".woff2")):
            continue
        try:
            size = (root / rel).stat().st_size
        except OSError:
            continue
        name = rel.rsplit("/", 1)[-1]
        font = low.endswith((".woff", ".woff2"))
        limit = 200_000 if font else 300_000
        if size <= limit:
            continue
        sev = "P1" if size > 1_000_000 and not font else ("P2" if not font else "P3")
        f = ac.make_finding("asset-heavy", "rule", sev, rel, name,
                            f"{'Font' if font else 'Image'} over {limit // 1000} KB committed. Compress it, resize it or serve a modern format.",
                            "measure: transfer size and LCP on the page that uses it")
        f["snippet"] = f"{name} {size // 1000} KB"
        found.append(f)
    return found


SERVER_IMPORT = re.compile(r"\b(?:express|fastify|koa|hapi|restify|http\.createServer|next/server|@nestjs/common)\b")


def adjust_blocking_io(root, f):
    """blocking-io matters in request code only. Handler paths: P2. A file that imports a server
    framework: P3. Tooling, config, test kits and the rest: not listed (counted)."""
    if f["rule"] != "blocking-io":
        return f
    if NOT_HANDLER.search(f["file"]):
        return None
    if HANDLER_PATH.search(f["file"]):
        return dict(f, sev="P2")
    return f if SERVER_IMPORT.search(ac.read_text(root, f["file"]) or "") else None


# ---------- scan ----------

def collect(root, *, offline=False, no_scanners=False, timeout=120, runner=ac.run_cmd, which=None,
            discover=False, limit=LIMIT, max_files=None):
    which = which or ac.find_tool
    t0 = time.time()
    all_files, skipped = ac.walk_files(root, max_files, assets=True)
    files = [f for f in all_files if not f.lower().endswith(ac.ASSET_SUFFIXES)]
    _, rules, rule_errs, n_builtin, n_project = ac.load_all_rules(root, AUDIT, RULES_FILE)
    rule_f, in_tests = ac.scan_rules(root, files, rules)
    n_io = sum(1 for f in rule_f if f["rule"] == "blocking-io")
    rule_f = [x for x in (adjust_blocking_io(root, f) for f in rule_f) if x]
    io_skipped = n_io - sum(1 for f in rule_f if f["rule"] == "blocking-io")
    block_f, one_off = [], 0
    for rel in files:
        ext = rel.rsplit(".", 1)[-1].lower() if "." in rel.rsplit("/", 1)[-1] else ""
        if not family(ext) or ac.is_test_path(rel):
            continue
        if ONE_OFF.search(rel):
            one_off += 1
            continue
        text = ac.read_text(root, rel)
        if text:
            detect_blocks(rel, text, block_f)
    scan_f, statuses = ac.run_scanners(root, build_scanners(files), offline=offline, disabled=no_scanners,
                                       timeout=timeout, runner=runner, which=which)
    findings = ac.dedupe(rule_f + block_f + index_findings(root, files) + project_signals(root, files)
                         + asset_findings(root, all_files) + scan_f)
    entries, base_problems = ac.load_baseline(root, AUDIT)
    shown, known, stale = ac.apply_baseline(findings, entries)
    res = {"schema": ac.SCHEMA, "audit": AUDIT, "root": root.name, "files": len(files), "skipped": skipped,
           "stack": ac.detect_stack(root, files, STACK_HINTS), "scanners": statuses,
           "rules": {"built_in": n_builtin, "project": n_project}, "rule_errors": rule_errs,
           "baseline": {"known": known, "stale": stale, "problems": base_problems},
           "in_tests_skipped": in_tests, "one_off_skipped": one_off, "blocking_io_skipped": io_skipped, "not_checked": NOT_CHECKED,
           "findings_total": len(findings), "findings": shown}
    if discover:
        picked, info = ac.pick_scope(root, [f for f in files if f.rsplit(".", 1)[-1].lower() in SCOPE_EXT], DISCOVER_PROFILE)
        res["discover"] = {"files": picked, **info}
    res["seconds"] = round(time.time() - t0, 1)
    return res


def render(res, limit=LIMIT):
    middle = ["## nothing here is a measurement: a finding says where to measure, never what the change would gain"]
    if res.get("one_off_skipped"):
        middle.append(f"## loops not judged in {res['one_off_skipped']} one-off file(s) (migrations, seeds, scripts, tools, examples)")
    if res.get("blocking_io_skipped"):
        middle.append(f"## {res['blocking_io_skipped']} blocking-IO call(s) not listed: the file is not a handler path and imports no server framework (tooling, test kits, CLI)")
    footer = ["## not checked by this script"] + [f"- {x}" for x in res["not_checked"]]
    return ac.render_report("performance audit collect", res, limit, middle, footer)


def main(argv=None, runner=ac.run_cmd, which=None):
    return ac.run_cli(AUDIT, "Performance audit collector", argv, collect, render, LIMIT, runner, which)


if __name__ == "__main__":
    sys.exit(main())
