"""Drives the real app window on fake files (Windows, needs a desktop session; about a minute):
    python tools/check_window.py

The home folder is a throw-away ~/.pc-cleaner-test-window. Files are really sent to the Recycle Bin and
restored; emptying the bin and opening other windows is switched off. Exists because a stale list on
screen once deleted a different file from the one that was ticked: only a window test catches that.
"""
import os
import shutil
import site
import sys
import threading
import time

REAL = os.path.expanduser("~")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = os.path.join(REAL, ".pc-cleaner-test-window")
D = os.path.join(H, "Downloads")
sys.path[:0] = [ROOT, site.getusersitepackages()]
ok = True


def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name, flush=True)
    ok &= bool(cond)


def write(rel, size, age=0):
    p = os.path.join(H, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(b"x" * size)
    t = time.time() - age * 86400
    os.utime(p, (t, t))


shutil.rmtree(H, ignore_errors=True)
for n, s, a in [("holiday.jpg", 300000, 10), ("notes.pdf", 800000, 400), ("essay &1'.docx", 50000, 40),
                ("marks.xlsx", 20000, 200), ("clip.mp4", 3000000, 90), ("readme.txt", 900, 0), ("setup.exe", 5000000, 60)]:
    write(os.path.join("Downloads", n), s, a)
write(r"AppData\Roaming\Discord\Cache\a", 700000)
write(r"AppData\Local\Temp\old.tmp", 400000, 9)
LOCAL, ROAMING = os.path.join(H, "AppData", "Local"), os.path.join(H, "AppData", "Roaming")
os.environ.update(USERPROFILE=H, LOCALAPPDATA=LOCAL, APPDATA=ROAMING, TEMP=LOCAL + r"\Temp", TMP=LOCAL + r"\Temp")

from pc_cleaner import safety  # noqa: E402
safety.downloads_folder = lambda: D
safety._shell_folder = lambda n: None
from pc_cleaner import cleaner, rules_windows, scanner, store, trash, user_files  # noqa: E402
rules_windows.downloads_folder = user_files.downloads_folder = safety.downloads_folder
scanner.find_leftovers = lambda: []
trash.info = lambda: (12345678, 3)


def never():
    raise RuntimeError("the Recycle Bin must not be emptied in a test")


trash.empty = never
cleaner.running_processes = lambda: set()
s = store.defaults()
s.update(lang="en", big_min_mb=1)
s["extras"].update(files=True)
store.save_settings(s)
import webview  # noqa: E402
from pc_cleaner import app  # noqa: E402


def drive():
    while not webview.windows:
        time.sleep(0.2)
    time.sleep(3)  # let the page load
    w = webview.windows[0]
    js = w.evaluate_js
    files = lambda: set(os.listdir(D))
    title = "document.getElementById('modal').classList.contains('hidden') ? '' : document.getElementById('mTitle').innerText"
    body = lambda: js("document.getElementById('mBody').innerText")
    row = lambda n: f"[...document.querySelectorAll('#dList .row')].find(r => r.innerText.includes({n!r}))"
    press = lambda i: js(f"document.querySelectorAll('#mBtns button')[{i}].click()")
    act = lambda: js("document.getElementById('actionBtn').click()")

    def until(code, want=True, sec=40):
        """Wait for a JS expression to be truthy (or falsy)."""
        end = time.time() + sec
        while time.time() < end:
            try:
                v = js(code)
                if bool(v) == want:
                    return v
            except Exception:
                pass
            time.sleep(0.2)
        raise TimeoutError(code)

    def scanned():
        until("!!R && document.getElementById('progress').classList.contains('hidden') && !document.getElementById('scanBtn').classList.contains('spin')")

    try:
        check("first-run notice shown", until(title) == "Before you start")
        press(0)
        scanned()

        # 1. the folder changes while the list is open, then Rescan
        js("openDetail('files')")
        js(row("clip.mp4") + ".click()")
        js("document.querySelector('#dKinds [data-k=excel]').click()")
        write(os.path.join("Downloads", "aaa new thesis.docx"), 1234)
        os.remove(os.path.join(D, "readme.txt"))
        js("document.getElementById('scanBtn').click()")
        time.sleep(1)
        scanned()
        check("rescan keeps the filter", js("[...document.querySelectorAll('#dList .l')].map(x => x.innerText).join()") == "marks.xlsx")
        js("document.querySelector('#dKinds [data-k=all]').click()")
        shown = js("[...document.querySelectorAll('#dList .l')].map(x => x.innerText)")
        check("rescan refreshes the open list", "aaa new thesis.docx" in shown and "readme.txt" not in shown)
        check("rescan keeps the ticks", js("document.querySelector('#dList .row.on .l').innerText") == "clip.mp4")
        js(row("clip.mp4") + ".click()")
        js(row("marks.xlsx") + ".click()")

        # 2. names are shown before anything goes, and Cancel means nothing goes
        before = files()
        act()
        check("asks first", until(title) == "Move 1 item to the Recycle Bin?" and "marks.xlsx" in body() and files() == before)
        press(1)
        time.sleep(1)
        check("Cancel deletes nothing", files() == before)
        act()
        until(title)
        press(0)
        until(f"({title}) === 'Moved to Recycle Bin'")
        check(f"only the ticked file went ({before - files()})", before - files() == {"marks.xlsx"})
        press(1)
        until(f"({title}) === 'Restore finished' || ({title}).startsWith('Restor')")
        check("restored", files() == before)
        press(0)
        time.sleep(1)
        scanned()

        # 3. even an out-of-date screen deletes what it shows
        js("openDetail('files')")
        write(os.path.join("Downloads", "aab.pdf"), 2222)
        js("window.keepR = R; window.oldAll = renderAll; renderAll = () => {}")
        js("startScan()")
        time.sleep(1)
        scanned()
        js("renderAll = window.oldAll; R = window.keepR")
        js(row("holiday.jpg") + ".click()")
        before = files()
        act()
        until(title)
        press(0)
        until(f"({title}) === 'Moved to Recycle Bin'")
        check(f"old screen: only the ticked file went ({before - files()})", before - files() == {"holiday.jpg"})
        press(1)
        until(f"({title}).startsWith('Restor')")
        press(0)
        time.sleep(1)
        scanned()

        # 4. the bin cannot take it: kept, and no permanent delete on offer
        for n, words in ((0, "no Recycle Bin"), (10, "no room")):
            trash.room = lambda p, n=n: n
            js("openDetail('files')")
            js(row("notes.pdf") + ".click()")
            act()
            until(title)
            press(0)
            until(f"({title}) === 'Nothing was deleted'")
            check(f"kept, with the reason ({words})", words in body() and "notes.pdf" in files()
                  and "ermanent" not in js("document.getElementById('mBtns').innerText"))
            press(0)
            time.sleep(1)
            scanned()
    except Exception as e:
        check(f"no errors ({e!r}; dialog: {js(title)!r})", False)
    finally:
        w.destroy()


threading.Thread(target=drive, daemon=True).start()
app.run()
import logging  # noqa: E402
logging.shutdown()
shutil.rmtree(H, ignore_errors=True)
print("\nALL PASS" if ok else "\nSOME FAILED")
sys.exit(0 if ok else 1)
