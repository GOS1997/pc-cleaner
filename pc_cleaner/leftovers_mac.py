"""Uninstall leftovers on macOS: Application Support folders that match no installed app.

A guess, like on Windows: never pre-ticked, ticked folders go to the Trash.
Known = names, bundle ids and executables of every .app in the Applications
folders, Homebrew packages, and running processes.
"""
import os
import plistlib
import re
import subprocess
import time

from .leftovers import MIN_IDLE_DAYS, MIN_SIZE, matches  # noqa: F401  (same thresholds as Windows)
from .safety import APPSUP, HOME, is_link

APP_DIRS = ["/Applications", "/Applications/Utilities", os.path.join(HOME, "Applications"),
            "/System/Applications", "/System/Applications/Utilities", "/System/Library/CoreServices",
            "/Applications/Setapp"]
BREW = ["/opt/homebrew/Cellar", "/opt/homebrew/Caskroom", "/usr/local/Cellar", "/usr/local/Caskroom"]

SKIP = {
    "apple", "addressbook", "callhistorydb", "callhistorytransactions", "clouddocs", "crashreporter", "dock",
    "knowledge", "mobilesync", "syncservices", "fileprovider", "icloud", "icdd", "animoji", "accessibility",
    "applemediaservices", "askpermission", "contextstoreagent", "dmfmanager", "familysettings", "networkserviceproxy",
    "quick look", "quicklook", "siri", "sharedlibrary", "ilifemediabrowser", "photos", "facetime", "mail", "notes",
    "messages", "safari", "music", "tv", "podcasts", "books", "maps", "news", "stocks", "home", "shortcuts",
    "videosubscriptionsd", "com.apple.sharedfilelist", "com.apple.backgroundtaskmanagementagent", "audio",
    "caches", "logs", "crash reports", "diagnostics", "default", "storekit", "screentime", "screen time",
    "google", "mozilla", "firefox", "microsoft", "steam", "minecraft", "claude", "cursor", "code", "pc-cleaner",
    "pc cleaner", "jetbrains", "docker", "python", "pip", "uv", "npm", "node", "homebrew", "github", "zoom.us",
    "epic", "epicgameslauncher", "battle.net", "blizzard", "openemu", "dolphin", "prismlauncher", "curseforge",
}


def _tok(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _apps():
    for d in APP_DIRS:
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        for e in entries:
            if e.name.endswith(".app"):
                yield e.path
            elif e.is_dir(follow_symlinks=False):  # e.g. /Applications/Adobe Photoshop 2025/*.app
                try:
                    for sub in os.scandir(e.path):
                        if sub.name.endswith(".app"):
                            yield sub.path
                except OSError:
                    pass


def known_names():
    names = set()
    for app in _apps():
        names.add(_tok(os.path.splitext(os.path.basename(app))[0]))
        try:
            with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
                info = plistlib.load(f)
        except (OSError, ValueError, plistlib.InvalidFileException):
            continue
        for k in ("CFBundleIdentifier", "CFBundleName", "CFBundleExecutable", "CFBundleDisplayName"):
            v = info.get(k)
            if isinstance(v, str):
                names.add(_tok(v))
                if k == "CFBundleIdentifier":
                    names.update(_tok(p) for p in v.split(".")[1:] if len(p) >= 4)
    for d in BREW:
        try:
            names.update(_tok(n) for n in os.listdir(d))
        except OSError:
            pass
    try:
        out = subprocess.run(["ps", "-axo", "comm="], capture_output=True, text=True).stdout
        names.update(_tok(os.path.basename(x.strip())) for x in out.splitlines())
    except OSError:
        pass
    return {n for n in names if len(n) >= 3}


def find_leftovers():
    known = known_names()
    out = []
    now = time.time()
    try:
        entries = list(os.scandir(APPSUP))
    except OSError:
        return out
    for e in entries:
        try:
            if not e.is_dir(follow_symlinks=False) or is_link(e):
                continue
        except OSError:
            continue
        name = e.name
        low = name.lower()
        if low in SKIP or name.startswith((".", "com.apple.")) or low.startswith("apple"):
            continue
        if matches(name, known):
            continue
        out.append(dict(label=f"{name}  (Application Support)", app="Application Support", path=e.path,
                        roots=[APPSUP], mode="path", procs=[], patterns=None, top_only=False,
                        min_idle=now - MIN_IDLE_DAYS * 86400))
    return out
