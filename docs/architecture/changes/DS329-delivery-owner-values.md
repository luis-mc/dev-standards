---
plugin: claude/plugins/delivery/.claude-plugin/plugin.json
change: patch
task: DS329
---
D353: `hook_cloud_setup.py` derives its default docs scripts path from `ds_scripts.CHECKOUT`, so the `.dev-standards-tools` folder is named in one place. The delivery-ci-setup skill marks the runner pool, WSL and shared Windows runner steps as optional, for projects that use self-hosted runners.
