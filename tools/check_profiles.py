"""Different kinds of users, faked in throw-away home folders (Windows and macOS):
    python tools/check_profiles.py

Each profile runs the real scanner in a child process whose home folder, AppData and
temp folder point into ~/.pc-cleaner-test-profiles/<profile>. Checks goals G1 (only what
exists is shown), G2 (protected places refused), G3/G4 (Recycle Bin + honest numbers).
Everything is deleted at the end.
"""
import json
import os
import shutil
import site
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(os.path.expanduser("~"), ".pc-cleaner-test-profiles")
IS_MAC = sys.platform == "darwin"
MB = 1024 * 1024
ok = True


def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name)
    ok &= bool(cond)


def write(path, size=1000, age_days=0):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"x" * size)
    if age_days:
        t = time.time() - age_days * 86400
        os.utime(path, (t, t))
    return path


# ------------------------------------------------------------------ child: scan inside a fake home
CHILD = r'''
import json, os, sys
sys.path.insert(0, sys.argv[1])
dl = sys.argv[2]
from pc_cleaner import safety
safety.downloads_folder = lambda: dl
safety._shell_folder = lambda name: None
from pc_cleaner import rules, user_files, scanner, cleaner, trash
for m in (rules, user_files, sys.modules.get("pc_cleaner.rules_windows"), sys.modules.get("pc_cleaner.rules_mac")):
    if m is not None and hasattr(m, "downloads_folder"):
        m.downloads_folder = lambda: dl
from pc_cleaner.store import defaults
s = defaults()
s.update(json.loads(sys.argv[3]))
r = scanner.scan(s)
out = dict(home=safety.HOME, cats={})
for c in r["categories"]:
    out["cats"][c["id"]] = dict(off=c["off"], items=[dict(label=i["label"], app=i["app"], path=i["path"], size=i["size"])
                                                      for i in c["items"]])
probe = json.loads(sys.argv[4])
out["safe"] = {p: safety.is_safe(p, [os.path.dirname(p), safety.HOME]) for p in probe.get("safe", [])}
# clean test: one Downloads file (to the bin) and one Large file (must be refused)
if probe.get("clean"):
    items = {i["label"]: i for c in r["categories"] for i in c["items"]}
    a, b = items.get(probe["clean"][0]), items.get(probe["clean"][1])
    res = cleaner.clean([x for x in (a, b) if x])
    back = trash.restore(a["path"], res["trashed"][0].get("where")) if res["trashed"] else "none"
    out["clean"] = dict(freed=res["freed"], in_bin=res["in_bin"], blocked=res["blocked"], restored=back,
                        a_back=os.path.exists(a["path"]), b_kept=bool(b) and os.path.exists(b["path"]))
# a file added after the scan must not change what an old id means; nothing of the user's is deleted for good
if probe.get("ids"):
    old = {i["label"]: i["id"] for c in r["categories"] for i in c["items"] if c["id"] == "files"}
    open(os.path.join(dl, "aaa-new.pdf"), "wb").write(b"n" * 2500)
    r2 = scanner.scan(s)
    now = {i["id"]: i for c in r2["categories"] for i in c["items"]}
    out["ids"] = all(now[v]["label"] == k for k, v in old.items()) and len(now) == sum(len(c["items"]) for c in r2["categories"])
    it = now[old["notes.pdf"]]
    real = trash.room
    keep = {}
    for why, n in (("nobin", 0), ("size", 10)):
        trash.room = lambda p, n=n: n
        res = cleaner.clean([it], allow_permanent=True)
        keep[why] = os.path.exists(it["path"]) and [x["why"] for x in res["too_big"]] == [why] and not res["freed"]
    trash.room = real
    out["keep"] = keep
    if safety.IS_WIN:
        from pc_cleaner import recyclebin as rb
        reg = rb._reg
        def fake(**v):
            rb._reg = lambda root, key, name: v.get(name)
            x = rb.room(it["path"]); rb._reg = reg
            return x
        out["bin"] = dict(off=fake(NukeOnDelete=1), policy=fake(NoRecycleFiles=1), tiny=fake(MaxCapacity=1), unset=fake() > 1,
                          real=rb.room(it["path"]), lost=len(rb.missing([os.path.join(dl, "never-sent.txt")], 0)))
print("JSON" + json.dumps(out))
'''


def run(name, home, downloads, settings, probe=None):
    env = dict(os.environ, HOME=home, USERPROFILE=home, TMPDIR=os.path.join(home, "tmp"),
               TEMP=os.path.join(home, "AppData", "Local", "Temp"), TMP=os.path.join(home, "AppData", "Local", "Temp"),
               LOCALAPPDATA=os.path.join(home, "AppData", "Local"), APPDATA=os.path.join(home, "AppData", "Roaming"),
               PYTHONIOENCODING="utf-8",
               # the fake home hides Python's per-user packages (send2trash): point at them directly
               PYTHONPATH=os.pathsep.join(filter(None, [site.getusersitepackages(), os.environ.get("PYTHONPATH")])))
    for k in ("OneDrive", "OneDriveConsumer", "OneDriveCommercial", "HF_HOME", "OLLAMA_MODELS"):
        env.pop(k, None)
    os.makedirs(env["TEMP"], exist_ok=True)
    os.makedirs(env["TMPDIR"], exist_ok=True)
    p = subprocess.run([sys.executable, "-c", CHILD, ROOT, downloads, json.dumps(settings), json.dumps(probe or {})],
                       env=env, capture_output=True, text=True, encoding="utf-8")
    line = next((x for x in p.stdout.splitlines() if x.startswith("JSON")), None)
    if not line:
        print(p.stdout[-2000:], p.stderr[-3000:])
        check(f"{name}: scan ran", False)
        return None
    return json.loads(line[4:])


def labels(r, cat):
    return {i["label"] for i in r["cats"][cat]["items"]}


EXTRAS_ON = dict(extras=dict(files=True, big=True, apps=False), big_min_mb=1)
# Categories that only look inside the home folder: an empty home must show nothing there.
HOME_ONLY = ["browser", "app", "ai_app", "dev", "models", "installers", "files", "big"] + ([] if IS_MAC else ["shader"])

shutil.rmtree(BASE, ignore_errors=True)

# 1. Ordinary user, no AI tools, nothing installed in the home folder ---------------------------
h = os.path.join(BASE, "plain")
for d in ("Documents", "Desktop", "Pictures", "Downloads"):
    os.makedirs(os.path.join(h, d), exist_ok=True)
r = run("plain", h, os.path.join(h, "Downloads"), EXTRAS_ON)
if r:
    check("plain: scanner used the fake home", os.path.normcase(r["home"]) == os.path.normcase(h))
    empty = [c for c in HOME_ONLY if c in r["cats"] and r["cats"][c]["items"]]
    check(f"plain: no tool names shown when nothing is installed {empty or ''}", not empty)
    r2 = run("plain-off", h, os.path.join(h, "Downloads"), {})
    check("plain: optional tools off by default", r2 and all(r2["cats"][c]["off"] for c in ("files", "big")))

# 2. Student with a messy Downloads folder ----------------------------------------------------------
h = os.path.join(BASE, "student")
dl = os.path.join(h, "Downloads")
files = {"photo.jpg": 0, "notes.pdf": 400, "essay.docx": 40, "marks.xlsx": 200, "talk.pptx": 0, "clip.mp4": 0,
         "readme.txt": 0}
for n, age in files.items():
    write(os.path.join(dl, n), 2000, age)
write(os.path.join(dl, "setup.exe" if not IS_MAC else "setup.dmg"), 3000)
write(os.path.join(dl, "half.crdownload"), 3000)
write(os.path.join(h, "Documents", "thesis-video.mp4"), 2 * MB)
write(os.path.join(h, "Documents", "small.txt"), 1000)
write(os.path.join(h, "Documents", "repo", ".git", "pack.bin"), 2 * MB)
write(os.path.join(h, "Documents", "proj", ".venv", "lib", "torch.dll"), 2 * MB)
r = run("student", h, dl, EXTRAS_ON, probe=dict(clean=["notes.pdf", "thesis-video.mp4"], ids=True))
if r:
    kinds = {i["app"] for i in r["cats"]["files"]["items"]}
    check(f"student: all 7 file types found ({sorted(kinds)})", kinds == {"photo", "pdf", "word", "excel", "ppt", "video", "other"})
    check("student: installer not counted twice", not any(x.startswith("setup.") for x in labels(r, "files"))
          and any(x.startswith("setup.") for x in labels(r, "installers")))
    check("student: unfinished download left out", "half.crdownload" not in labels(r, "files"))
    check(f"student: large files = thesis only ({labels(r, 'big')})", labels(r, "big") == {"thesis-video.mp4"})
    c = r.get("clean", {})
    check(f"student: Downloads file went to the bin, counted as in_bin not freed ({c})",
          c.get("in_bin") == 2000 and c.get("freed") == 0)
    check(f"student: restored from the bin ({c.get('restored')})", c.get("restored") == "ok" and c.get("a_back"))
    check("student: Large file refused and still there", c.get("blocked") == 1 and c.get("b_kept"))
    check("student: an id from an older scan still means the same file", r.get("ids"))
    check(f"student: own file kept when the bin cannot take it ({r.get('keep')})", r.get("keep") == dict(nobin=True, size=True))
    if not IS_MAC:
        b = r.get("bin", {})
        check(f"student: Recycle Bin off / off by policy / tiny / default read right ({b})",
              b.get("off") == 0 and b.get("policy") == 0 and 1 <= b.get("tiny", 0) <= MB and b.get("unset"))
        check("student: a file missing from the bin is noticed", b.get("lost") == 1)

# 3. AI tool user (Claude, Codex, Antigravity/Gemini, Grok) -------------------------------------------
h = os.path.join(BASE, "ai")
secret = [os.path.join(h, ".claude", "projects", "p", "s.jsonl"), os.path.join(h, ".claude", "projects", "p", "memory", "m.md"),
          os.path.join(h, ".claude-work", "settings.json"), os.path.join(h, ".codex", "sessions", "2026", "r.jsonl"),
          os.path.join(h, ".codex", "auth.json"), os.path.join(h, ".gemini", "antigravity", "brain", "x", "a.md"),
          os.path.join(h, ".grok", "sessions", "s", "chat_history.jsonl")]
for p in secret:
    write(p, 5000)
cache = os.path.join(h, "Library", "Application Support", "Claude", "Cache") if IS_MAC \
    else os.path.join(h, "AppData", "Roaming", "Claude", "Cache")
write(os.path.join(cache, "data_1"), 5000)
r = run("ai", h, os.path.join(h, "Downloads"), EXTRAS_ON, probe=dict(safe=secret))
if r:
    paths = [i["path"] for c in r["cats"].values() for i in c["items"]]
    leaked = [p for p in paths if any(x in p.lower() for x in (".claude", ".codex", ".gemini", ".grok"))]
    check(f"ai: no AI tool folder offered for cleaning {leaked or ''}", not leaked)
    check("ai: every chat, memory, login and settings file refused by safety", not any(r["safe"].values()))
    check("ai: installed AI app's cache is found (only because it exists)", len(r["cats"]["ai_app"]["items"]) == 1)

# 4. Downloads moved outside the home folder, and an excluded folder ------------------------------------
h = os.path.join(BASE, "moved")
dl = os.path.join(BASE, "other-drive", "My Downloads")
write(os.path.join(dl, "scan.pdf"), 2000)
ex = os.path.join(h, "Documents", "Private")
write(os.path.join(ex, "big-private.mov"), 2 * MB)
write(os.path.join(h, "Documents", "big-public.mov"), 2 * MB)
r = run("moved", h, dl, dict(EXTRAS_ON, excluded=[ex]))
if r:
    check("moved: files found in the moved Downloads folder", labels(r, "files") == {"scan.pdf"})
    check(f"moved: excluded folder left out of Large files ({labels(r, 'big')})", labels(r, "big") == {"big-public.mov"})

shutil.rmtree(BASE, ignore_errors=True)
print("\nALL PASS" if ok else "\nSOME FAILED")
sys.exit(0 if ok else 1)
