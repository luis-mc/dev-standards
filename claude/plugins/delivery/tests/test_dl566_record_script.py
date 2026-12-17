"""DL566: the wake loop finds the record script in the plugin cache; a failed progress sync retries after a minute."""
import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from _helpers import SCRIPTS  # noqa: F401
import delivery_wake as DW
import ds_scripts


class Sh:
    def __init__(self, rc=1):
        self.rc, self.calls = rc, 0

    def run(self, argv, cwd=None, timeout=120):
        self.calls += 1
        return self.rc, "boom"


class RecordScriptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dl566-"))
        self.root = self.tmp / "proj"
        (self.root / "docs" / "project").mkdir(parents=True)
        (self.root / ".delivery").mkdir()
        self.clock = [datetime.now(timezone.utc)]

    def wake(self, sh=None):
        return DW.Wake(self.root, sh=sh or Sh(), now=lambda: self.clock[0], cfg={})

    def isolate(self):
        fake = self.tmp / "plugin" / "delivery" / "scripts"
        fake.mkdir(parents=True)
        home = self.tmp / "home"
        cache = home / ".claude" / "plugins" / "cache" / "mk" / "luismc-docs" / "1.2.3" / "scripts"
        cache.mkdir(parents=True)
        (cache / "docs_check.py").write_text("")
        (cache / "project_artifacts.py").write_text("")
        env = {"HOME": str(home)}
        return [mock.patch.object(DW, "HERE", str(fake)),
                mock.patch.object(ds_scripts, "__file__", str(fake / "ds_scripts.py")),
                mock.patch.dict(os.environ, env), mock.patch("os.path.expanduser", lambda p: str(home))], cache

    def test_finds_cached_docs_plugin(self):
        ps, cache = self.isolate()
        for p in ps:
            p.start()
            self.addCleanup(p.stop)
        os.environ.pop("DEV_STANDARDS_SCRIPTS", None)
        self.assertEqual(self.wake().record_script(), cache / "project_artifacts.py")

    def test_says_so_once_when_missing(self):
        ps, cache = self.isolate()
        (cache / "project_artifacts.py").unlink()
        for p in ps:
            p.start()
            self.addCleanup(p.stop)
        os.environ.pop("DEV_STANDARDS_SCRIPTS", None)
        w = self.wake()
        self.assertEqual(len(w.no_script_notice()), 1)
        self.assertEqual(w.no_script_notice(), [])

    def test_failed_sync_retries_after_a_minute_or_on_new_fingerprint(self):
        (self.root / "docs" / "project" / "manifest.json").write_text(json.dumps({"progress_branch": {"enabled": True}}))
        reg = self.root / "docs" / "project" / "registry.json"
        reg.write_text("{}")
        sh = Sh()
        w = self.wake(sh)
        w.record_script = lambda: Path("x.py")
        self.assertEqual(len(w.progress_branch_sync()), 1)
        self.assertEqual(sh.calls, 1)
        self.clock[0] += timedelta(seconds=30)
        w.progress_branch_sync()
        self.assertEqual(sh.calls, 1)
        reg.write_text('{"a": 1}')                       # a new fingerprint: at once
        w.progress_branch_sync()
        self.assertEqual(sh.calls, 2)
        self.clock[0] += timedelta(seconds=61)           # same fingerprint, a minute later
        w.progress_branch_sync()
        self.assertEqual(sh.calls, 3)


if __name__ == "__main__":
    unittest.main()
