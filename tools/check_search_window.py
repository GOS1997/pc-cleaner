"""Drives the Find files page and Ask AI (with a fake AI on this computer) in the real app window on fake files (Windows, needs a desktop session; under a minute):
    python tools/check_search_window.py [folder for screenshots]

The home folder is a throw-away ~/pc-cleaner-test-search. One fake file is really sent to the Recycle Bin and restored.
Opening files and folders is only recorded, never done.
"""
import http.server
import json
import os
import shutil
import site
import sys
import threading
import time
import webbrowser
import zipfile

REAL = os.path.expanduser("~")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = os.path.join(REAL, "pc-cleaner-test-search")
D, DOCS = os.path.join(H, "Downloads"), os.path.join(H, "Documents")
SHOTS = sys.argv[1] if len(sys.argv) > 1 else None
sys.path[:0] = [ROOT, site.getusersitepackages()]
ok = True


def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name, flush=True)
    ok &= bool(cond)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


shutil.rmtree(H, ignore_errors=True)
write(os.path.join(DOCS, "Year 2", "膝關節 notes.txt"), "前十字韌帶手術後的復康計劃。\n第一週：減少腫脹，恢復伸直。")
write(os.path.join(D, "復康 <b>handout</b>.txt".replace("<b>", "(").replace("</b>", ")")), "Exercise handout <script>alert(1)</script> knee")
write(os.path.join(D, "setup knee.exe"), "MZ")
write(os.path.join(D, "aaa.txt"), "nothing")
write(os.path.join(H, "AppData", "Local", "Temp", "x.tmp"), "x")
with zipfile.ZipFile(os.path.join(DOCS, "Knee essay.docx"), "w") as z:
    z.writestr("word/document.xml", "<w:p><w:t>Return to sport after ACL surgery: a review of rehab 復康</w:t></w:p>")
LOCAL, ROAMING = os.path.join(H, "AppData", "Local"), os.path.join(H, "AppData", "Roaming")
os.environ.update(USERPROFILE=H, LOCALAPPDATA=LOCAL, APPDATA=ROAMING, TEMP=LOCAL + r"\Temp", TMP=LOCAL + r"\Temp")

from pc_cleaner import cleaner, finder, rules_windows, safety, scanner, store, trash, user_files  # noqa: E402
safety.downloads_folder = lambda: D
for m in (finder, rules_windows, user_files):
    m.downloads_folder = safety.downloads_folder
safety._shell_folder = lambda n: None
scanner.find_leftovers = lambda: []
trash.info = lambda: (0, 0)


def never():
    raise RuntimeError("the Recycle Bin must not be emptied in a test")


trash.empty = never
cleaner.running_processes = lambda: set()
s = store.defaults()
s.update(lang="en", intro_version=99)
store.save_settings(s)
import webview  # noqa: E402
from pc_cleaner import app  # noqa: E402

opened, shown = [], []
asked = []


class FakeAI(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, data):
        raw = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.reply(dict(data=[dict(id="tiny-model")]))

    def do_POST(self):
        m = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["messages"]
        asked.append(m[1]["content"])
        if m[0]["content"].startswith("You turn"):
            out = dict(words=["復康"])
        else:
            rows = json.loads(m[1]["content"].split("\nFiles:\n")[1])
            out = dict(files=[dict(n=x["n"], why="第一週計劃 <img src=x onerror=window.hacked=1>") for x in rows if "韌帶" in x["excerpt"]])
        time.sleep(0.8)
        self.reply(dict(choices=[dict(message=dict(content=json.dumps(out)))]))


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeAI)
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.startfile = opened.append
pages = []
webbrowser.open = pages.append
app.Api.open_folder = lambda self, p: shown.append(p)


def shot(name):
    if not SHOTS:
        return
    import ctypes
    from PIL import Image
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    for f in (u.FindWindowW, u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject):
        f.restype = ctypes.c_void_p
    hwnd = ctypes.c_void_p(webview.windows[0].native.Handle.ToInt64())
    r = (ctypes.c_long * 4)()
    u.GetClientRect(hwnd, r)
    w, h = r[2], r[3]
    dc = ctypes.c_void_p(u.GetDC(None))
    mem = ctypes.c_void_p(g.CreateCompatibleDC(dc))
    bmp = ctypes.c_void_p(g.CreateCompatibleBitmap(dc, w, h))
    g.SelectObject(mem, bmp)
    u.PrintWindow(hwnd, mem, 3)
    head = (ctypes.c_uint32 * 10)(40, w, (-h) & 0xFFFFFFFF, 1 | 32 << 16)
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mem, bmp, 0, h, buf, head, 0)
    Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1).save(os.path.join(SHOTS, name + ".png"))


def drive():
    while not webview.windows:
        time.sleep(0.2)
    time.sleep(3)
    w = webview.windows[0]
    js = w.evaluate_js
    title = "document.getElementById('modal').classList.contains('hidden') ? '' : document.getElementById('mTitle').innerText"
    names = "[...document.querySelectorAll('#sList .fcard .l')].map(x => x.innerText).join('|')"
    press = lambda i: js(f"document.querySelectorAll('#mBtns button')[{i}].click()")
    act = lambda n, a: js(f"[...document.querySelectorAll('#sList .fcard')].find(x => x.innerText.includes({n!r})).querySelector('.acts [data-act={a}]').click()")
    text = lambda i: js(f"document.getElementById({i!r}).innerText")

    def until(code, sec=25):
        end = time.time() + sec
        while time.time() < end:
            try:
                v = js(code)
                if v:
                    return v
            except Exception:
                pass
            time.sleep(0.15)
        raise TimeoutError(code)

    def ask(q):
        js(f"document.getElementById('sInput').value = {q!r}; document.getElementById('sInput').dispatchEvent(new Event('input'))")
        until(f"F.q === {q!r}")

    try:
        until("!!R")
        js("document.querySelector('.tab[data-view=search]').click()")
        until("document.querySelectorAll('#sFolderList [data-folder]').length === 2")
        check("off at first: no folders, no index", not os.path.exists(finder.DB) and js("document.getElementById('sBox').classList.contains('hidden')"))
        shot("1-start")
        for i in (0, 1):
            js(f"document.querySelectorAll('#sFolderList [data-folder]')[{i}].click()")
            until(f"S.search_folders.length === {i + 1}")
        until("F.state && !F.state.running && F.state.files === 5")
        check("folders saved", len(store.load_settings()["search_folders"]) == 2)
        js("document.getElementById('sManage').click()")
        ask("復康")
        got = js(names).split("|")
        check(f"finds by name, text and Word ({got})", sorted(got) == sorted(["復康 (handout).txt", "膝關節 notes.txt", "Knee essay.docx"]) and got[0].startswith("復康"))
        check("words are marked", js("document.querySelectorAll('#sList .snip mark').length") >= 2)
        shot("2-results")
        act("Knee essay", "open")
        time.sleep(0.6)
        check("Open opens that file", [os.path.basename(p) for p in opened] == ["Knee essay.docx"])
        act("notes.txt", "preview")
        until(title)
        check("preview shows the text", "第一週" in text("mBody"))
        shot("3-preview")
        press(2)
        ask("knee")
        got = js(names)
        check("a program has no Open button", "setup knee.exe" in got and not js("[...document.querySelectorAll('#sList .fcard')].find(x => x.innerText.includes('setup knee')).querySelector('[data-act=open]')"))
        check("file text cannot become page code", js("document.querySelectorAll('#sList script').length") == 0)
        check("Recycle Bin only for Downloads", js("[...document.querySelectorAll('#sList .fcard')].filter(x => x.querySelector('[data-act=bin]')).length") == 2)
        before = set(os.listdir(D))
        act("setup knee", "bin")
        until(title)
        check("names the file first", "setup knee.exe" in text("mBody") and set(os.listdir(D)) == before)
        press(1)
        time.sleep(0.5)
        check("Cancel deletes nothing", set(os.listdir(D)) == before)
        act("setup knee", "bin")
        until(title)
        press(0)
        until(f"({title}) === 'Moved to Recycle Bin'")
        check("only that file went", before - set(os.listdir(D)) == {"setup knee.exe"})
        press(1)
        until(f"({title}).startsWith('Restor')")
        check("restored", set(os.listdir(D)) == before)
        press(0)
        time.sleep(1)
        until("document.getElementById('progress').classList.contains('hidden')")
        js("S.lang = 'zh'; api.save_settings(S); setLang()")
        time.sleep(1.2)

        # Ask AI: off at first, set up in Settings, asks before anything is sent
        ask("邊啲檔案講膝關節復康？")
        js("document.getElementById('sAsk').click()")
        until(f"({title}) === '問 AI'")
        press(0)
        until("view === 'settings'")
        js("document.getElementById('aiOn').click()")
        until("!document.getElementById('aiConf').classList.contains('hidden') && document.getElementById('aiUrl').value")
        js("document.querySelector('#aiPresets [data-p=claude]').click()")
        until("document.querySelector('#aiPresets .active')?.dataset.p === 'claude' && document.getElementById('aiUrl').value === 'https://api.anthropic.com/v1'")
        js("document.querySelector('#aiLinks [data-page=key]').click()")
        time.sleep(0.4)
        check("service button fills the address and links to its key page", pages == ["https://platform.claude.com/keys/api-keys"] and js("S.ai.model") == "")
        js("document.getElementById('aiSec').scrollIntoView()")
        time.sleep(0.4)
        shot("5a-ai-services")
        js(f"document.getElementById('aiUrl').value = 'http://127.0.0.1:{srv.server_port}/v1'; document.getElementById('aiConnect').click()")
        until("S.ai.model === 'tiny-model'")
        time.sleep(0.5)
        js("document.getElementById('aiSec').scrollIntoView()")
        time.sleep(0.5)
        shot("5-ai-settings")
        js("show('search')")
        js("document.getElementById('sAsk').click()")
        until(f"({title}).includes('AI')")
        check("asks before sending", asked == [] and f"127.0.0.1:{srv.server_port}" in text("mBody"))
        shot("6-ai-consent")
        press(1)
        time.sleep(0.4)
        check("Cancel sends nothing", asked == [])
        js("document.getElementById('sAsk').click()")
        until(f"({title}).includes('AI')")
        press(0)
        until("document.getElementById('aiLine')")
        until("F.ai && !F.ai.running")
        until("document.querySelector('#sList .ai-head')")
        check(f"shows the AI's pick ({js(names)})", js(names) == "膝關節 notes.txt")
        check("the reason is plain text", "<img" in js("document.querySelector('#sList .why').innerText") and not js("window.hacked"))
        shot("7-ai-answer")
        act("notes.txt", "open")
        time.sleep(0.4)
        check("Open works from the answer", os.path.basename(opened[-1]) == "膝關節 notes.txt")
        js("document.getElementById('aiMore').click()")
        until("document.querySelectorAll('#sList .fcard').length === 3")
        n = len(asked)
        js("runSearch()")
        time.sleep(0.5)
        check("the answer stays, nothing is asked again", js("!!document.querySelector('#sList .why')") and len(asked) == n)
        js("document.getElementById('aiSent').click()")
        until(title)
        check("what was sent is shown", "韌帶" in js("document.querySelector('#mBody textarea').value"))
        press(0)
        ask("復康")
        shot("4-chinese")
        js("document.querySelectorAll('#rankChips .chipbtn').length")
        js("show('ranking')")
        time.sleep(0.3)
        js("document.querySelector('#rankChips [data-f=safe]').click()")
        check("Biggest filter still works", js("document.querySelector('#rankChips .active').dataset.f") == "safe")
        js("show('search')")
        time.sleep(0.5)
        js("document.getElementById('sDelete').click()")
        until(title)
        press(0)
        until("S.search_folders.length === 0")
        check("index and folders gone", not os.path.exists(finder.DB) and store.load_settings()["search_folders"] == [])
    except Exception as e:
        shot("error")
        check(f"no errors ({e!r}; dialog: {js(title)!r})", False)
    finally:
        w.destroy()


threading.Thread(target=drive, daemon=True).start()
app.run()
import logging  # noqa: E402
logging.shutdown()
with open(os.path.join(app.LOG_DIR, "app.log"), encoding="utf-8") as f:
    log = f.read()
check("no errors in the log" + ("\n" + log[-1500:] if "Traceback" in log else ""), "Traceback" not in log)
shutil.rmtree(H, ignore_errors=True)
print("\nALL PASS" if ok else "\nSOME FAILED")
sys.exit(0 if ok else 1)
