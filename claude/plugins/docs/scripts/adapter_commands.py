"""DL521: the host command words the hooks match, read from `adapters/<service>/commands.json`.

The service is config `ci.service` (default github-actions). The file is read once per process.
A missing or broken file gives the github-actions table, then an empty table (the hooks allow).
The docs plugin keeps an equal copy of this file; a test keeps them equal. Zero model tokens.
"""
import json
import os

DEFAULT_SERVICE = 'github-actions'
KEYS = ('pr_group', 'pr_create', 'pr_ready', 'pr_merge', 'pr_edit', 'pr_checks', 'run_watch', 'run_cancel', 'api')
_CACHE = {}


def adapters_dir():
    env = os.environ.get('DELIVERY_ADAPTERS_DIR')
    if env:
        return env
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'adapters')


def service_of(cfg):
    ci = cfg.get('ci') if isinstance(cfg, dict) else None
    name = ci.get('service') if isinstance(ci, dict) else None
    return name if isinstance(name, str) and name and os.path.basename(name) == name else DEFAULT_SERVICE


def _read(service):
    try:
        with open(os.path.join(adapters_dir(), service, 'commands.json'), encoding='utf-8') as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _clean(data):
    out = {k: [str(w) for w in data[k]] for k in KEYS if isinstance(data.get(k), list)}
    progs = data.get('programs')
    out['programs'] = [str(p).lower() for p in progs] if isinstance(progs, list) else []
    out['cancel_api_re'] = data.get('cancel_api_re') if isinstance(data.get('cancel_api_re'), str) else ''
    return out


def load(service=DEFAULT_SERVICE):
    """The command table of a service: {key: [words]}, 'programs' (lower case) and 'cancel_api_re'."""
    key = (adapters_dir(), service)
    if key not in _CACHE:
        data = _read(service) or (_read(DEFAULT_SERVICE) if service != DEFAULT_SERVICE else None)
        _CACHE[key] = _clean(data or {})
    return _CACHE[key]


def for_config(cfg):
    return load(service_of(cfg))


def words(table, key):
    """The words of one command; [] when the adapter has none (nothing then matches)."""
    return table.get(key) or []


def starts_with(tokens, table, key):
    """True when the tokens begin with the command `key` (case-insensitive, as hooklib.starts_with)."""
    w = words(table, key)
    return bool(w) and len(tokens) >= len(w) and [x.lower() for x in tokens[:len(w)]] == [x.lower() for x in w]


def is_program(table, name):
    return os.path.basename(name).lower() in table.get('programs', [])
