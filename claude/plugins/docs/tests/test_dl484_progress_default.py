#!/usr/bin/env python3
"""DL484 (D433): setup asks about the progress branch and writes progress_branch.enabled (R5.54).

Run:  PYTHONUTF8=1 python -I claude/plugins/docs/tests/test_dl484_progress_default.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'scripts'))
import project_artifacts as PA
import subprocess

REF = os.path.join(os.path.dirname(HERE), 'references')


def repo():
    d = tempfile.mkdtemp(prefix='dl484-')
    for a in (['init', '-q', '-b', 'main'], ['config', 'user.email', 't@t'], ['config', 'user.name', 't']):
        subprocess.run(['git', '-C', d, *a], check=True, capture_output=True)
    return d


def run(work, *argv):
    cwd = os.getcwd()
    os.chdir(work)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return PA.main(list(argv))
    finally:
        os.chdir(cwd)


def manifest(work):
    p = os.path.join(work, 'docs', 'project', 'manifest.json')
    with open(p, encoding='utf-8') as f:
        return json.load(f)


class ProgressDefault(unittest.TestCase):
    def test_setup_writes_true_on_yes(self):
        w = repo()
        self.assertEqual(run(w, 'init', '--project', 'demo', '--progress-branch', 'yes'), 0)
        self.assertIs(manifest(w)['progress_branch']['enabled'], True)

    def test_setup_writes_false_on_no(self):
        w = repo()
        self.assertEqual(run(w, 'init', '--project', 'demo', '--progress-branch', 'no'), 0)
        self.assertIs(manifest(w)['progress_branch']['enabled'], False)

    def test_nothing_written_when_flag_absent(self):
        w = repo()
        self.assertEqual(run(w, 'init', '--project', 'demo'), 0)
        self.assertNotIn('progress_branch', manifest(w))

    def test_existing_project_with_missing_key_stays_off(self):
        w = repo()
        run(w, 'init', '--project', 'demo')
        self.assertIs(PA.progress_enabled(manifest(w)), False)

    def test_setting_command_updates_existing_manifest(self):
        w = repo()
        run(w, 'init', '--project', 'demo')
        self.assertEqual(run(w, 'progress-setting', '--progress-branch', 'yes'), 0)
        self.assertIs(manifest(w)['progress_branch']['enabled'], True)
        self.assertEqual(run(w, 'progress-setting', '--progress-branch', 'no'), 0)
        self.assertIs(manifest(w)['progress_branch']['enabled'], False)

    def test_schema_default_is_false(self):
        with open(os.path.join(REF, 'manifest-schema.json'), encoding='utf-8') as f:
            s = json.load(f)
        self.assertIs(s['properties']['progress_branch']['properties']['enabled']['default'], False)


if __name__ == '__main__':
    unittest.main()
