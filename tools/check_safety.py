"""Safety and cleaning self-test (Windows and macOS). Run from the project folder:
    python tools/check_safety.py
Uses only throw-away folders ~/.pc-cleaner-test and ~/.pc-cleaner-test-protected (deleted at the end).
"""
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pc_cleaner import cleaner, trash  # noqa: E402
from pc_cleaner.safety import (APPSUP, CACHES, HOME, IS_MAC, LIB, LOCAL, PROGRAMDATA, ROAMING, TMP,  # noqa: E402
                               downloads_folder, is_safe, set_excluded)

ok = True
# A stand-in for a folder the user put in Settings > Excluded.
P = os.path.join(HOME, ".pc-cleaner-test-protected")
os.makedirs(P, exist_ok=True)
PF = os.path.join(P, "README.md")
with open(PF, "w") as fh:
    fh.write("keep me")
set_excluded([P])


def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name)
    ok &= bool(cond)


# 1. blocked places are never safe, even when passed as their own root
common = [os.path.join(HOME, "Documents", "a.txt"), os.path.join(HOME, "Desktop", "a"), os.path.join(HOME, "Pictures", "a"),
          PF, os.path.join(P, "x"), os.path.join(HOME, ".claude", "x"), os.path.join(HOME, "src", ".git", "objects", "a"),
          os.path.join(HOME, ".claude-b", "projects", "p", "s.jsonl"), os.path.join(HOME, ".claude-work", "x"),
          os.path.join(HOME, ".codex", "auth.json"), os.path.join(HOME, ".gemini", "antigravity", "x"),
          os.path.join(HOME, ".grok", "sessions", "x"), os.path.join(HOME, ".aws", "credentials")]
if IS_MAC:
    blocked = common + [
        "/System/Library/Caches/x", "/Library/Caches/x", "/Applications/Safari.app/x", "/usr/local/x", "/private/etc/x",
        os.path.join(HOME, "Movies", "a"), os.path.join(HOME, "Music", "a"),
        os.path.join(LIB, "Mobile Documents", "com~apple~CloudDocs", "a"), os.path.join(LIB, "CloudStorage", "x"),
        os.path.join(LIB, "Mail", "V10", "x"), os.path.join(LIB, "Messages", "chat.db"), os.path.join(LIB, "Keychains", "x"),
        os.path.join(APPSUP, "MobileSync", "Backup", "x"), os.path.join(LIB, "Containers", "com.foo", "x"),
        os.path.join(CACHES, "com.apple.Music", "x"), os.path.join(APPSUP, "com.apple.sharedfilelist", "x"),
        os.path.join(APPSUP, "Steam", "steamapps", "x"), os.path.join(APPSUP, "minecraft", "saves", "x"),
        os.path.join(HOME, ".Trash", "x"), os.path.join(LIB, "Preferences", "com.foo.plist"),
    ]
else:
    blocked = common + [
        r"C:\Windows\Temp\x", r"C:\Windows\System32\drivers", r"C:\Program Files\x", r"C:\Program Files (x86)\x",
        os.path.join(PROGRAMDATA, "Microsoft", "x"), os.path.join(LOCAL, "Steam", "htmlcache", "Cache", "a"),
        os.path.join(ROAMING, "PrismLauncher", "cache", "a"),
    ]
for p in blocked:
    check(f"blocked {p}", not is_safe(p, [os.path.dirname(p), os.path.dirname(os.path.dirname(p)), os.sep, "C:\\"]))

# 2. base folders are never deleted themselves
bases = [HOME, downloads_folder(), TMP, os.path.dirname(HOME)]
bases += [LIB, CACHES, APPSUP, "/"] if IS_MAC else [LOCAL, ROAMING, PROGRAMDATA, "C:\\"]
for p in bases:
    check(f"base kept {p}", not is_safe(p, [p, os.sep, "C:\\"]))

# 3. outside the allowed root is refused; allowed places inside roots pass
check("outside root", not is_safe(os.path.join(HOME, "x", "a"), [os.path.join(HOME, "y")]))
if IS_MAC:
    check("Mac temp file allowed (carve-out)", is_safe(os.path.join(TMP, "old.tmp"), [TMP]))
    check("Mac temp com.apple folder refused", not is_safe(os.path.join(TMP, "com.apple.x", "a"), [TMP]))
    check("Mac app cache allowed", is_safe(os.path.join(CACHES, "com.spotify.client", "a"), [os.path.join(CACHES, "com.spotify.client")]))

# 4. real cleaning in a throw-away folder with a link pointing at the excluded folder
T = os.path.join(HOME, ".pc-cleaner-test")
shutil.rmtree(T, ignore_errors=True)
cache = os.path.join(T, "App", "Cache")
os.makedirs(os.path.join(cache, "sub"))
for n in ("a.bin", os.path.join("sub", "b.bin")):
    with open(os.path.join(cache, n), "wb") as f:
        f.write(b"x" * 1000)
link = os.path.join(cache, "link")
if IS_MAC:
    os.symlink(P, link)
else:
    subprocess.run(["cmd", "/c", "mklink", "/J", link, P], capture_output=True)
check("link created", os.path.isdir(link))
check("link target refused", not is_safe(os.path.join(link, "README.md"), [cache]))
item = dict(label="t", app="T", path=cache, roots=[cache], mode="contents", procs=[], delete="direct", size=2000, files=2)
r = cleaner.clean([item])
check(f"contents cleaned (freed {r['freed']})", r["freed"] == 2000 and not os.path.exists(os.path.join(cache, "a.bin")))
check("cache folder kept", os.path.isdir(cache))
check("excluded folder untouched through link", os.path.exists(PF))

# 5. Recycle Bin / Trash + restore
f = os.path.join(T, "App", "old-setup.exe")
with open(f, "wb") as fh:
    fh.write(b"y" * 5000)
item = dict(label="old-setup.exe", app="T", path=f, roots=[os.path.join(T, "App")], mode="path", procs=[],
            delete="trash", size=5000, files=1)
r = cleaner.clean([item])
check("sent to Recycle Bin / Trash", not os.path.exists(f) and r["trashed"])
time.sleep(1)
res = trash.restore(f, r["trashed"][0].get("where") if r["trashed"] else None)
if IS_MAC and res == "denied":
    print("NOTE restore denied (no Full Disk Access): the app shows Put Back instead")
else:
    check(f"restored ({res})", res == "ok" and os.path.getsize(f) == 5000)

# 6. too big for the bin needs permission (Windows only: the Mac Trash has no size limit)
if not IS_MAC:
    if not os.path.exists(f):
        with open(f, "wb") as fh:
            fh.write(b"y" * 5000)
    item["size"] = 10 ** 15
    r = cleaner.clean([item])
    check("too big refused without permission", r["too_big"] and os.path.exists(f))

try:
    if IS_MAC:
        os.remove(link)
    else:
        os.rmdir(link)  # removes only the junction, not its target
except OSError:
    pass
check("excluded folder still there after test", os.path.exists(PF))
shutil.rmtree(T, ignore_errors=True)
shutil.rmtree(P, ignore_errors=True)
print("\nALL PASS" if ok else "\nSOME FAILED")
sys.exit(0 if ok else 1)
