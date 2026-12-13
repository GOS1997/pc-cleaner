"""macOS Trash.

Without Full Disk Access macOS does not let apps look inside ~/.Trash, so:
  - size/count are unknown (-1, -1),
  - emptying is asked of Finder (macOS asks once to allow controlling Finder),
  - Restore may be refused ('denied'): then the user uses Finder's "Put Back".
"""
import os
import subprocess

TRASH = os.path.join(os.path.expanduser("~"), ".Trash")


def info():
    size = count = 0
    try:
        with os.scandir(TRASH) as it:
            entries = list(it)
    except FileNotFoundError:
        return 0, 0
    except OSError:  # "Operation not permitted": no Full Disk Access
        return -1, -1
    for e in entries:
        count += 1
        if e.name == ".DS_Store":
            count -= 1
            continue
        stack = [e]
        while stack:
            x = stack.pop()
            try:
                if x.is_symlink():
                    continue
                if x.is_dir(follow_symlinks=False):
                    with os.scandir(x.path) as it:
                        stack.extend(it)
                else:
                    size += x.stat(follow_symlinks=False).st_size
            except OSError:
                pass
    return size, count


def empty():
    r = subprocess.run(["osascript", "-e", 'tell application "Finder" to empty trash'],
                       capture_output=True, text=True)
    return r.returncode == 0


def send(path):
    """Move to the Trash the way Finder does; returns the path inside the Trash (or None)."""
    try:
        from Foundation import NSFileManager, NSURL  # pyobjc, installed with pywebview on macOS
        ok, where, err = NSFileManager.defaultManager().trashItemAtURL_resultingItemURL_error_(
            NSURL.fileURLWithPath_(path), None, None)
        if not ok:
            raise OSError(str(err))
        return where.path() if where is not None else None
    except ImportError:
        from send2trash import send2trash
        send2trash(path)
        return None


def restore(original, where):
    if os.path.exists(original):
        return "exists"
    if not where:
        return "denied"
    try:
        if not os.path.exists(where):
            os.listdir(TRASH)  # raises PermissionError when we may not look: then we cannot tell
            return "gone"
        os.makedirs(os.path.dirname(original), exist_ok=True)
        os.rename(where, original)
        return "ok"
    except PermissionError:
        return "denied"


def open_trash():
    subprocess.Popen(["open", TRASH])


def has_full_disk_access():
    """True when macOS lets us read protected places (probe: ~/Library/Safari, then the Trash)."""
    for p in (os.path.join(os.path.expanduser("~"), "Library", "Safari"), TRASH):
        try:
            os.listdir(p)
            return True
        except PermissionError:
            return False
        except OSError:
            continue
    return False


def open_full_disk_access_settings():
    subprocess.Popen(["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"])
