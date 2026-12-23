"""Settings and history in ~/.pc-cleaner/ (%USERPROFILE%\\.pc-cleaner on Windows)."""
import json
import os
import threading
import time

from .rules import CATEGORIES, EXTRAS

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
        seen_intro=False,      # (v1.0-1.1) first-run notice accepted
        intro_version=0,       # version of the first-run notice the user accepted (shown again when it changes)
        extras={k: False for k in EXTRAS},  # optional features, off until the user switches them on
        search_folders=[],     # Find files: folders the person picked (empty = off, no index)
        # Ask AI (off): address and model; consent = the address the person agreed to send excerpts to. No key here (ai.py).
        ai=dict(on=False, url="http://127.0.0.1:11434/v1", model="", consent=""),
        big_min_mb=500,        # Large files: smallest size listed
    )


# The window calls Python from several threads, and Windows refuses to replace a file that another one is reading.
_LOCK = threading.RLock()


def _read(path, fallback):
    try:
        with _LOCK, open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return fallback


def _write(path, data):
    os.makedirs(DIR, exist_ok=True)
    tmp = path + ".tmp"
    with _LOCK:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        for last in (False,) * 20 + (True,):  # antivirus or backup may hold it for a moment
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if last:
                    raise
                time.sleep(0.05)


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
    s = {k: v for k, v in s.items() if k in defaults()}
    _write(SETTINGS, s)


def load_history():
    return _read(HISTORY, [])


def add_history(entry):
    with _LOCK:
        h = load_history()
        entry["id"] = int(time.time() * 1000)
        entry["time"] = time.time()
        h.insert(0, entry)
        _write(HISTORY, h[:200])
    return entry


def update_history(entry_id, **changes):
    with _LOCK:
        h = load_history()
        for e in h:
            if e.get("id") == entry_id:
                e.update(changes)
        _write(HISTORY, h)
