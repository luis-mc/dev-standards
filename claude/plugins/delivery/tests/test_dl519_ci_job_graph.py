"""DL519 (D447): in every shipped ci.yml the slow jobs start at once. No slow job waits on the
lint/types job (`verify`) through `needs:`. Only the aggregate job reads `verify`."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "adapters" / "github-actions"
SLOW = {"integration", "e2e-shard"}
AGGREGATE = {"e2e", "carry-ok"}


def jobs(text):
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if m:
            cur = m.group(1)
            out[cur] = ""
        elif cur and line and not line.startswith(" "):
            cur = None
        elif cur:
            out[cur] += line + "\n"
    return out


def needs(body):
    m = re.search(r"^    needs:\s*(\[[^\]]*\]|\S+)", body, re.M)
    return re.findall(r"[A-Za-z0-9_-]+", m.group(1)) if m else []


class JobGraph(unittest.TestCase):
    def test_slow_jobs_do_not_wait_on_verify(self):
        seen = 0
        for track in ("ts", "go", "rust", "dotnet"):
            js = jobs((ROOT / track / "workflows" / "ci.yml").read_text(encoding="utf-8"))
            self.assertIn("verify", js, track)
            for name in SLOW & set(js):
                seen += 1
                self.assertNotIn("verify", needs(js[name]), track + "/" + name)
        self.assertGreaterEqual(seen, 4)

    def test_aggregate_reads_verify(self):
        for track in ("ts", "go", "rust", "dotnet"):
            js = jobs((ROOT / track / "workflows" / "ci.yml").read_text(encoding="utf-8"))
            agg = AGGREGATE & set(js)
            self.assertEqual(len(agg), 1, track)
            self.assertIn("verify", needs(js[agg.pop()]), track)


if __name__ == "__main__":
    unittest.main()
