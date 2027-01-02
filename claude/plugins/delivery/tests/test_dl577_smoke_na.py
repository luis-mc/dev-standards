"""DL577: DL-18 'not applicable' setting (`smoke.required` false with a reason)."""
import io
import json
import unittest
from contextlib import redirect_stdout

from _helpers import L, make_root  # noqa: F401
import delivery_config as C
import delivery_doctor as D
import hook_stop as S
import hooklib as H
from test_recording import Args, seed, train, stub_gh, srun

OFF = {"smoke": {"required": False, "reason": "ships an installer, no production deploy"}}


def msgs(cfg_json):
    root = make_root(cfg_json)
    cfg = H.load_config(root)
    led = {"trains": [train(), train("T-2", pr=43)], "agents": []}
    return dict(S.check_trains(led, cfg, H.now(), grouped=True)), dict(S.check_trains(led, cfg, H.now()))


class SmokeOptOutTests(unittest.TestCase):
    def test_default_still_warns(self):
        for cfg in (None, {}, {"smoke": {"required": True}}):
            grouped, single = msgs(cfg)
            self.assertTrue(any(k.startswith("DL-18") for k in grouped))
            self.assertTrue(any(k.startswith("DL-18") for k in single))

    def test_opt_out_skips_the_warning(self):
        grouped, single = msgs(OFF)
        self.assertFalse(any("DL-18" in k or "smoke" in v for k, v in list(grouped.items()) + list(single.items())))
        self.assertTrue(any(k.startswith("DL-14") for k in grouped))   # other rules still run

    def test_smoke_command_says_not_applicable(self):
        root = make_root(OFF)
        seed(root, train())
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = L._cmd_smoke(root, Args(pr=42), run=lambda *a, **k: (1, ""))
        self.assertEqual(code, 0)
        self.assertIn("not applicable", buf.getvalue())
        self.assertIn("installer", buf.getvalue())
        self.assertIsNone(L.load(root)["trains"][0]["smoke"]["state"])

    def test_invalid_config_is_refused_and_keeps_the_warning(self):
        bad = ({"smoke": {"required": False}}, {"smoke": {"required": False, "reason": "  "}},
               {"smoke": {"required": "no", "reason": "x"}}, {"smoke": True})
        for cfg in bad:
            errors, _ = C.validate_config(cfg)
            self.assertTrue([e for e in errors if e.startswith("smoke")], cfg)
            self.assertTrue(C.smoke_required(cfg))
        self.assertEqual(C.validate_config(OFF)[0], [])
        self.assertEqual(C.validate_config({"smoke": {"required": True}})[0], [])

    def test_doctor_prints_the_reason_only_when_opted_out(self):
        self.assertIsNone(D.check_smoke(make_root(), {}))
        ok, detail = D.check_smoke(make_root(OFF), OFF)
        self.assertTrue(ok)
        self.assertIn("ships an installer", detail)


if __name__ == "__main__":
    unittest.main()
