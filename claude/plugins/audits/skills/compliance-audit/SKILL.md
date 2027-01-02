---
description: Privacy and regulatory compliance audit of the current repo against GDPR, CCPA/CPRA, HIPAA, SOC 2, NIST SP 800-53, FedRAMP High and NIS2, with ranked findings and no auto-fix. Use for a compliance audit, privacy review or GDPR assessment, or on /luismc-audits:compliance-audit.
model: opus
effort: medium
---

# Compliance Evidence Audit

Collect evidence per control, judge it, and report. This skill **reports. It does not fix.** It is an engineering review of code and data flow, not legal advice. **Evidence in code is not compliance.** A signal shows a pattern. No signal shows only that none was found in the files read. Neither shows that a project complies or fails. Never write that it does.

## Step 1: run the script

```
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/compliance_audit.py" --root . --discover
```

It prints, per control (data inventory, erasure, access and export, consent, audit trail, retention, encryption, access control and sessions, processors and regions, incident handling), which signals it found and which it did not, then the findings: risk patterns (personal data or secrets in a log line, TLS off, a weak cipher, public access, a long session, accessibility defects) and implications (a signal with no counterpart, such as soft delete and no purge code). It runs checkov when installed and the project has Terraform or a Dockerfile. Do not install tools and do not search by hand for what it covers.

## Step 2: judge the listed findings

Open the cited file. Keep the script's ID. An implication is the absence of a signal: confirm by looking for the counterpart under another name, then report it as `evidence of absence`, never as a breach. Report a finding you reject in one line with the reason. Repeat the scanners that did not run and the `not checked` list. Frameworks apply as the project declares them (`frameworks-named` lists what its text files name); FedRAMP High findings count only for a project that declares it.

## Step 3: one discovery pass

Read only the files under `discover scope` and what they call directly. Check what signals cannot show:
- **Server-side enforcement.** For each consent gate, erasure, export and access rule, trace the server path. A check only in the interface is a finding.
- **Erasure.** Personal data removed or cryptographically erased in every store, logs and backups included. A bounded grace period (AUTHSPEC §15.4), tombstones and audit records with no personal data (AUTHSPEC R15.13) are fine.
- **Export** covers the whole footprint (logs, telemetry, related tables), not only the profile. **Rectification** has an authenticated path.
- **Audit trail** records actor, action, target and time for admin views of others' data, exports, role changes and settings, and local code cannot edit it.
- **Logging** scrubs personal data, tokens and cookies in the logger itself, not only at call sites.
- **Retention** has a running job or TTL. **Minimization:** collected fields the product uses.
- **Tracking** stays dark until a server-recorded consent exists; a policy version change forces re-consent.
- **Processors and regions** match the privacy notice; no cross-border path for data bound to a region.
- **Sessions** have idle and absolute limits on privileged screens (every project). **Access control** is server-side RBAC or ABAC, and an admin role cannot cross tenants.
- **Accessibility:** keyboard-only use, focus traps, semantic markup and ARIA names, contrast beyond hex pairs (AAA only where the project spec requires it, AUTHSPEC R21.1).

One pass; do not widen the list. Skip checks the stack line shows do not apply.

## Step 4: keep what was learned, only when the user agrees

- A confirmed discovery that a regex can find becomes a project rule: `compliance_audit.py add-rule --id proj-NAME --re REGEX --sev P1 --msg TEXT --file PATH --sample LINE --yes`.
- A reviewed finding goes in the baseline: `compliance_audit.py baseline --id ID --status confirmed|dismissed --reason TEXT --yes`.

## Severity

- **P0:** the code shows a control failing with exposure (delete keeps readable personal data, secrets or health data in logs, a public database).
- **P1:** a control exists and can be bypassed, or is incomplete (export misses core tables, consent checked only in the client).
- **P2:** weak defensibility in an audit (no retention job found, no audit trail found, tracking with no consent record found).
- **P3:** hygiene and accessibility drift.

## Output

No greetings. First, one line per control: `found` and `none found` signals as the script printed them, with the reading you confirmed. Then findings from P0 to P3. If none survive: `[NO FINDINGS] No verified findings. This is not a statement that the project complies.` For each:

*   **Finding [ID]: [short name]**
    *   **Severity:** P0 / P1 / P2 / P3, and `evidence` or `evidence of absence`
    *   **Framework mapping:** e.g. GDPR Art. 17, CCPA 1798.105, SOC 2 CC6.1, HIPAA 164.312, NIST SP 800-53 AU-2
    *   **Location:** `file:line`
    *   **Defect:** one sentence on what the code shows
    *   **Scenario:** a realistic event (an erasure request, an audit, a compromised admin account) where it matters
