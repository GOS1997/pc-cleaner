"""Delete what the user picked. Every single path is checked by safety.is_safe first."""
import os
import re
import shutil
import subprocess

from send2trash import send2trash

from . import recyclebin
from .safety import is_link, is_safe
from .scanner import iter_files, safe_item


def _tok(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def running_processes():
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True,
                         creationflags=0x08000000).stdout
    return {_tok(os.path.splitext(line.split('","')[0].strip('"'))[0]) for line in out.splitlines() if line}


def running_apps(items):
    """Apps among `items` that are open now (their files are probably locked)."""
    procs = running_processes()
    hit = []
    for it in items:
        for p in it.get("procs", []):
            t = _tok(os.path.splitext(p)[0])
            if t and any(r == t or (len(t) >= 4 and r.startswith(t)) for r in procs):
                if it["app"] not in hit:
                    hit.append(it["app"])
                break
    return hit


def bin_room():
    """Rough free room in the Recycle Bin of C: (Windows' default limit is about 5% of the drive)."""
    total = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\").total
    used, _ = recyclebin.info()
    return max(int(total * 0.05) - used, 1024 ** 3)


def _remove_empty_dirs(root, roots):
    for dp, dn, fn in os.walk(root, topdown=False):
        if os.path.normcase(dp) == os.path.normcase(root):
            continue
        try:
            if not os.listdir(dp) and not os.path.islink(dp) and is_safe(dp, roots):
                os.rmdir(dp)
        except OSError:
            pass


def _delete_tree(path, roots):
    """Permanent delete, file by file, never following links. Returns (freed, skipped)."""
    freed = skipped = 0
    if os.path.isfile(path):
        try:
            s = os.path.getsize(path)
            os.remove(path)
            return s, 0
        except OSError:
            return 0, 1
    for f, s, _ in iter_files(dict(path=path)):
        if not is_safe(f, roots):
            skipped += 1
            continue
        try:
            os.remove(f)
            freed += s
        except OSError:
            skipped += 1
    _remove_empty_dirs(path, roots)
    try:
        if is_safe(path, roots):
            os.rmdir(path)
    except OSError:
        pass
    return freed, skipped


def clean(items, allow_permanent=False, skip_apps=()):
    """Clean the given scanned items. Returns a result dict for the UI and history."""
    res = dict(freed=0, deleted=0, skipped=0, trashed=[], too_big=[], blocked=0, skipped_apps=list(skip_apps))
    room = bin_room()
    for it in items:
        if it["app"] in skip_apps:
            continue
        if not safe_item(it):
            res["blocked"] += 1
            continue
        roots = it["roots"]
        if it["mode"] == "contents":
            for f, s, _ in iter_files(it, it.get("min_age", 0)):
                if not is_safe(f, roots):
                    res["blocked"] += 1
                    continue
                try:
                    os.remove(f)
                    res["freed"] += s
                    res["deleted"] += 1
                except OSError:
                    res["skipped"] += 1
            _remove_empty_dirs(it["path"], roots)
            continue
        # mode "path": the folder/file itself
        if it["delete"] == "trash":
            if it["size"] > room:
                if not allow_permanent:
                    res["too_big"].append(dict(id=it.get("id"), label=it["label"], size=it["size"]))
                    continue
                freed, sk = _delete_tree(it["path"], roots)
                res["freed"] += freed
                res["skipped"] += sk
                res["deleted"] += it["files"]
                continue
            try:
                send2trash(it["path"])
                room -= it["size"]
                res["freed"] += it["size"]
                res["deleted"] += it["files"]
                res["trashed"].append(dict(path=it["path"], label=it["label"], size=it["size"]))
            except OSError:
                res["skipped"] += 1
        else:
            freed, sk = _delete_tree(it["path"], roots)
            res["freed"] += freed
            res["skipped"] += sk
    return res
