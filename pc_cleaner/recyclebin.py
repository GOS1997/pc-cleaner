"""Recycle Bin: size, empty, and restore items we sent there.

Restore reads the bin's own index files: for every deleted item Windows keeps
  $Recycle.Bin\\<SID>\\$I<id>.ext   header + original path
  $Recycle.Bin\\<SID>\\$R<id>.ext   the data
Moving $R back to the original path (and removing $I) is what Explorer's
"Restore" does.
"""
import ctypes
import os
import struct
import subprocess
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
