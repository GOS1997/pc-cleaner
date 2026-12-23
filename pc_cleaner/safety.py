"""Safety: what may never be deleted, and the check run before every delete.

Two layers:
1. Allow-list: a path may only be deleted if it is inside one of the scan's
   own roots (the folders a category looks in).
2. Block-list: even inside a root, these places are never touched
   (system, personal files, game folders, code and notes).
Both are checked on the *resolved* path, so a link or junction that points
somewhere else is judged by where it really goes.

Works on Windows and macOS; the OS-specific places are at the bottom.
"""
import os
import sys

IS_WIN = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"
if IS_WIN:
    import winreg

HOME = os.path.expanduser("~")
SEP = os.sep
# Windows places (harmless strings on a Mac, where they never exist).
LOCAL = os.environ.get("LOCALAPPDATA", os.path.join(HOME, "AppData", "Local"))
ROAMING = os.environ.get("APPDATA", os.path.join(HOME, "AppData", "Roaming"))
LOCALLOW = os.path.join(HOME, "AppData", "LocalLow")
PROGRAMDATA = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
WINDIR = os.environ.get("WINDIR", r"C:\Windows")
# macOS places.
LIB = os.path.join(HOME, "Library")
CACHES = os.path.join(LIB, "Caches")
APPSUP = os.path.join(LIB, "Application Support")
TMP = os.environ.get("TEMP") if IS_WIN else (os.environ.get("TMPDIR") or "/tmp")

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
# Includes the home folders of AI tools (chats, memory, logins) and of cloud/dev credentials.
BLOCKED_NAMES = {".git", ".svn", ".hg", ".ssh", ".gnupg", ".codex", ".gemini", ".grok", ".copilot", ".aws", ".azure",
                 ".kube", ".docker"}
# Folder names starting with these are never touched: every Claude config folder (.claude, .claude-work, ...),
# and on macOS Apple's own folders (com.apple.*), outside the carve-outs below.
BLOCKED_PREFIXES = (".claude",) + (("com.apple.",) if IS_MAC else ())


def norm(path):
    """Resolved, lower-case absolute path (follows links and junctions).
    Lower-case on the Mac too: its disks are case-insensitive by default."""
    p = os.path.realpath(os.path.abspath(path))
    return os.path.normcase(p) if IS_WIN else p.lower()


def is_inside(path, root):
    """True if norm'd path equals root or is below it (both already norm'd)."""
    return path == root or path.startswith(root.rstrip(SEP) + SEP)


def _shell_folder(guid_or_name):
    if not IS_WIN:
        return None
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
    if not IS_WIN:
        return os.path.join(APPSUP, "Steam")
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam")
        val, _ = winreg.QueryValueEx(key, "SteamPath")
        return val
    except OSError:
        return None


def app_dir():
    """Folder the app runs from (the install folder, or the .app bundle, when packaged)."""
    if getattr(sys, "frozen", False):
        d = os.path.dirname(sys.executable)
        if IS_MAC and ".app" + SEP in d:
            d = d[:d.index(".app" + SEP) + 4]
        return d
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blocked_roots():
    """Folders that are never touched, nor anything inside them."""
    roots = [os.path.join(HOME, ".pc-cleaner"), app_dir(), _steam_path()]
    if IS_WIN:
        roots += [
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
        ]
        for name in ("Personal", "Desktop", "My Pictures", "My Video", "My Music"):
            roots.append(_shell_folder(name))
    else:
        roots += ["/System", "/Library", "/Applications", "/usr", "/bin", "/sbin", "/private", "/opt",
                  "/Volumes", "/cores", "/etc", "/var",
                  os.path.join(HOME, "Applications"),
                  os.path.join(HOME, "Documents"), os.path.join(HOME, "Desktop"),
                  os.path.join(HOME, "Pictures"), os.path.join(HOME, "Movies"), os.path.join(HOME, "Music"),
                  os.path.join(HOME, "Public"), os.path.join(HOME, "Sites"),
                  os.path.join(LIB, "Mobile Documents"),       # iCloud Drive
                  os.path.join(LIB, "CloudStorage"),           # OneDrive / Google Drive / Dropbox
                  os.path.join(LIB, "Keychains"), os.path.join(LIB, "Mail"), os.path.join(LIB, "Messages"),
                  os.path.join(LIB, "Photos"), os.path.join(LIB, "Calendars"), os.path.join(LIB, "Safari"),
                  os.path.join(LIB, "Preferences"), os.path.join(LIB, "Accounts"), os.path.join(LIB, "Cookies"),
                  os.path.join(LIB, "Containers"), os.path.join(LIB, "Group Containers"),
                  os.path.join(LIB, "Daemon Containers"),
                  os.path.join(APPSUP, "MobileSync"),          # iPhone backups
                  os.path.join(APPSUP, "AddressBook"), os.path.join(APPSUP, "CallHistoryDB"),
                  os.path.join(APPSUP, "Knowledge"), os.path.join(APPSUP, "CloudDocs"),
                  os.path.join(APPSUP, "FileProvider"),
                  os.path.join(HOME, ".Trash")]               # only emptied through Finder
    return {norm(r) for r in roots if r}


def carve_outs():
    """Places inside a blocked area that a category may still clean (macOS only):
    the user's own temp folder sits under /private/var, Safari's web cache under
    Containers/com.apple.Safari."""
    if not IS_MAC:
        return set()
    return {norm(p) for p in (
        TMP,
        os.path.join(CACHES, "com.apple.Safari", "WebKitCache"),
        os.path.join(LIB, "Containers", "com.apple.Safari", "Data", "Library", "Caches", "com.apple.Safari",
                     "WebKitCache"),
    ) if p}


_BLOCKED = None
_CARVE = set()
_EXCLUDED = set()
_NEVER = None


def _never_itself():
    """Base folders whose contents may be cleaned but which are never deleted themselves."""
    global _NEVER
    if _NEVER is None:
        base = [HOME, os.path.dirname(HOME), downloads_folder(), TMP, os.path.join(HOME, ".cache")]
        if IS_WIN:
            base += [LOCAL, ROAMING, LOCALLOW, PROGRAMDATA, os.path.dirname(LOCAL), os.path.join(LOCAL, "Temp")]
        else:
            base += [LIB, CACHES, APPSUP, os.path.join(LIB, "Logs"), os.path.join(LIB, "Developer"),
                     os.path.join(LIB, "Developer", "Xcode"), os.path.join(HOME, ".npm"), "/"]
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
    global _BLOCKED, _CARVE
    if _BLOCKED is None:
        _BLOCKED = blocked_roots()
        _CARVE = carve_outs()
    try:
        p = norm(path)
    except (OSError, ValueError):
        return False
    # Must sit strictly inside an allowed root, or be the item itself
    # (an item root is passed as its own allowed root for "delete contents").
    if not any(is_inside(p, norm(r)) for r in allowed_roots):
        return False
    # Never a drive root, a folder right below it, or a well-known base folder itself.
    depth = len([x for x in p.split(SEP) if x])
    if depth <= 2 or p in _never_itself():
        return False
    for b in _EXCLUDED:
        if is_inside(p, b) or is_inside(b, p):
            return False
    # Inside a carve-out (Mac temp folder, Safari web cache): only the part below it is judged.
    carve = next((c for c in _CARVE if is_inside(p, c) and p != c), None)
    if carve:
        rest = p[len(carve):]
    else:
        rest = p
        for b in _BLOCKED:
            if is_inside(p, b):
                return False
        # The reverse: never delete a folder that *contains* a blocked place.
        for b in _BLOCKED:
            if is_inside(b, p):
                return False
    parts = [x for x in rest.split(SEP) if x]
    if set(parts) & GAME_NAMES or set(parts) & BLOCKED_NAMES:
        return False
    if BLOCKED_PREFIXES and any(x.startswith(BLOCKED_PREFIXES) for x in parts):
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
