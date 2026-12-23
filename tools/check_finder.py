"""Find files: checks the index on made-up files (no window, nothing outside a throw-away folder):
    python tools/check_finder.py
"""
import os
import shutil
import site
import sys
import time
import zipfile

REAL = os.path.expanduser("~")
H = os.path.join(REAL, "pc-cleaner-test-finder")  # no leading dot: hidden folders are never searched
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), site.getusersitepackages()]
shutil.rmtree(H, ignore_errors=True)
os.makedirs(H)
os.environ.update(USERPROFILE=H, HOME=H, LOCALAPPDATA=os.path.join(H, "AppData", "Local"), APPDATA=os.path.join(H, "AppData", "Roaming"))

from pc_cleaner import cleaner, finder, safety, store, trash  # noqa: E402
D, DOCS = os.path.join(H, "Downloads"), os.path.join(H, "Documents")
finder.downloads_folder = safety.downloads_folder = lambda: D
safety._shell_folder = lambda n: None
ok = True


def check(name, cond):
    global ok
    print(("PASS " if cond else "FAIL ") + name, flush=True)
    ok &= bool(cond)


def put(rel, data):
    p = os.path.join(H, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
    return p


def office(rel, parts):
    p = put(rel, b"")
    with zipfile.ZipFile(p, "w", zipfile.ZIP_DEFLATED) as z:
        for n, x in parts.items():
            z.writestr(n, x)
    return p


def pdf(rel, text):
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode() if text else b""
    objs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream),
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, at = b"%PDF-1.4\n", []
    for n, o in enumerate(objs, 1):
        at.append(len(out))
        out += b"%d 0 obj" % n + o + b"endobj\n"
    x = len(out)
    out += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at)
    return put(rel, out + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % x)


put("Documents/school/notes.txt", "今日學膝關節復康，下星期考試。\nKnee rehab")
put("Documents/old big5.txt", "香港理工大學物理治療".encode("big5hkscs"))
put("Documents/utf16.txt", "肩膊運動計劃".encode("utf-16"))
office("Documents/essay.docx", {"word/document.xml": '<w:document><w:p><w:r><w:t>Ankle &amp; foot</w:t></w:r></w:p><w:p><w:r><w:t xml:space="preserve">腰背</w:t></w:r><w:r><w:t>痛研究</w:t></w:r></w:p></w:document>'})
office("Documents/marks.xlsx", {"xl/sharedStrings.xml": "<sst><si><t>成績表</t></si><si><t>Anatomy</t></si></sst>"})
office("Documents/talk.pptx", {"ppt/slides/slide1.xml": "<p:sld><a:p><a:r><a:t>Stroke recovery</a:t></a:r></a:p></p:sld>"})
pdf("Documents/paper.pdf", "Gait analysis of older adults")
pdf("Documents/scanned.pdf", "")
put("Documents/broken.docx", "not a zip")
put("Documents/100%_done.txt", "x")
put("Documents/secret/diary.txt", "excluded knee")
put("Documents/.ssh/config.txt", "hidden knee")
put("Documents/Steam/save.txt", "game knee")
SYSTEM = "Library" if sys.platform == "darwin" else "AppData"
put(SYSTEM + "/Local/x.txt", "system knee")
inv = put("Downloads/knee invoice.pdf.txt", "nothing")
put("Downloads/setup knee.exe", b"MZ")
put("Downloads/photo.png", b"\x89PNG")

# settings read and saved at the same moment (the window does this)
import threading  # noqa: E402
errors, end = [], time.time() + 1.5


def hammer(f):
    while time.time() < end:
        try:
            f()
        except Exception as e:
            errors.append(repr(e))


store.save_settings(store.defaults())
ts = [threading.Thread(target=hammer, args=(f,)) for f in (store.load_settings, store.load_settings, lambda: store.save_settings(store.defaults()), lambda: store.save_settings(store.defaults()))]
[t.start() for t in ts]
[t.join() for t in ts]
check(f"settings can be read and saved at the same time ({len(errors)} errors)", not errors)

safety.set_excluded([os.path.join(DOCS, "secret")])
F, roots = finder.Finder(), [DOCS, D]


def update(r=None):
    F.update(roots if r is None else r)
    return F.wait()


def names(q, kinds="all", r=None):
    return [h["label"] for h in F.search(q, roots if r is None else r, kinds)["hits"]]


try:
    check("index built", update() and not F.state()["error"] and F.state()["files"] > 10)
    for q, want in [("膝關節", "notes.txt"), ("復康", "notes.txt"), ("物理治療", "old big5.txt"), ("肩膊", "utf16.txt"),
                    ("腰背痛", "essay.docx"), ("ankle & foot", "essay.docx"), ("成績", "marks.xlsx"), ("STROKE", "talk.pptx"),
                    ("gait older", "paper.pdf"), ("scanned", "scanned.pdf"), ("broken", "broken.docx"), ("100%_", "100%_done.txt"),
                    ("ｋｎｅｅ rehab", "notes.txt"), ("school", "notes.txt")]:
        check(f"finds {q!r} -> {want} ({names(q)})", names(q) == [want])
    check("skips excluded, hidden, game and system folders", set(names("knee")) == {"notes.txt", "knee invoice.pdf.txt", "setup knee.exe"})
    check("name matches come before text matches", names("knee")[-1] == "notes.txt")
    check("type filter", names("", "pdf") and set(names("", "pdf")) == {"paper.pdf", "scanned.pdf"})
    hits = {h["label"]: h for h in F.search("", roots)["hits"]}
    check("states", [hits[n]["state"] for n in ("paper.pdf", "scanned.pdf", "broken.docx", "photo.png")] == ["ok", "scan", "unread", "type"])
    check("programs cannot be opened", not hits["setup knee.exe"]["can_open"] and hits["paper.pdf"]["can_open"])
    check("bin button only in Downloads", {n for n, h in hits.items() if h["can_bin"]} == {"knee invoice.pdf.txt", "setup knee.exe", "photo.png"})
    check("bin refused outside Downloads", F.bin_item(hits["paper.pdf"]["id"], roots) is None)
    check("preview text and photo", "Gait" in F.preview(hits["paper.pdf"]["id"], "gait", roots)["text"]
          and F.preview(hits["photo.png"]["id"], "", roots)["type"] == "image")
    check("snippet", "腰背痛" in F.search("腰背痛", roots)["hits"][0]["snippet"])

    sent = []
    trash.room, trash.missing, trash.send = lambda p: 10**9, lambda p, t: set(), lambda p: sent.append(p)
    r = cleaner.clean([F.bin_item(hits["knee invoice.pdf.txt"]["id"], roots)])
    check("only that file goes to the bin", len(sent) == 1 and safety.norm(sent[0]) == safety.norm(inv) and not r["blocked"])

    os.remove(inv)
    check("a deleted file is not shown", "knee invoice.pdf.txt" not in names("knee"))
    put("Documents/school/notes.txt", "改咗內容 swimming")
    put("Documents/new.txt", "游水")
    update()
    check("changed and new files", names("swimming") == ["notes.txt"] and names("游水") == ["new.txt"] and "notes.txt" not in names("rehab"))

    read, real = [], finder.read_text
    os.utime(os.path.join(DOCS, "essay.docx"), (1, 1))
    os.utime(os.path.join(DOCS, "paper.pdf"))
    put("Documents/newest.txt", "z")

    def slow(p, s):
        read.append(os.path.basename(p))
        if len(read) == 1:
            seen_early.extend(names("newest"))
            F._stop = True  # like closing the app after one file
        return real(p, s)
    seen_early = []
    finder.read_text = slow
    update()
    check("names can be searched before the text is read", seen_early == ["newest.txt"])
    check("newest document first", read == ["newest.txt"])
    finder.read_text = lambda p, s: read.append(os.path.basename(p)) or real(p, s)
    update()
    check("an interrupted update carries on, PDFs last", read == ["newest.txt", "essay.docx", "paper.pdf"])
    read.clear()
    finder.read_text = lambda p, s: read.append(p) or real(p, s)
    update()
    check("unchanged files are not read again", not read)
    finder._online_only = lambda e: e.name == "new.txt"
    update()
    check("online-only files are not read", not read and names("new.txt") == ["new.txt"] and not names("游水"))

    safety.set_excluded([os.path.join(DOCS, "secret"), os.path.join(DOCS, "school")])
    check("a newly excluded folder is hidden at once", not names("swimming"))
    check("a folder switched off is hidden at once", not names("gait", r=[D]))
    update([D])
    with open(finder.DB, "rb") as f:
        raw = f.read()
    check("and its text leaves the index", b"Gait analysis" not in raw and "成績表".encode() not in raw)
    check("bad folders refused", [finder.folder_problem(p) for p in (os.path.join(H, SYSTEM), os.path.join(DOCS, "secret"),
          os.path.join(DOCS, ".ssh"), os.path.join(H, "nope"), DOCS)] == ["system", "excluded", "system", "missing", None])
    F.update(roots)
    check("index deleted, even while updating", F.delete_index() and not os.path.exists(finder.DB) and names("knee") == [])

    # speed with a lot of text
    import random
    words = ["膝關節", "analysis", "patient", "復康", "table", "muscle", "研究"]
    with finder.closing(finder._connect()) as c:
        for n in range(3000):
            c.execute("INSERT INTO files VALUES (?,?,?,?,?,?,?,?,?,?)", (str(n), os.path.join(DOCS, f"{n}.txt"), f"{n}.txt", "", "text", 1, n,
                      "ok", " ".join(random.choices(words, k=6000)), 1))
        c.commit()
    t = time.time()
    F.search("復康 沒有這個字", roots)
    print(f"     3000 documents, {os.path.getsize(finder.DB) // 2**20} MB of index: {time.time() - t:.2f} s")
except Exception as e:
    import traceback
    traceback.print_exc()
    check(f"no errors ({e!r})", False)
finally:
    F.stop()
    F.wait()
    import logging
    logging.shutdown()
    shutil.rmtree(H, ignore_errors=True)
print("\nALL PASS" if ok else "\nSOME FAILED")
sys.exit(0 if ok else 1)
