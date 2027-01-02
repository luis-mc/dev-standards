# dev-standards

`dev-standards` is a public Claude Code plugin marketplace. Its plugins set up a repository to written standards, keep its docs and delivery rules, audit what already exists and fold long transcript output.

## Plugins

| Plugin | Use it to | README |
|---|---|---|
| `luismc-agents` | get a second opinion on a hard design call or on audit findings, from a read-only architect agent | [agents](claude/plugins/agents/README.md) |
| `luismc-audits` | audit a repository for security, performance or compliance problems, with findings ranked by severity | [audits](claude/plugins/audits/README.md) |
| `luismc-delivery` | enforce delivery rules (trains, CI, agents, owner questions) in a repository that opts in with `.delivery/` | [delivery](claude/plugins/delivery/README.md) |
| `luismc-docs` | keep docs, feature specs, the project record and normative specs to DOCSPEC and ARTIFACTSPEC | [docs](claude/plugins/docs/README.md) |
| `luismc-project-setup` | generate a repository to STACKSPEC, add auth to AUTHSPEC, and apply an opinionated Claude Code config | [project-setup](claude/plugins/project-setup/README.md) |
| `luismc-transcript-folds` | fold long diffs and finished shell commands in the transcript to one line each | [transcript-folds](claude/plugins/transcript-folds/README.md) |

## Install

Add the marketplace once per machine, then install the plugins you want:

```
/plugin marketplace add luis-mc/dev-standards
/plugin install luismc-docs@dev-standards
```

From a shell, install a plugin for one project only:

```bash
claude plugin marketplace add luis-mc/dev-standards   # once per machine
claude plugin install luismc-docs@dev-standards --scope project
```

Use the same line for each plugin in the table. A machine that registered the marketplace under another name uses that name after the `@`.

Pin to a release. The hooks of these plugins run with your rights, so a pin keeps a later change from reaching you unseen:

- Pin: `/plugin marketplace add luis-mc/dev-standards#release-<n>`. Every release gets a tag `release-<n>`, and each changed plugin also gets `<plugin>-v<version>`. List them on the repository's tags page.
- Move the pin: remove the marketplace, add it again with the newer tag, then run `/plugin marketplace update`. An unpinned marketplace follows `main`.
- See what changed: open `https://github.com/luis-mc/dev-standards/compare/release-<old>...release-<new>`. The hook scripts are under `claude/plugins/*/scripts/`.

Already have a plugin installed at user scope? Uninstall it with `claude plugin uninstall <name>@dev-standards --scope user`. Then install it with `--scope project` inside each project.

Claude Code tracks plugins by name, so a renamed plugin needs a clean install: `claude plugin uninstall <old-name>`, then install it again.

## Requirements

- Claude Code.
- Python 3.11 or newer, for the plugins with hooks or scripts (audits, delivery, docs, project-setup).
- git, and gh signed in, where a plugin uses them. Each plugin README lists what it needs.
- Git Bash on Windows, because the hooks run through bash.

agents and transcript-folds need nothing beyond Claude Code.

## Licence

MIT. See [LICENSE](LICENSE). To report a vulnerability, see [SECURITY.md](SECURITY.md). To contribute, see [CONTRIBUTING.md](CONTRIBUTING.md).

---

## `luismc-docs` — one documentation standard for every project

DOCSPEC (`claude/plugins/docs/references/docspec.md`) says where each document lives and how it is kept true. It sets these rules:

- `docs/` is laid out by reader question (overview, features, design-system, architecture, guides, reference, project).
- Each feature has one folder with a front-matter spec.
- A generated `docs/index.html` opens offline. It has search and a feature index by app and topic.
- Each release gets one version, folded from one-line change notes.
- Agent briefs and reports never reach the default branch.

Skills: `docs-setup` (lay out a repo or move an existing one, dry run first), `feature-spec-new`, `docs-index`, `docs-check`, `docs-note`, `design-system-setup`. Hooks remind the agent at session start and at the end of a turn when mapped code changed without docs; the docs gate blocks. The plugin is generic: nothing in it belongs to one project. See the plugin's `README.md`.

---

## `luismc-project-setup` — take a repo from empty to production-ready

Use this plugin first. It has three skills. Run them in order. Together they
turn a blank folder into a repository with a coherent tech stack, working CI,
authentication, and a configured coding agent.

### `/luismc-project-setup:claude-setup`

Configures Claude Code itself, so every session in this repo (or on this
machine) behaves the same way.

It applies opinionated defaults: a model split (the main session on Sonnet,
Opus by `/model` for planning only, subagents on Sonnet) with a chosen effort,
the Caveman output style, a status line, and key bindings for the transcript-folds chords.
It writes `CLAUDE.md` and `.delivery/config.json` only when they are missing, and turns on the six plugins in the project.
Every file it writes, and what you can do after: [setup-skills guide](docs/guides/setup-skills.md).

The rule file also carries the integrate-once, deploy-once workflow. It cites
the `scripts/delivery/*` tools that tech-stack-setup generates. At session
start, the alias-drift warning tells you when the model an alias now resolves to
has no saved effort. You can then re-run the skill. Every skill in the
marketplace also pins its own model and effort in its frontmatter, from one
table in `claude-setup/assets/model-profiles.json`.

You choose whether this applies to the current **project**, your **user-level**
`~/.claude/` config, or both. It never overwrites a `CLAUDE.md` you wrote by
hand. It never changes a settings key you already set, so your deliberate
choices stay. The one exception is the two model-split keys. If one holds a
different model, the skill shows it to you as a conflict to resolve. It does not
leave or replace it silently.

### `/luismc-project-setup:tech-stack-setup`

A guided wizard. It helps you choose a technology stack, then generates a
working repository around it: language, framework, database, hosting, and
every third-party provider. It filters the options, so each one it offers is
compatible with what you already picked.

What you get when it finishes generating:

- A monorepo, scaffolded and ready to run
- CI on GitHub Actions — lint, typecheck, tests, and format all gating merges
- Secret scanning, both as a pre-commit hook and in CI
- A dependency-boundary check, so layers can't silently reach past each other
- Contract-first API scaffolding with generated client code
- A job queue with atomic enqueue, so there are no dual-write bugs between your
  database and your queue
- Consent-gated analytics wired to an endpoint you control, not a vendor's
- Three-tier environment promotion (dev → staging → production)

It also generates the delivery tooling: a branch gate with a result you can verify, a pre-push hook, a join script, CI and the scripts that clean up after a merge.
The rules that tooling follows are in [DELIVERYSPEC](claude/plugins/delivery/references/deliveryspec.md).

It supports four language tracks: **TypeScript, Go, Rust, and .NET**. Every
vendor choice is yours: Postgres or MySQL, Neon or RDS, Vercel or Fly. The
wizard never tells you which one to pick. It only tells you which ones are
compatible with each other.

It also runs in reverse. Point it at an existing repo and it audits your
current setup section by section. It tells you where the setup conforms and
where it has drifted. It offers to repair what it safely can. It always shows
you the diff first, and it never touches anything that already conforms.

**It does not build authentication.** That is a deliberate, separate step. See
below.

### `/luismc-project-setup:auth-setup`

Builds a complete authentication and authorization stack on top of a repo that
`tech-stack-setup` already generated.

Sets up:
- Sessions, login, and signup flows
- MFA and step-up authentication
- Passkeys and account recovery
- Consent tracking and data-subject rights (access, export, erasure)
- Abuse prevention and rate limiting
- Full audit logging, designed to survive account erasure
- The test suites that prove all of the above holds

This skill refuses to run until you have run `tech-stack-setup`. If you have
not, it tells you what is missing. A project's authentication choices depend
entirely on the stack underneath it, so without that stack there is nothing
reliable to build on.

It can also audit an existing auth implementation against the same standard,
the way `tech-stack-setup` audits the rest of the stack.

---

## `luismc-docs`, project artifacts — see what is live, running and waiting without reading code

Keeps a project's status in front of you. It makes one **feature artifact** per
feature and one **full-progress artifact** for the whole project. Each has a
status checklist, written content and a stamp of the last update. A feature
artifact is a standalone HTML file in the repository
(`<record_dir>/feature-<slug>.html`; `<record_dir>` is `docs/project` by default, or `docs/artifacts` where an older record lives). It opens by double-click and is never
published. The full-progress artifact is the project's one claude.ai artifact.
It is published once at the end of each turn (claude.ai allows 200 publishes per
account per day), and it links to the feature files as local files.
The plugin generates them from a record in the project's repository
(`<record_dir>` in the working tree: a manifest, a task registry, content),
to the binding `ARTIFACTSPEC`. The plugin writes these files and never commits
or pushes them. The project commits when it chooses. Status is typed in one
place, so every view agrees. A deleted full-progress artifact is recreated from
the record without duplicates. The artifacts use the project's own design, found
and confirmed with you, or a default one.

Five skills:

- **`/luismc-docs:feature-artifact-new`** — asks the feature, its apps and
  task prefix, finds the project's design, and writes the content and tasks of
  its standalone file.
- **`/luismc-docs:full-progress-artifact-new`** — creates the project's one
  full-progress artifact.
- **`/luismc-docs:task-add`** — records work as a task before it starts.
- **`/luismc-docs:task-status-update`** — changes a status through the
  script; Full Progress is published once, at the end of the turn.
- **`/luismc-docs:project-artifact-check`** — checks the artifacts against
  the spec and explains each finding with its requirement ID.

Hooks queue status changes when a pull request is opened, readied or merged,
when CI finishes, and on a production deploy. The end of a turn waits until the
plugin applies those changes and publishes Full Progress. The end of a turn also
asks for a Running task when work started in the background without one. Every
activity is a task, the session's own included. Built means finished but not yet
released. Live means released. The plugin delivers that rule itself at every
session start in any project with a record, so the rule is always current.
Installing creates nothing in a project.
`luismc-project-setup`'s `claude-setup` enables the plugin in every project it
sets up.

---

## `luismc-audits` — a rigorous second opinion on what you've already built

Four focused review skills. Each one reads your code, finds and verifies real
issues, and hands you a severity-ranked report. It never changes code for you.
That is intentional: a human triages and prioritizes the findings before
anything is touched.

- **`/luismc-audits:security-audit`** — reviews authentication, authorization,
  cryptography, and data handling against major security frameworks (NIST,
  FedRAMP, SOC 2, ISO 27001, NIS2). It traces real exploit paths and does not
  flag theoretical ones.
- **`/luismc-audits:performance-audit`** — hunts down slow database queries,
  N+1 patterns, memory leaks, and anything hurting Core Web Vitals. Measured
  or calculated impact backs every finding. None is a guess.
- **`/luismc-audits:compliance-audit`** — maps how personal, health, and
  financial data moves through your app against GDPR, CCPA/CPRA, HIPAA, and
  SOC 2. It verifies that enforcement happens server-side, not just in the
  UI.
- **`/luismc-audits:ci-optimization-audit`** — finds the waste in a slow CI
  run: work done twice, caches that do not help, idle or slow tests and e2e
  page loads. Each finding gives the time saved and the coverage risk.
- **`/luismc-audits:dead-code-audit`** — finds code that ships but no shipped
  entry point uses: dead code, code only tests call, files nothing connects,
  and suppressions that hide them. Go, Rust, .NET, TypeScript and Python. A
  finding that dynamic use may explain is marked suspected, never certain.

Run any of these at any time: on a brand-new project, an inherited codebase, or
right before a release.

---

## `luismc-agents` — a second opinion when a call is genuinely hard

Installs the **`architect`** subagent. It is available in any project once you
install the plugin. Use it for decisions that have no obviously right answer:

- Weighing a real architectural or technology tradeoff
- A second opinion before committing to a risky approach
- Triaging and prioritizing findings from a security, performance, or
  compliance audit — real severity and exploitability, not a tool's default
  rating

It gives you a direct recommendation with its reasoning, not an exhaustive list
of options. It flags decisions that are yours to make (anything that changes
scope, is hard to reverse, or is a business tradeoff) and does not decide them
for you.

---

## `luismc-docs`, specs — think it through before you build it

Two skills that make "write the spec first" practical for anything that touches
more than one file.

### `/luismc-docs:spec-new`

Interviews you about a feature, component, or migration. It asks about scope
boundaries, what data must never be lost, how the feature should fail when a
dependency goes down, and what happens on retries and duplicate requests. Then
it writes a precise, numbered specification from `assets/spec-template.md`: to `docs/` in a repo that follows DOCSPEC, else `specs/`.

Every requirement in the spec gets a citable ID and a named test that proves it.
Nothing goes in that cannot be verified. The skill stops once it has written the
spec. Implementation happens in a fresh session, so you build against the spec
and not against the options discarded in the interview.

### `/luismc-docs:spec-check`

Validates the numbering and cross-references in any spec, this repo's own
binding specs included. It catches duplicate or out-of-order section numbers,
orphaned subsections, and references that point nowhere. Run it right after you
write a spec, and again after every revision.

---

## `luismc-delivery` — make the delivery rules mechanical

It turns delivery rules into checks: hooks and a watcher keep a ledger of trains, CI, agents and owner questions, and block what breaks a rule.
It needs a `.delivery/` folder in the project, Python 3.11 or newer, git and gh; without `.delivery/` it does nothing.
Commands, hooks, config keys and what it sends: [delivery plugin README](claude/plugins/delivery/README.md).

The rules name no CI tool. The GitHub Actions adapter (`claude/plugins/delivery/adapters/github-actions/`) is the one shipped today. It holds the GitHub commands, paths and settings (DELIVERYSPEC section 7). Another CI service needs its own adapter.

## `luismc-transcript-folds` — keep long diffs and commands from flooding the transcript

Folds the transcript to one line per change. It draws a diff of more than a few
lines as `» path:line (+added −removed)`. It draws a finished shell command as a
single row with its outcome. A band above the prompt shows the two switches and a
tally of files and lines changed this session. `claude-setup` enables the plugin
in the project and binds its chords for you.

- **Chords:** `ctrl+x d` toggles folded diffs, `ctrl+x f` toggles folded commands.
- **Slash commands:** `/fold-diffs` and `/fold-commands` flip the same two switches.
- **Settings** (under `/config`): `foldAbove` (default 5; diffs with this many
  changed lines or fewer are drawn in full), `marker` (starts each folded line;
  default `»`), `compactCounts` (put the counts on the tool call's own row).

## The two standards behind `project-setup`

`tech-stack-setup` and `auth-setup` do not improvise. They build against two
binding, versioned specifications:

- **`STACKSPEC`** — the technology-neutral shape every generated repo must
  have: contract-first APIs, safe queueing, proper retention and erasure,
  consent-gated analytics, and more. It names no vendor and no framework. It
  names only properties, so it applies equally to TypeScript and Rust. File:
  [`claude/plugins/project-setup/references/stackspec.md`](claude/plugins/project-setup/references/stackspec.md).
- **`AUTHSPEC`** — the same idea, applied to authentication and authorization.
  File: [`claude/plugins/project-setup/references/authspec.md`](claude/plugins/project-setup/references/authspec.md).

Because they specify properties instead of products, your project does not
vendor a copy of either spec. Instead, `tech-stack-setup` writes a **Stack
Profile** (`docs/architecture/stack-profile.md`). It records which spec versions
your project conforms to, plus the vendors and settings you chose. Later runs,
`auth-setup` included, read that file to understand your project. It also makes
"has this drifted from the standard?" a question with an answer, not a guess.

---

## One-time setup for this repo itself

This repository has its own secret scanning, separate from anything it
generates for other projects. After you clone it, activate the pre-commit hook
once:

```bash
git config core.hooksPath .githooks
```

Without this step, CI still catches secrets. It catches them after they are
pushed, not before they are committed.
