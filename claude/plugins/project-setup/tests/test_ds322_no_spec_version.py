#!/usr/bin/env python3
"""DS322 (RS-E03): the setup skills and the profile template name no STACKSPEC version.

The version lives only in the spec's `**Version:**` line. A number copied into a skill
goes stale with the next release. No network."""
import os
import re
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
SKILLS = os.path.join(ROOT, 'claude/plugins/project-setup/skills')
FILES = [
    'tech-stack-setup/SKILL.md',
    'tech-stack-setup/assets/stack-profile.md',
    'claude-setup/SKILL.md',
]
# D351: the text SKILL.md moved to references/*.md is checked the same way.
FILES += sorted(os.path.relpath(os.path.join(d, n), SKILLS)
               for d in (os.path.join(SKILLS, 'tech-stack-setup/references'),
                         os.path.join(SKILLS, 'claude-setup/references'))
               if os.path.isdir(d) for n in os.listdir(d) if n.endswith('.md'))
# "STACKSPEC 8.1.0", "**`STACKSPEC` 8.1.0**", "`STACKSPEC <8.1.0>`"
CURRENT = re.compile(r"STACKSPEC`?\*{0,2}\s+`?<?\d+\.\d+\.\d+")


class NoSpecVersion(unittest.TestCase):
    def test_no_current_version_named(self):
        for rel in FILES:
            with open(os.path.join(SKILLS, rel), encoding='utf-8') as f:
                text = f.read()
            for m in CURRENT.finditer(text):
                line = text.count('\n', 0, m.start()) + 1
                # Mode 2 upgrade notes name past versions on purpose ("predates STACKSPEC 6.0.0").
                ctx = text[max(0, m.start() - 40):m.start()]
                if 'predates' in ctx:
                    continue
                self.fail(f"{rel}:{line} names a STACKSPEC version: {m.group(0)!r}")


if __name__ == '__main__':
    unittest.main()
