"""File-only opt-in test for the hooks (DL619). Standard library only, no git call, no child process.

A project is adopted when it has docs/docs.json, .claude/artifacts.json or a record manifest in docs/project
or docs/artifacts. A hook that finds none exits before it imports anything heavy, runs git or writes a file.
"""
import os

MANIFEST_REL = 'manifest.json'


def find_root_by_files(start=None):
    """The nearest folder at or above `start` (default: cwd) that holds a `.git` entry, or None."""
    here = os.path.abspath(start or os.getcwd())
    while True:
        if os.path.exists(os.path.join(here, '.git')):
            return here
        up = os.path.dirname(here)
        if up == here:
            return None
        here = up


def is_adopted(root):
    for rel in (('docs', 'docs.json'), ('.claude', 'artifacts.json'),
                ('docs', 'project', MANIFEST_REL), ('docs', 'artifacts', MANIFEST_REL)):
        if os.path.isfile(os.path.join(root, *rel)):
            return True
    return False


def start_of(data):
    cwd = data.get('cwd') if isinstance(data, dict) else None
    return cwd if isinstance(cwd, str) and os.path.isdir(cwd) else None


def not_adopted(data):
    """True when the hook's repository (found by files) has not adopted the plugin. A folder outside any
    checkout reads as not adopted too: every hook needs a repository."""
    guess = find_root_by_files(start_of(data))
    return guess is None or not is_adopted(guess)
