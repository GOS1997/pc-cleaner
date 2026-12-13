"""Safety: what may never be deleted, and the check run before every delete.

Two layers:
1. Allow-list: a path may only be deleted if it is inside one of the scan's
   own roots (the folders a category looks in).
2. Block-list: even inside a root, these places are never touched
   (system, personal files, game folders, code and notes).
Both are checked on the *resolved* path, so a link or junction that points
somewhere else is judged by where it really goes.
"""
import os
import sys
import winreg

HOME = os.path.expanduser("~")
LOCAL = os.environ.get("LOCALAPPDATA", os.path.join(HOME, "AppData", "Local"))
ROAMING = os.environ.get("APPDATA", os.path.join(HOME, "AppData", "Roaming"))
LOCALLOW = os.path.join(HOME, "AppData", "LocalLow")
PROGRAMDATA = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
WINDIR = os.environ.get("WINDIR", r"C:\Windows")

# Folder names that mark game libraries: any path containing one is blocked.
GAME_NAMES = {
    "steam", "steamapps", "steamlibrary", "epic games", "epicgameslauncher",
    "riot games", "riot client", "battle.net", "blizzard entertainment",
    "xboxgames", "ubisoft game launcher", "ea games", "electronic arts",
    "gog galaxy", "rockstar games", "minecraft", ".minecraft", "hoyoplay",
    "genshin impact", "wuthering waves", "prismlauncher", "multimc", "curseforge",
    "modrinthapp", "atlauncher", "dolphin emulator", "yuzu", "ryujinx", "pcsx2", "rpcs3", "retroarch",
}
# Folder names that are never deleted wherever they appear.
BLOCKED_NAMES = {".git", ".svn", ".hg", ".ssh", ".gnupg", ".claude", ".claude-b"}


def norm(path):
    """Resolved, lower-case absolute path (follows links and junctions)."""
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def is_inside(path, root):
    """True if norm'd path equals root or is below it (both already norm'd)."""
    return path == root or path.startswith(root.rstrip("\\") + "\\")


def _shell_folder(guid_or_name):
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
        val, _ = winreg.QueryValueEx(key, guid_or_name)
        return os.path.expandvars(val)
    except OSError:
        return None


def downloads_folder():
    return _shell_folder("{374DE290-123F-4565-9164-39C4925E467B}") or os.path.join(HOME, "Downloads")


def _steam_path():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
        val, _ = winreg.QueryValueEx(key, "SteamPath")
        return val
    except OSError:
        return None


def app_dir():
    """Folder the app runs from (the install folder when packaged)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blocked_roots():
    """Folders that are never touched, nor anything inside them."""
    roots = [
        WINDIR,
        os.environ.get("ProgramFiles", r"C:\Program Files"),
        os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
        os.environ.get("ProgramW6432", r"C:\Program Files"),
        os.path.join(PROGRAMDATA, "Microsoft"),
        os.path.join(HOME, "Documents"), os.path.join(HOME, "Desktop"),
        os.path.join(HOME, "Pictures"), os.path.join(HOME, "Videos"),
        os.path.join(HOME, "Music"), os.path.join(HOME, "OneDrive"),
        os.environ.get("OneDrive"), os.environ.get("OneDriveConsumer"),
        os.environ.get("OneDriveCommercial"),
        os.path.join(HOME, ".pc-cleaner"),
        app_dir(),  # this app's own files
        _steam_path(),
    ]
    for name in ("Personal", "Desktop", "My Pictures", "My Video", "My Music"):
        roots.append(_shell_folder(name))
    return {norm(r) for r in roots if r}


_BLOCKED = None
_EXCLUDED = set()
_NEVER = None


def _never_itself():
    """Base folders whose contents may be cleaned but which are never deleted themselves."""
    global _NEVER
    if _NEVER is None:
        base = [HOME, os.path.dirname(HOME), LOCAL, ROAMING, LOCALLOW, PROGRAMDATA,
                os.path.dirname(LOCAL), downloads_folder(), os.environ.get("TEMP"),
                os.path.join(LOCAL, "Temp"), os.path.join(HOME, ".cache")]
        _NEVER = {norm(b) for b in base if b}
    return _NEVER


def set_excluded(paths):
    """User's own excluded folders (from Settings)."""
    global _EXCLUDED
    _EXCLUDED = {norm(p) for p in paths if p}


def is_safe(path, allowed_roots):
    """True only if `path` may be deleted.

    allowed_roots: the category's own folders (plain paths).
    """
    global _BLOCKED
    if _BLOCKED is None:
        _BLOCKED = blocked_roots()
    try:
        p = norm(path)
    except (OSError, ValueError):
        return False
    # Must sit strictly inside an allowed root, or be the item itself
    # (an item root is passed as its own allowed root for "delete contents").
    if not any(is_inside(p, norm(r)) for r in allowed_roots):
        return False
    # Never a drive root, a folder right below it, or a well-known base folder itself.
    if len(p.rstrip("\\").split("\\")) <= 2 or p in _never_itself():
        return False
    for b in _BLOCKED | _EXCLUDED:
        if is_inside(p, b):
            return False
    # The reverse: never delete a folder that *contains* a blocked place.
    for b in _BLOCKED | _EXCLUDED:
        if is_inside(b, p):
            return False
    parts = set(p.split("\\"))
    if parts & GAME_NAMES or parts & BLOCKED_NAMES:
        return False
    return True


def is_link(entry):
    """os.DirEntry that is a symlink or junction: never followed, never deleted."""
    try:
        if entry.is_symlink():
            return True
        return bool(getattr(entry, "is_junction", lambda: False)())
    except OSError:
        return True
