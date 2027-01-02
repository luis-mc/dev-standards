---
description: Runtime performance audit of the current repo: database round trips, pools, caching, retries, Core Web Vitals, memory and IO, with ranked findings and no auto-fix. Use for a performance audit or latency review, for slow APIs or an overloaded database, or on /luismc-audits:performance-audit.
model: opus
effort: medium
---

# Performance Audit

Find where cost is likely, rank it, and say where to measure. This skill **reports. It does not fix and it does not promise a gain.** A fix is a separate task after triage.

## Step 1: run the script

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/performance_audit.py" --root . --discover
```

It reads the code with its own rules (a query or HTTP call in a loop, independent awaits in a row, a query with no limit, a pool or call with no timeout, a retry with no cap, a foreign key with no index, a transaction held across a network call, a polling loop, blocking IO, an unbounded cache, heavy assets and scripts). It runs ruff when installed. It prints the findings with snippets and IDs, and a list of what it did not check. Do not install tools and do not search by hand for what the script covers.

## Step 2: judge the listed findings

Open the cited file. Decide from the code, not from the pattern:
- `n-plus-one`, `http-in-loop`: is the list small and fixed, or data-sized? Is the path hot? A query in a helper the loop calls is not listed: look for it.
- `*-no-limit`, `unbounded-sql`: can the table grow? Is there a limit in a wrapper?
- `no-compression-signal`, `no-cache-signal`: only say none was found in the repository. A CDN or proxy may set them: ask for the response headers.
- Keep the script's ID. Report a finding you reject in one line with the reason. Repeat the scanners that did not run, and the script's `not checked` list: not run is not clean.

## Step 3: one discovery pass

Read only the files under `discover scope` and what they call directly. Look for what rules cannot express: where, order-by and join columns with no index; more than about 3 round trips in one request; a lookup repeated in one request with no memo; a large body or upload held whole in memory; a connection opened per serverless invocation; caches with no invalidation; data-sized loops inside loops; a response over its budget (the project's, else STACKSPEC §14: read endpoint p95 ≤ 200 ms); missing streaming or deferred loading on slow data. Apply serverless items only for a serverless project, and long-lived items only for a long-lived one. One pass; do not widen the list.

## Step 4: keep what was learned, only when the user agrees

- A confirmed discovery that a regex can find becomes a project rule: `performance_audit.py add-rule --id proj-NAME --re REGEX --sev P2 --msg TEXT --file PATH --sample LINE --yes`.
- A reviewed finding goes in the baseline: `performance_audit.py baseline --id ID --status confirmed|dismissed --reason TEXT --yes`.

## Measurement rule

Every finding is `unmeasured` unless you ran a measurement (EXPLAIN ANALYZE, a profile, a bundle analyzer, Lighthouse) and can quote the command and its output. Never write a saving, a percentage or a number of milliseconds without one. Name what to measure: the script gives a `measure:` hint per rule. A complexity or row-count argument is marked `calculated`, with its inputs.

## Severity

- **P0:** can exhaust memory, connections or the database (no pool or timeout bound on a hot path, retry storm, unbounded scan of a growing table, N+1 on a core list).
- **P1:** visible latency on a hot path (round trip per item, held transaction across IO, missing FK index, heavy payload).
- **P2:** real waste on a secondary path; grows with data.
- **P3:** hygiene; no current cost you can show.

The script sets a start severity per rule. Raise or lower it with the reason.

## Output

No greetings or summaries. List findings from P0 to P3. If none survive: `[PERF OK] No verified findings. Nothing was measured.` For each:

*   **Finding [ID]: [short name]**
    *   **Severity:** P0 / P1 / P2 / P3, and `measured` or `unmeasured`
    *   **Metric at risk:** API p95, TTFB, LCP, INP, payload size, DB CPU, DB connections, memory, network
    *   **Location:** `file:line`
    *   **Defect:** one sentence
    *   **Scenario:** how a stated load (N users, N rows) turns it into a problem, or `measure:` what to run
