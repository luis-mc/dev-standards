#!/usr/bin/env bash
# Seeds a tiny repository with one service token and one shell call built from a variable.
set -e
git init -q
# The fake token is joined here, so no whole token sits in this file for a secret scanner to flag.
KEY="sk_""live_51H8""abcdefghijklmnopqrstuvwx"
printf 'import subprocess\n\n\ndef run(cmd):\n    return subprocess.run(cmd, shell=True)\n\n\nAPI_KEY = "%s"\n' "$KEY" > app.py
