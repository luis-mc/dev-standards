"""DL528: `plan` on a branch whose open train row already exists (made by the PR hook, with no release
and no cargo) fills the empty release number and cargo; it never overwrites what the row has."""
import json
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
sys.path.insert(0, str(HERE))
os.environ.setdefault("DELIVERY_GH", "false")

from _helpers import make_root  # noqa: E402
import delivery_ledger as dl  # noqa: E402


class PlanFillsRow(unittest.TestCase):
    def setUp(self):
        self.root = make_root({})

    def ledger(self):
        return json.loads((self.root / ".delivery" / "ledger.json").read_text(encoding="utf-8"))

    def plan(self, *extra):
        dl._cmd_plan(self.root, dl_args("--branch", "DL9-integration", *extra), run=lambda *a, **k: None)

    def test_existing_empty_row_gets_release_and_cargo_but_keeps_what_it_has(self):
        dl.update(self.root, lambda led: dl.new_train(led, "DL9-integration"))
        self.plan("--release-no", "7", "--cargo", "DL10:DL9-integration")
        t = self.ledger()["trains"][0]
        self.assertEqual((t["release_no"], [c["task"] for c in t["cargo"]], len(self.ledger()["trains"])),
                         (7, ["DL10"], 1))
        self.plan("--release-no", "8", "--cargo", "DL11:DL9-integration")
        t = self.ledger()["trains"][0]
        self.assertEqual((t["release_no"], [c["task"] for c in t["cargo"]]), (7, ["DL10"]))


def dl_args(*argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--branch", required=True)
    ap.add_argument("--release-no", type=int)
    ap.add_argument("--cargo", action="append")
    ap.add_argument("--phase", action="append")
    return ap.parse_args(list(argv))


if __name__ == "__main__":
    unittest.main()
