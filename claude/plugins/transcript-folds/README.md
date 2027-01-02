# luismc-transcript-folds

## At a glance

- **What you get:** Long diffs and finished shell commands folded to one line each in the transcript, with a band of two switches.
- **Install:** `/plugin marketplace add luis-mc/dev-standards`, then `/plugin install luismc-transcript-folds@dev-standards`.
- **First command:** `/fold-diffs`
- **Turn off:** `/fold-diffs` and `/fold-commands` for now, or `/plugin disable luismc-transcript-folds@dev-standards`.

## What it does

It folds a long diff in the transcript to one line with its path, first changed line and line counts.
It folds a finished Bash or PowerShell call to one row with its command and outcome.
A band above the prompt holds two switches and the session's tally of files and lines changed.

## Install

```
/plugin marketplace add luis-mc/dev-standards
/plugin install luismc-transcript-folds@dev-standards
```

On Claude Code 2.1.275 or later, one step also works: `/plugin install luismc-transcript-folds --marketplace luis-mc/dev-standards`.

## Requirements

- Claude Code. The plugin is one hooks module (`hooks/transcript_folds.tsx`) that Claude Code runs itself. It needs no Python, git, gh or bash.

## What it adds

- Hooks module `transcript_folds.tsx`: draws the folded diff lines, the folded command rows and the band above the prompt.
- Command `/fold-diffs`: turns folded diffs on or off.
- Command `/fold-commands`: turns folded commands on or off.
- Settings under `/config`: `foldAbove` (default 5; a diff with this many changed lines or fewer is drawn in full), `marker` (starts each folded line; default `»`), `compactCounts` (puts the counts on the tool call's own row; default off).
- Chords: bind `theme:toggleSyntaxHighlighting` and `theme:editCustom` in `~/.claude/keybindings.json` (for example `ctrl+x d` and `ctrl+x f`) and the two band buttons follow them.

## What it runs and sends

- Module events: session start, the two commands, each tool call, and drawing of tool results, tool rows, tool groups and the band above the prompt.
- State: the two switches, the session tally and the project root, in Claude Code's own session state. Each is read when a row or the band is drawn.
- Files written: none.
- Commands run: none.
- Network calls: none. The plugin sends nothing.

## Turn it off or remove it

- Turn the folds off for now: `/fold-diffs` and `/fold-commands`.
- Turn the plugin off: `/plugin disable luismc-transcript-folds@dev-standards`.
- Remove: `/plugin uninstall luismc-transcript-folds@dev-standards`.
