# tech-stack-setup: the catalog and the tooling assets

Part of the `tech-stack-setup` skill. Read it before Phase 3, and before you edit `assets/catalog/` or `assets/tooling/`.

# The catalog

`assets/catalog/` is the compatibility model. It is data, not requirements.
Nothing in it is graded.

| File | Holds |
|---|---|
| `roles.yaml` | The slots, which are asked vs. derived vs. fixed, the Phase 1 profile questions, the two entry orders, the pushback rules |
| `tech/languages.yaml` | The four tracks, their per-track derived foundation, hosting scores |
| `tech/frameworks.yaml` | Web and API frameworks by track; the rich vs. server-rendered distinction |
| `tech/hosting.yaml` | Compute platforms, language scores, VPC and cold-start implications, spec exclusions |
| `tech/data.yaml` | Engines, hosts, the capability matrix, and the queue derivation |
| `tech/services.yaml` | Cache, object storage, mail, error tracking, uptime |
| `bundles.yaml` | Pre-pinned coherent stacks, plus the anti-combinations to block or warn on |

Two habits when using it:

- **`say_out_loud` blocks are not optional.** They exist because the consequence
  is invisible at selection time and expensive later. Read them to the user.
- **Run `check_stack.py --catalog` after editing any of it.** It verifies that the
  files agree with each other: framework tracks name real languages, hosts
  name real engines, every engine answers every declared capability, and bundle
  selections reference technologies that exist.

## Keeping the catalog honest

The catalog carries claims about the world: Workers have no raw TCP, D1 lacks
interactive transactions, PlanetScale discouraged foreign keys. These go stale.
When a recommendation depends on a claim and you are not current on it, say so.
Do not assert it. Verify it before blocking a user's choice on it.

## The tooling assets

`assets/tooling/<track>/` holds working implementations of `§13.1`'s twelve
gates, one set per track. Copy in Phase 7 step 1, before any module exists, so
the first commit is already gated. `luismc-delivery`'s `templates/shared/scripts/delivery/`
holds the track-independent delivery scripts (branch gate, verifier, pre-push
guards, merge script, CI watcher, default-branch skip check, agent setup), and
its `CONTRACT.md` is the one place their paths, exit codes and file formats are
defined.

Three properties every track's templates must preserve. They exist so that an
absent check cannot pass for a passing one:

- **A suite that finds no tests fails** (`§11.3`). A mis-globbed suite must not
  report green over zero tests.
- **The codegen drift check regenerates then diffs**, so a stale committed
  artifact cannot satisfy it.
- **The secret scan reads the commits the run added, and full history runs
  nightly.** The job checks out full history so the base commit is there. At the
  default clone depth gitleaks would silently examine one commit and report
  clean, so `secret_scan_range.py` reads full history instead of a range when
  the base is missing or zero, is not an ancestor (a force push), or the clone
  is shallow, or when `.gitleaks.toml` changed in the range. `secret-scan-full.yml`
  runs full history every night. The scan is a step in the `verify` job, not a job of
  its own: a few-second job bills a full minute.

### The tool names are this generator's choice, not the spec's

`STACKSPEC §13.1` requires the twelve gates to run and fail the build. It names
no tool, and it must not start to. `§20` makes a new `MUST` a major version only when it breaks a conforming
product, and defines naming a vendor anywhere in the spec as a defect.

So record the tools in `docs/architecture/stack-profile.md`, not here. In Mode 2 that
distinction is the difference between a finding and a false positive.
