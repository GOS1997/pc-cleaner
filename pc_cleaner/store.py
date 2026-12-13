"""Settings and history in ~/.pc-cleaner/ (%USERPROFILE%\\.pc-cleaner on Windows)."""
import json
import os
import time

from .rules import CATEGORIES

DIR = os.path.join(os.path.expanduser("~"), ".pc-cleaner")
SETTINGS = os.path.join(DIR, "settings.json")
HISTORY = os.path.join(DIR, "history.json")


def defaults():
    return dict(
        categories={c["id"]: c["default"] for c in CATEGORIES if c["pick"] == "auto"},
        disabled_apps={},      # category id -> [app names switched off]
        excluded=[],           # folders never touched
        min_age_days=1,        # temp files younger than this are kept
        lang="auto",           # "auto" (follow the OS), "zh" or "en"
        seen_intro=False,      # first-run notice shown and accepted
    )


def _read(path, fallback):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return fallback


def _write(path, data):
    os.makedirs(DIR, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, path)


def load_settings():
    s = defaults()
    saved = _read(SETTINGS, {})
    for k in s:
        if k in saved:
            if isinstance(s[k], dict):
                s[k].update(saved[k])
            else:
                s[k] = saved[k]
    return s


def save_settings(s):
    _write(SETTINGS, s)


def load_history():
    return _read(HISTORY, [])


def add_history(entry):
    h = load_history()
    entry["id"] = int(time.time() * 1000)
    entry["time"] = time.time()
    h.insert(0, entry)
    _write(HISTORY, h[:200])
    return entry


def update_history(entry_id, **changes):
    h = load_history()
    for e in h:
        if e.get("id") == entry_id:
            e.update(changes)
    _write(HISTORY, h)
