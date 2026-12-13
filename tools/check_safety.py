"""Safety and cleaning self-test. Run from the project folder:
    python tools\\check_safety.py
Uses only throw-away folders %USERPROFILE%\\.pc-cleaner-test and .pc-cleaner-test-protected (deleted at the end).
"""
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pc_cleaner import cleaner, recyclebin  # noqa: E402
from pc_cleaner.safety import HOME, LOCAL, ROAMING, PROGRAMDATA, is_safe, downloads_folder, set_excluded  # noqa: E402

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
for p in [r"C:\Windows\Temp\x", r"C:\Windows\System32\drivers", r"C:\Program Files\x", r"C:\Program Files (x86)\x",
          os.path.join(HOME, "Documents", "a.txt"), os.path.join(HOME, "Desktop", "a"), os.path.join(HOME, "Pictures", "a"),
          PF, os.path.join(P, "x"), os.path.join(HOME, ".claude", "x"),
          os.path.join(PROGRAMDATA, "Microsoft", "x"), os.path.join(LOCAL, "Steam", "htmlcache", "Cache", "a"),
          os.path.join(ROAMING, "PrismLauncher", "cache", "a"), os.path.join(HOME, "src", ".git", "objects", "a")]:
    check(f"blocked {p}", not is_safe(p, [os.path.dirname(p), "C:\\"]))

# 2. base folders are never deleted themselves
for p in [HOME, LOCAL, ROAMING, PROGRAMDATA, downloads_folder(), os.environ["TEMP"], "C:\\", r"C:\Users"]:
    check(f"base kept {p}", not is_safe(p, [p, "C:\\"]))

# 3. outside the allowed root is refused
check("outside root", not is_safe(os.path.join(LOCAL, "Temp", "a"), [os.path.join(ROAMING, "x")]))

# 4. real cleaning in a throw-away folder with a junction pointing at the excluded folder
T = os.path.join(HOME, ".pc-cleaner-test")
shutil.rmtree(T, ignore_errors=True)
cache = os.path.join(T, "App", "Cache")
os.makedirs(os.path.join(cache, "sub"))
for n in ("a.bin", os.path.join("sub", "b.bin")):
    with open(os.path.join(cache, n), "wb") as f:
        f.write(b"x" * 1000)
subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(cache, "link"), P], capture_output=True)
check("junction created", os.path.isdir(os.path.join(cache, "link")))
check("junction target refused", not is_safe(os.path.join(cache, "link", "README.md"), [cache]))
item = dict(label="t", app="T", path=cache, roots=[cache], mode="contents", procs=[], delete="direct", size=2000, files=2)
r = cleaner.clean([item])
check(f"contents cleaned (freed {r['freed']})", r["freed"] == 2000 and not os.path.exists(os.path.join(cache, "a.bin")))
check("cache folder kept", os.path.isdir(cache))
check("excluded folder untouched through junction", os.path.exists(PF))

# 5. recycle bin + restore
f = os.path.join(T, "App", "old-setup.exe")
with open(f, "wb") as fh:
    fh.write(b"y" * 5000)
item = dict(label="old-setup.exe", app="T", path=f, roots=[os.path.join(T, "App")], mode="path", procs=[],
            delete="trash", size=5000, files=1)
r = cleaner.clean([item])
check("sent to Recycle Bin", not os.path.exists(f) and r["trashed"])
time.sleep(1)
check("restored from Recycle Bin", recyclebin.restore(f) == "ok" and os.path.getsize(f) == 5000)

# 6. too big for the bin needs permission
item["size"] = 10 ** 15
r = cleaner.clean([item])
check("too big refused without permission", r["too_big"] and os.path.exists(f))

try:
    os.rmdir(os.path.join(cache, "link"))  # removes only the junction, not its target
except OSError:
    pass
check("excluded folder still there after test", os.path.exists(PF))
shutil.rmtree(T, ignore_errors=True)
shutil.rmtree(P, ignore_errors=True)
print("\nALL PASS" if ok else "\nSOME FAILED")
sys.exit(0 if ok else 1)
