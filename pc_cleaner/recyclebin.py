"""Recycle Bin: size, empty, and restore items we sent there.

Restore reads the bin's own index files: for every deleted item Windows keeps
  $Recycle.Bin\\<SID>\\$I<id>.ext   header + original path
  $Recycle.Bin\\<SID>\\$R<id>.ext   the data
Moving $R back to the original path (and removing $I) is what Explorer's
"Restore" does.
"""
import ctypes
import os
import shutil
import struct
import subprocess
import winreg
from ctypes import wintypes


class SHQUERYRBINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong), ("i64NumItems", ctypes.c_longlong)]


def info():
    q = SHQUERYRBINFO()
    q.cbSize = ctypes.sizeof(q)
    r = ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(q))
    if r != 0:
        return 0, 0
    return int(q.i64Size), int(q.i64NumItems)


def empty():
    """Permanently empty the Recycle Bin on all drives. Returns True on success."""
    SHERB_NOCONFIRMATION, SHERB_NOPROGRESSUI, SHERB_NOSOUND = 1, 2, 4
    r = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, SHERB_NOCONFIRMATION | SHERB_NOPROGRESSUI | SHERB_NOSOUND)
    return r in (0, -2147418113)  # S_OK, or E_UNEXPECTED when already empty


# ------------------------------------------------------------ limits (Recycle Bin > Properties)
DRIVE_FIXED = 3
_EXPLORER = "Software\\Microsoft\\Windows\\CurrentVersion\\"


def _reg(root, key, name):
    try:
        with winreg.OpenKey(root, _EXPLORER + key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def _volume(path):
    """(mount point, drive type, volume GUID or None) of the drive that holds path."""
    k = ctypes.windll.kernel32
    mount = ctypes.create_unicode_buffer(1024)
    if not k.GetVolumePathNameW(ctypes.c_wchar_p(os.path.abspath(path)), mount, 1024):
        return None, 0, None
    name = ctypes.create_unicode_buffer(64)
    ok = k.GetVolumeNameForVolumeMountPointW(ctypes.c_wchar_p(mount.value), name, 64)
    guid = name.value[name.value.index("{"):name.value.index("}") + 1] if ok and "{" in name.value else None
    return mount.value, k.GetDriveTypeW(ctypes.c_wchar_p(mount.value)), guid


def limit(path):
    """Size of the Recycle Bin for this path's drive; 0 when deleting there is permanent."""
    mount, kind, guid = _volume(path)
    if kind != DRIVE_FIXED or not guid:
        return 0  # USB sticks, memory cards and network drives have no Recycle Bin
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        if _reg(root, "Policies\\Explorer", "NoRecycleFiles"):
            return 0
    key = "Explorer\\BitBucket\\Volume\\" + guid
    if _reg(winreg.HKEY_CURRENT_USER, key, "NukeOnDelete"):
        return 0  # "Don't move files to the Recycle Bin"
    mb = _reg(winreg.HKEY_CURRENT_USER, key, "MaxCapacity")
    if mb is None:  # never opened on this drive yet: Windows' default is about 5%
        return int(shutil.disk_usage(mount).total * 0.05)
    return mb * 1024 * 1024


def room(path):
    cap = limit(path)
    if not cap:
        return 0
    q = SHQUERYRBINFO()
    q.cbSize = ctypes.sizeof(q)
    r = ctypes.windll.shell32.SHQueryRecycleBinW(ctypes.c_wchar_p(_volume(path)[0]), ctypes.byref(q))
    # at least 1: "full" is not the same as "no Recycle Bin"
    return max(cap - (int(q.i64Size) if r == 0 else 0), 1)


_SID = None


def user_sid():
    global _SID
    if _SID is None:
        out = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], capture_output=True, text=True,
                             creationflags=0x08000000).stdout.strip()
        _SID = out.split(",")[-1].strip('"')
    return _SID


def _read_index(path):
    with open(path, "rb") as f:
        data = f.read()
    version = struct.unpack_from("<q", data, 0)[0]
    deleted = struct.unpack_from("<q", data, 16)[0]
    if version == 2:
        n = struct.unpack_from("<i", data, 24)[0]
        original = data[28:28 + n * 2].decode("utf-16-le").rstrip("\0")
    else:
        original = data[24:24 + 520].decode("utf-16-le").split("\0")[0]
    return original, deleted


def entries_for(original_path):
    """($I, $R, deleted-time) for bin items that came from original_path, newest first."""
    drive = os.path.splitdrive(os.path.abspath(original_path))[0] or "C:"
    folder = os.path.join(drive + "\\", "$Recycle.Bin", user_sid())
    found = []
    try:
        names = os.listdir(folder)
    except OSError:
        return found
    target = os.path.normcase(os.path.abspath(original_path))
    for n in names:
        if not n.startswith("$I"):
            continue
        ipath = os.path.join(folder, n)
        try:
            orig, deleted = _read_index(ipath)
        except (OSError, struct.error, UnicodeDecodeError):
            continue
        if os.path.normcase(orig) == target:
            rpath = os.path.join(folder, "$R" + n[2:])
            if os.path.exists(rpath):
                found.append((ipath, rpath, deleted))
    return sorted(found, key=lambda t: -t[2])


def missing(paths, since):
    """Which of these just-deleted paths have no entry in the bin. Only reads entries made after `since`."""
    want = {}
    for p in paths:
        want.setdefault(os.path.splitdrive(os.path.abspath(p))[0], {})[os.path.normcase(os.path.abspath(p))] = p
    lost = set()
    for drive, left in want.items():
        folder = os.path.join(drive + "\\", "$Recycle.Bin", user_sid())
        try:
            with os.scandir(folder) as it:
                new = [e.path for e in it if e.name.startswith("$I") and e.stat().st_mtime >= since - 5]
        except OSError:
            continue  # cannot look: do not claim anything is lost
        for ipath in new:
            try:
                orig = os.path.normcase(_read_index(ipath)[0])
            except (OSError, struct.error, UnicodeDecodeError):
                continue
            if os.path.exists(os.path.join(folder, "$R" + os.path.basename(ipath)[2:])):
                left.pop(orig, None)
        lost |= set(left.values())
    return lost


def restore(original_path):
    """Put the newest bin copy of original_path back. Returns 'ok', 'gone' or 'exists'."""
    if os.path.exists(original_path):
        return "exists"
    hits = entries_for(original_path)
    if not hits:
        return "gone"
    ipath, rpath, _ = hits[0]
    os.makedirs(os.path.dirname(original_path), exist_ok=True)
    os.rename(rpath, original_path)
    try:
        os.remove(ipath)
    except OSError:
        pass
    return "ok"
