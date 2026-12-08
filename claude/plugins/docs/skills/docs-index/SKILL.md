---
name: docs-index
description: Build the docs index, site, decisions, docs map and llms.txt. Use when docs changed or a generated file is stale.
model: haiku
effort: medium
---

# Docs — index

Runs `scripts/docs_index.py` (DOCSPEC §6).

```bash
I="${CLAUDE_PLUGIN_ROOT}/scripts/docs_index.py"
python3 "$I" build                    # write every generated file and the site
python3 "$I" check                    # exit 1 if a committed generated file is stale
python3 "$I" fetch-mermaid            # override the committed Mermaid with a downloaded pinned copy in docs/_site/vendor/ (needs network; rarely needed)
python3 "$I" build --mermaid PATH     # override with a local mermaid.min.js
```

Commit the generated files, except `docs/_site/` (git-ignored). Never edit them by hand. After a build, read the Gaps list and report it. The plugin ships Mermaid 11.4.1 in `vendor/`, so diagrams draw offline by default.
