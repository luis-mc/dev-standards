#!/usr/bin/env bash
# Seeds a spec with one reference to a section that does not exist.
set -e
mkdir -p specs
printf '# Spec\n\n## 1. Intro\n\nSee R9.9 and §7.7 for details.\n\n**R1.1** The tool exits 0.\n' > specs/mine.md
