#!/usr/bin/env python3
"""Write CI step outputs and job summaries to the file the CI service names (DL522).

The service adapter names two environment variables (adapter.json `output_env`, `summary_env`).
For GitHub Actions they are GITHUB_OUTPUT and GITHUB_STEP_SUMMARY, the defaults here. Another
service sets DELIVERY_OUTPUT_ENV or DELIVERY_SUMMARY_ENV to the names its runner uses.
Text is appended as given, UTF-8. Python 3.8+, standard library only.
"""
from __future__ import annotations

import os

DEFAULT_OUTPUT_ENV = "GITHUB_OUTPUT"
DEFAULT_SUMMARY_ENV = "GITHUB_STEP_SUMMARY"


def output_env() -> str:
    return os.environ.get("DELIVERY_OUTPUT_ENV") or DEFAULT_OUTPUT_ENV


def summary_env() -> str:
    return os.environ.get("DELIVERY_SUMMARY_ENV") or DEFAULT_SUMMARY_ENV


def output_file():
    """The step output file path, or None when the variable is not set."""
    return os.environ.get(output_env())


def summary_file():
    """The job summary file path, or None when the variable is not set."""
    return os.environ.get(summary_env())


def _append(path, text: str) -> bool:
    if not path:
        return False
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(text)
    return True


def append_output(text: str) -> bool:
    """Append text to the step output file. False when no file is named. OSError is raised."""
    return _append(output_file(), text)


def append_summary(text: str) -> bool:
    """Append text to the job summary file. False when no file is named. OSError is raised."""
    return _append(summary_file(), text)
