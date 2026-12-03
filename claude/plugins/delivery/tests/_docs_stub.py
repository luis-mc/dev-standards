"""A copy of the docs plugin scripts whose docs_check.py always passes (DL444).

join.py ends with `docs_check.py --strict` on a detached head. A join test that builds a toy repository
would fail that real check; these tests are about something else (the strip, the exit of the pre-PR steps).
`stub_docs_work()` returns the path of docs_work.py inside a temporary copy of the docs scripts, with a
stand-in docs_check.py that exits 0. Use it as LUISMC_DOCS_WORK.
"""
import atexit
import shutil
import tempfile
from pathlib import Path

DOCS_SCRIPTS = Path(__file__).resolve().parents[2] / "docs" / "scripts"
_KEEP = []


def stub_docs_work() -> str:
    tmp = Path(tempfile.mkdtemp(prefix="docs-stub-"))
    _KEEP.append(tmp)
    dest = tmp / "scripts"
    shutil.copytree(DOCS_SCRIPTS, dest, ignore=shutil.ignore_patterns("__pycache__"))
    (dest / "docs_check.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
    return str(dest / "docs_work.py")


@atexit.register
def _cleanup():
    for p in _KEEP:
        shutil.rmtree(p, ignore_errors=True)
