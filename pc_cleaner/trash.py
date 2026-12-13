"""Recycle Bin (Windows) / Trash (macOS): one interface for the rest of the app.

  info()            (size, count); (-1, -1) when the OS does not let us look
  empty()           True on success (permanent)
  send(path)        move to the bin/Trash; returns where it went (Mac) or None
  restore(orig, where)  'ok', 'gone', 'exists' or 'denied' (Mac without Full Disk Access)
  room()            bytes that still fit before Windows would delete permanently
"""
import os
import shutil

from .safety import IS_MAC

if IS_MAC:
    from . import trash_mac as _impl
else:
    from . import recyclebin as _impl


def info():
    return _impl.info()


def empty():
    return _impl.empty()


def send(path):
    if IS_MAC:
        return _impl.send(path)
    from send2trash import send2trash
    send2trash(path)
    return None


def restore(original, where=None):
    if IS_MAC:
        return _impl.restore(original, where)
    return _impl.restore(original)


def room():
    if IS_MAC:
        return 1 << 62  # the Mac Trash has no size limit
    # Windows' default Recycle Bin limit is about 5% of the drive.
    total = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").total
    used, _ = _impl.info()
    return max(int(total * 0.05) - used, 1024 ** 3)
