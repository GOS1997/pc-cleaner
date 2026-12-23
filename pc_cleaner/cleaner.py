"""Delete what the user picked. Every single path is checked by safety.is_safe first."""
import os
import re
import subprocess
import time

from . import trash
from .safety import IS_WIN, is_safe
from .scanner import iter_files, safe_item


def _tok(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def running_processes():
    if not IS_WIN:
        out = subprocess.run(["ps", "-axo", "comm="], capture_output=True, text=True).stdout
        return {_tok(os.path.basename(line.strip())) for line in out.splitlines() if line.strip()}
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


# "trash" categories that may be deleted for good, if the user agrees, when the Recycle Bin cannot take them:
# only things that can be downloaded again. Files, installers and leftovers stay where they are instead.
PERMANENT_OK = {"models"}


def clean(items, allow_permanent=False, skip_apps=()):
    """Clean the given scanned items. Returns a result dict for the UI and history."""
    started = time.time()
    # freed = really gone from the disk; in_bin = moved to the Recycle Bin / Trash (space comes back when it is emptied)
    res = dict(freed=0, in_bin=0, deleted=0, skipped=0, trashed=[], too_big=[], lost=[], blocked=0, skipped_apps=list(skip_apps))
    room = {}  # drive -> bytes its Recycle Bin can still take (0: no bin there, or switched off)
    for it in items:
        if it["app"] in skip_apps:
            continue
        if it.get("delete") == "none" or not safe_item(it):  # list-only items are never deleted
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
            drive = os.path.splitdrive(os.path.abspath(it["path"]))[0].lower()
            if drive not in room:
                room[drive] = trash.room(it["path"])
            if it["size"] > room[drive]:
                can = it.get("cat") in PERMANENT_OK
                if not (allow_permanent and can):
                    res["too_big"].append(dict(id=it.get("id"), label=it["label"], size=it["size"], permanent=can,
                                               why="size" if room[drive] else "nobin"))
                    continue
                freed, sk = _delete_tree(it["path"], roots)
                res["freed"] += freed
                res["skipped"] += sk
                res["deleted"] += it["files"]
                continue
            try:
                where = trash.send(it["path"])
                room[drive] -= it["size"]
                res["in_bin"] += it["size"]  # counted in "trashed", not in "deleted"
                res["trashed"].append(dict(path=it["path"], label=it["label"], size=it["size"], where=where))
            except OSError:
                res["skipped"] += 1
        else:
            freed, sk = _delete_tree(it["path"], roots)
            res["freed"] += freed
            res["skipped"] += sk
    # Believe the bin, not the call: anything Windows deleted for good must not be offered for restore.
    lost = trash.missing([x["path"] for x in res["trashed"]], started) if res["trashed"] else set()
    for x in [x for x in res["trashed"] if x["path"] in lost]:
        res["trashed"].remove(x)
        res["in_bin"] -= x["size"]
        res["freed"] += x["size"]
        res["deleted"] += 1
        res["lost"].append(x["label"])
    return res
