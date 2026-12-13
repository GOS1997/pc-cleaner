"""Uninstall leftovers: AppData / ProgramData folders that match no installed program.

This is a guess, so the UI never pre-ticks these and they go to the Recycle Bin.
A folder is a candidate only if:
  - its name matches nothing we know is installed or running
    (registry Uninstall entries, Program Files folders, Start menu shortcuts,
     Store packages, running processes),
  - it is not on the skip list of Windows / runtime folders,
  - it was not changed in the last 30 days,
  - it is at least 1 MB.
"""
import os
import re
import time
try:
    import winreg  # Windows only; leftovers_mac.py reuses the thresholds and matches() below
except ImportError:
    winreg = None

from .safety import LOCAL, ROAMING, LOCALLOW, PROGRAMDATA, HOME, is_link, norm

MIN_SIZE = 1024 * 1024
MIN_IDLE_DAYS = 30

SKIP = {
    "microsoft", "windows", "packages", "temp", "programs", "comms", "connecteddevicesplatform", "d3dscache",
    "crashdumps", "package cache", "packagecache", "microsoft help", "nvidia", "nvidia corporation", "amd", "intel",
    "google", "mozilla", "python", "pip", "uv", "npm", "npm-cache", "yarn", "pnpm", "pnpm-cache", "nuget", "go-build",
    "history", "virtualstore", "publishers", "placeholdertilelogofolder", "squirreltemp", "elevateddiagnostics",
    "peerdistrepub", "ssh", "regid.1991-06.com.microsoft", "usoshared", "usoprivate", "softwaredistribution",
    "ssd", "desktop.ini", "application data", "identities", "media center programs", "github", "githubdesktop",
    "claude", "claude-cli-nodejs", "anthropicclaude", "cursor", "code", "pc-cleaner", "jetbrains", "docker",
    "mypackages", "fontcache", "iconcache", "apple", "apple computer", "adobe", "oracle", "java", "sun",
    "steam", "epic", "epicgameslauncher", "riot games", "battle.net", "blizzard entertainment", "ubisoft",
    "electronic arts", "ea desktop", "rockstar games", "xboxgames", "packagestaging", "winget", "chocolatey",
    "scoop", "dbg", "lowlevel", "windowsholographicdevices", "usb", "ssl", "certs", "dotnet", ".net", "deliveryoptimization",
}


def _tok(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def known_names():
    """Normalised names of everything that looks installed or running."""
    names = set()
    for hive, view in [(winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
                       (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
                       (winreg.HKEY_CURRENT_USER, 0)]:
        try:
            root = winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", 0,
                                  winreg.KEY_READ | view)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(root)[0]):
            try:
                sub = winreg.OpenKey(root, winreg.EnumKey(root, i))
            except OSError:
                continue
            for v in ("DisplayName", "Publisher", "InstallLocation", "DisplayIcon"):
                try:
                    val = winreg.QueryValueEx(sub, v)[0]
                except OSError:
                    continue
                if v in ("InstallLocation", "DisplayIcon") and val:
                    for part in re.split(r"[\\/]", val.strip('"').split(",")[0]):
                        names.add(_tok(os.path.splitext(part)[0]))
                else:
                    names.add(_tok(val))
                    names.update(_tok(w) for w in str(val).split())
    dirs = [os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
            os.path.join(LOCAL, "Programs"), os.path.join(LOCAL, "Packages")]
    start = [os.path.join(ROAMING, "Microsoft", "Windows", "Start Menu", "Programs"),
             os.path.join(PROGRAMDATA, "Microsoft", "Windows", "Start Menu", "Programs")]
    for d in dirs:
        try:
            for n in os.listdir(d):
                names.add(_tok(n))
                names.add(_tok(n.split("_")[0].split(".")[-1]))  # Store: Publisher.App_hash
        except (OSError, TypeError):
            pass
    for d in start:
        for dp, dn, fn in os.walk(d):
            for n in dn + fn:
                names.add(_tok(os.path.splitext(n)[0]))
    try:
        import subprocess
        out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True,
                             creationflags=0x08000000).stdout
        for line in out.splitlines():
            names.add(_tok(os.path.splitext(line.split('","')[0].strip('"'))[0]))
    except OSError:
        pass
    return {n for n in names if len(n) >= 3}


def matches(folder, known):
    f = _tok(folder)
    if len(f) < 3:
        return True  # too short to judge: treat as known
    for k in known:
        if f == k or (len(f) >= 4 and f in k) or (len(k) >= 4 and k in f):
            return True
    return False


def find_leftovers():
    known = known_names()
    out = []
    now = time.time()
    # LocalLow is left out: it is mostly game saves (Unity games).
    for base in (ROAMING, LOCAL, PROGRAMDATA):
        try:
            entries = list(os.scandir(base))
        except OSError:
            continue
        for e in entries:
            try:
                if not e.is_dir(follow_symlinks=False) or is_link(e):
                    continue
            except OSError:
                continue
            name = e.name
            if name.lower() in SKIP or name.startswith((".", "{", "$")) or name.lower().startswith("microsoft"):
                continue
            if matches(name, known):
                continue
            out.append(dict(label=f"{name}  ({os.path.basename(base)})", app=os.path.basename(base), path=e.path,
                            roots=[base], mode="path", procs=[], patterns=None, top_only=False,
                            min_idle=now - MIN_IDLE_DAYS * 86400))
    return out
