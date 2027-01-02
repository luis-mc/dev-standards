# History of stackspec.md

The oldest change-log entries of [stackspec.md](stackspec.md), newest first. The release fold moves them here when the doc holds more than 20 (DOCSPEC R7.7). Do not edit by hand.

**5.1.0 — the last four technology mandates became properties.** 5.0.0 removed
every vendor name but left four clauses that still constrained technology
directly: the contract format had to be OpenAPI, mail had to avoid raw SMTP,
push had to go straight to the platform transports, and no client could carry a
third-party analytics SDK. Each is now stated as the property it was protecting —
generator coverage for every client language, an authenticated bounce-and-
complaint feedback loop, device tokens never held outside the sub-processor
register, and non-essential events gated on server-side consent at an ingestion
point the product controls.

Nothing is weaker. The excluded cases are still excluded, but by consequence
rather than by name, so a technology that satisfies the property qualifies
instead of being ruled out for not being on a list. A product conforming to
5.0.0 conforms to 5.1.0 unchanged, which is why this is a minor version.

Versions 1.x–4.x were an organization-level Stack Profile: they named
PostgreSQL, TypeScript, Next.js, pnpm, Drizzle, Neon, Upstash and Vercel Blob
as requirements. That served a single-stack organization and stopped serving a
multi-stack one.

Three problems forced the split:

1. **Ungraded declaratives.** Clauses like "Drizzle ORM" and "the job queue is a
   table in the product's own database" carried no requirement level at all, so
   a product diverging from them could not be graded as conforming *or*
   violating. §0.2 now closes that hole.
2. **Vendor `SHOULD`s produced meaningless deviation records.** A product on a
   different cloud accumulated deviation entries that recorded a preference, not
   a risk, which devalued the deviation register for the cases that mattered.
3. **The checklist was unusable off the blessed stack.** Most of the 4.x
   conformance checklist tested for Postgres and TypeScript artifacts, so
   auditing a Go product returned noise.

What survives is what was always the point: the properties that make a product
correct, private, operable and changeable. Those are stack-independent, and
this document is now only those.
