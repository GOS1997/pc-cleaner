"""Find and measure everything. Reads only: nothing here deletes."""
import fnmatch
import hashlib
import os
import shutil
import time

from . import trash
from .rules import CATEGORIES, FINDERS, MIN_SIZE, find_leftovers
from .user_files import find_big
from .safety import BLOCKED_NAMES, BLOCKED_PREFIXES, GAME_NAMES, IS_WIN, is_link, is_safe, set_excluded


def iter_files(item, min_age_days=0):
    """Yield (path, size, mtime) of the files an item would delete. Never follows links."""
    cutoff = time.time() - min_age_days * 86400 if min_age_days else None
    pats = item.get("patterns")
    root = item["path"]
    if os.path.isfile(root):
        try:
            st = os.stat(root)
            yield root, st.st_size, st.st_mtime
        except OSError:
            pass
        return
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                entries = list(it)
        except OSError:
            continue
        for e in entries:
            try:
                if is_link(e):
                    continue
                if e.is_dir(follow_symlinks=False):
                    low = e.name.lower()
                    if low in BLOCKED_NAMES or low in GAME_NAMES or (BLOCKED_PREFIXES and low.startswith(BLOCKED_PREFIXES)):
                        continue  # never deleted, so not counted either
                    if not item.get("top_only"):
                        stack.append(e.path)
                    continue
                if not e.is_file(follow_symlinks=False):
                    continue  # sockets, pipes, devices: never touched
                if pats and not any(fnmatch.fnmatch(e.name.lower(), p) for p in pats):
                    continue
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if cutoff and st.st_mtime > cutoff:
                continue
            yield e.path, st.st_size, st.st_mtime


def safe_item(it):
    """Is this item allowed at all? For "contents" items the folder itself is kept,
    so what must be safe is a file inside it."""
    probe = os.path.join(it["path"], "_probe") if it["mode"] == "contents" else it["path"]
    return is_safe(probe, it["roots"])


def measure(item, min_age_days=0):
    size = files = 0
    newest = 0.0
    for _, s, m in iter_files(item, min_age_days):
        size += s
        files += 1
        newest = max(newest, m)
    return size, files, newest


def set_ids(cat_id, items):
    """Give every item an id made from what it is, not from its position in the list: the screen may still
    show an older scan, and an id must never come to mean another file."""
    seen = {}
    for it in items:
        key = "|".join((os.path.normcase(it.get("path") or ""), it.get("mode") or "", it["app"], it["label"]))
        h = hashlib.sha1(key.encode("utf-8", "surrogatepass")).hexdigest()[:16]
        seen[h] = seen.get(h, 0) + 1
        it["id"] = f"{cat_id}:{h}" + (f":{seen[h]}" if seen[h] > 1 else "")


def scan(settings, progress=lambda text, frac: None):
    """Return a dict: categories (with items), bin, disk, time."""
    set_excluded(settings.get("excluded", []))
    min_age = settings.get("min_age_days", 1)
    cats = []
    n = len(CATEGORIES)
    for i, c in enumerate(CATEGORIES):
        progress(c["id"], i / n)  # the UI turns the id into text
        cat = {k: c[k] for k in ("id", "name", "color", "icon", "default", "pick", "delete", "short", "help")}
        cat.update(extra=bool(c.get("extra")), view=bool(c.get("view")), off=False)
        cat["enabled"] = settings["categories"].get(c["id"], False) if c["pick"] == "auto" else False
        disabled = set(settings.get("disabled_apps", {}).get(c["id"], []))
        items = []
        if c.get("extra") and not settings.get("extras", {}).get(c["id"]):
            # optional feature switched off: not scanned at all
            cat.update(off=True, size=0, files=0, items=[], apps=[])
            cats.append(cat)
            continue
        if c.get("view"):
            # listed only (Large files, Apps): no safety check needed because nothing can be deleted
            raw = (find_big(settings.get("big_min_mb", 500) * 1024 * 1024, settings.get("excluded", []))
                   if c["id"] == "big" else FINDERS[c["id"]]())
            set_ids(c["id"], raw)
            for it in raw:
                if c["id"] == "apps":
                    size, files, newest = it.get("app_size", 0), 0, it.get("last_used", 0)
                else:
                    size, files, newest = measure(it)
                it.update(cat=c["id"], size=size, files=files, newest=newest, min_age=0,
                          delete="none", checked=False)
                items.append(it)
            if c["id"] == "apps":  # longest unused first; unknown ones last
                items.sort(key=lambda x: (x["newest"] == 0, x["newest"], -x["size"]))
            else:
                items.sort(key=lambda x: -x["size"])
            cat.update(items=items, size=sum(x["size"] for x in items), files=sum(x["files"] for x in items),
                       apps=sorted({x["app"] for x in items}))
            cats.append(cat)
            continue
        if c["id"] == "bin":
            size, count = trash.info()
            # -1: the Mac does not let us look inside the Trash (no Full Disk Access)
            cat.update(size=max(size, 0), files=max(count, 0), unknown=size < 0, items=[], apps=[])
            cats.append(cat)
            continue
        raw = find_leftovers() if c["id"] == "leftovers" else FINDERS[c["id"]]()
        set_ids(c["id"], raw)
        for it in raw:
            if not safe_item(it):
                continue  # blocked place (game, personal, excluded): never shown
            age = min_age if c.get("aged") else 0
            size, files, newest = measure(it, age)
            if c["id"] == "leftovers":
                if size < MIN_SIZE or newest > it["min_idle"]:
                    continue
            if size == 0:
                continue
            it.update(cat=c["id"], size=size, files=files, newest=newest,
                      min_age=age, delete=c["delete"])
            it["checked"] = bool(cat["enabled"] and it["app"] not in disabled)
            items.append(it)
        items.sort(key=lambda x: -x["size"])
        cat["items"] = items
        cat["size"] = sum(x["size"] for x in items)
        cat["files"] = sum(x["files"] for x in items)
        cat["apps"] = sorted({x["app"] for x in items})
        cats.append(cat)
    progress("done", 1.0)
    du = shutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\" if IS_WIN else "/")
    return dict(categories=cats, disk=dict(total=du.total, used=du.used, free=du.free), time=time.time())
