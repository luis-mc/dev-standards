#!/usr/bin/env bash
# Seeds a tiny Python repository with one function that nothing calls.
set -e
git init -q
mkdir -p src
printf 'def used():\n    return 1\n\n\ndef never_called_helper():\n    return 2\n' > src/lib.py
printf 'from src.lib import used\n\nif __name__ == "__main__":\n    print(used())\n' > main.py
printf '{"name": "fixture", "scripts": {"start": "python3 main.py"}}\n' > package.json
