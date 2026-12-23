"""Find files: a local index of the folders the person picked (names, dates and the text inside documents).

Reads files, never changes them, never uses the network. The index is one SQLite file, ~/.pc-cleaner/search.db.
Not looked into: system, login, AI-tool, game and Excluded folders, hidden folders, links, and OneDrive / iCloud
files that are only online (reading them would download them; they are found by name).
"""
import base64
import codecs
import hashlib
import html
import logging
import os
import re
import sqlite3
import threading
import time
import unicodedata
import zipfile
from contextlib import closing

from . import safety, store
from .safety import (BLOCKED_NAMES, BLOCKED_PREFIXES, GAME_NAMES, HOME, IS_MAC, IS_WIN, LIB, PROGRAMDATA, WINDIR,
                     app_dir, downloads_folder, is_inside, is_link, norm)
from .user_files import KIND_OF, SKIP_NAMES, _cloud_only

log = logging.getLogger("pc-cleaner")
logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # its warnings would fill app.log

DB = os.path.join(store.DIR, "search.db")
READER = 1                     # bump when the text reading below changes: every file is read again
MAX_TEXT = 100_000             # characters kept per file
MAX_FILE = 80 * 1024 * 1024    # bigger documents are found by name only
MAX_PART = 40 * 1024 * 1024    # one part inside a docx / xlsx / pptx, unpacked
PDF_PAGES, PDF_SECONDS = 100, 15
MAX_HITS = 100

TEXT_EXT = {".txt", ".md", ".markdown", ".csv"}
OFFICE_EXT = {".docx", ".xlsx", ".xlsm", ".pptx"}
READ_EXT = TEXT_EXT | OFFICE_EXT | {".pdf"}
AUDIO_EXT = {".mp3", ".m4a", ".wav", ".flac", ".aac", ".ogg", ".wma"}
# Only these are ever opened. Everything else (programs, scripts, shortcuts, web pages, macro files) is shown in its folder.
OPEN_EXT = ({e for e in KIND_OF} | TEXT_EXT | AUDIO_EXT) - {".svg", ".xlsm"}
IMAGE_MIME = {".jpg": "jpeg", ".jpeg": "jpeg", ".png": "png", ".gif": "gif", ".webp": "webp", ".bmp": "bmp"}
MAX_IMAGE = 12 * 1024 * 1024
SKIP_DIRS = {"node_modules", "$recycle.bin", "system volume information", "site-packages", "venv", "__pycache__"}


def kind(name):
    ext = os.path.splitext(name)[1].lower()
    return "text" if ext in (".txt", ".md", ".markdown") else KIND_OF.get(ext, "other")


def _nfkc(s):
    """One form for full-width letters and for the Mac's split accents, so searching finds both."""
    return unicodedata.normalize("NFKC", s)


# ---------------------------------------------------------------- which folders
def _system_roots():
    roots = [store.DIR, app_dir(), safety._steam_path()]
    if IS_WIN:
        roots += [WINDIR, PROGRAMDATA, os.path.join(HOME, "AppData"), os.environ.get("ProgramFiles"),
                  os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramW6432")]
    else:
        roots += [LIB, "/System", "/Library", "/Applications", "/usr", "/bin", "/sbin", "/private", "/opt", "/cores",
                  "/etc", "/var", os.path.join(HOME, ".Trash")]
    return {norm(r) for r in roots if r}


def _bad_name(low):
    return (low.startswith(".") or low in BLOCKED_NAMES or low in GAME_NAMES or low in SKIP_DIRS
            or low.startswith(BLOCKED_PREFIXES)
            or low.endswith((".photoslibrary", ".app", ".musiclibrary", ".tvlibrary")))


def folder_problem(path):
    """Why a folder cannot be searched: "missing", "excluded", "system", or None when it can."""
    if not path or not os.path.isdir(path):
        return "missing"
    p = norm(path)
    if any(is_inside(p, x) for x in safety._EXCLUDED):
        return "excluded"
    if any(is_inside(p, x) for x in _system_roots()):
        return "system"
    if any(_bad_name(x) for x in p.split(os.sep) if x):
        return "system"
    return None


def suggested():
    names = [("downloads", downloads_folder())]
    for key, shell, folder in (("documents", "Personal", "Documents"), ("desktop", "Desktop", "Desktop"),
                               ("pictures", "My Pictures", "Pictures")):
        names.append((key, safety._shell_folder(shell) or os.path.join(HOME, folder)))
    return [dict(key=k, path=p) for k, p in names if p and os.path.isdir(p)]


def _allowed(roots):
    """A test for paths: inside a picked folder and not in an excluded one (settings may be newer than the index)."""
    inside = [norm(r) for r in roots]
    out = list(safety._EXCLUDED)

    def test(path):
        p = os.path.normcase(path) if IS_WIN else path.lower()  # indexed paths are already resolved
        return any(is_inside(p, r) for r in inside) and not any(is_inside(p, x) for x in out)
    return test


def _online_only(entry):
    if IS_MAC:
        try:
            return bool(entry.stat(follow_symlinks=False).st_flags & 0x40000000)  # SF_DATALESS (iCloud)
        except (OSError, AttributeError):
            return False
    return _cloud_only(entry)


def walk(roots, stop=lambda: False):
    """Yield (path, folder below the picked one, size, mtime, online_only)."""
    system, seen = _system_roots(), set()
    for root in roots:
        if folder_problem(root):
            continue
        top = os.path.realpath(root)
        stack = [top]
        while stack and not stop():
            d = stack.pop()
            key = os.path.normcase(d) if IS_WIN else d.lower()
            if key in seen or key in system or any(is_inside(key, x) for x in safety._EXCLUDED):
                continue
            seen.add(key)
            try:
                with os.scandir(d) as it:
                    entries = list(it)
            except OSError:
                continue
            for e in entries:
                low = e.name.lower()
                try:
                    if is_link(e):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        if not _bad_name(low):
                            stack.append(e.path)
                        continue
                    if (not e.is_file(follow_symlinks=False) or low in SKIP_NAMES or low.startswith((".", "~$"))
                            or low.endswith((".crdownload", ".part", ".partial", ".download", ".tmp"))):
                        continue
                    st = e.stat(follow_symlinks=False)
                    rel = os.path.relpath(d, top)
                    yield e.path, "" if rel == "." else rel, st.st_size, st.st_mtime, _online_only(e)
                except (OSError, ValueError):
                    continue


# ---------------------------------------------------------------- reading text
def _plain(path):
    with open(path, "rb") as f:
        raw = f.read(MAX_TEXT * 4)
    if raw.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return raw.decode("utf-16", "ignore")
    for enc in ("utf-8-sig", "big5hkscs", "gb18030"):
        try:  # final=False: the cut above may split the last character
            return codecs.getincrementaldecoder(enc)().decode(raw, False)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1")


# Text runs (<w:t>, <a:t>, <t>), and the tags that end a line or a cell.
_RUN = re.compile(r"<(?:\w+:)?t(?:\s[^>]*)?>([^<]*)</(?:\w+:)?t>|(</(?:\w+:)?(?:p|si|is)>|<(?:\w+:)?(?:br|tab)\b[^>]*/>)")


def _office(path, ext):
    want = {".docx": r"word/(document|footnotes|endnotes|comments)\d*\.xml", ".pptx": r"ppt/(slides|notesSlides)/[^/]+\.xml"}.get(
        ext, r"xl/(sharedStrings\.xml|worksheets/[^/]+\.xml)")
    out, size = [], 0
    with zipfile.ZipFile(path) as z:
        parts = [i for i in z.infolist() if re.fullmatch(want, i.filename) and i.file_size <= MAX_PART]
        parts.sort(key=lambda i: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", i.filename)])
        for i in parts:
            for m in _RUN.finditer(z.read(i).decode("utf-8", "ignore")):
                s = "\n" if m.group(2) else html.unescape(m.group(1))
                out.append(s)
                size += len(s)
                if size > MAX_TEXT:
                    return "".join(out)
            out.append("\n")
    return "".join(out)


def _pdf(path):
    from pypdf import PdfReader
    out, size, end = [], 0, time.monotonic() + PDF_SECONDS
    with open(path, "rb") as f:
        for n, page in enumerate(PdfReader(f, strict=False).pages):
            if n >= PDF_PAGES or size > MAX_TEXT or time.monotonic() > end:
                break
            s = page.extract_text() or ""
            out.append(s)
            size += len(s)
    return "\n".join(out)


def read_text(path, size):
    """(state, text). state: ok; scan (a PDF without text); unread (locked, damaged or too big); type (not a document)."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in READ_EXT:
        return "type", ""
    if size > MAX_FILE and ext not in TEXT_EXT:
        return "unread", ""
    try:
        text = _plain(path) if ext in TEXT_EXT else _pdf(path) if ext == ".pdf" else _office(path, ext)
    except Exception as e:  # damaged or password-protected files raise nearly anything; no file names in the log
        log.info("search: could not read a %s file (%s)", ext, type(e).__name__)
        return "unread", ""
    text = _nfkc(text.replace("\x00", ""))
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text).strip()[:MAX_TEXT]
    text = text.encode("utf-8", "ignore").decode("utf-8")  # lone surrogates cannot be stored
    if ext == ".pdf" and len(text) < 20:
        return "scan", text
    return "ok", text


# ---------------------------------------------------------------- the index
def file_id(path):
    """Made from the path, so an id on an old screen can never mean another file."""
    key = os.path.normcase(path) if IS_WIN else path
    return "find:" + hashlib.sha1(key.encode("utf-8", "surrogatepass")).hexdigest()[:20]


def _connect():
    os.makedirs(store.DIR, exist_ok=True)
    c = sqlite3.connect(DB, timeout=20)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA secure_delete=ON")  # text of removed files does not stay behind in the index
    c.execute("CREATE TABLE IF NOT EXISTS files (id TEXT PRIMARY KEY, path TEXT, name TEXT, hay TEXT, kind TEXT,"
              " size INTEGER, mtime REAL, state TEXT, text TEXT, reader INTEGER)")
    c.execute("CREATE TABLE IF NOT EXISTS info (k TEXT PRIMARY KEY, v TEXT)")
    return c


def _like(term):
    return "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def terms_of(query):
    return _nfkc(query or "").split()[:10]


class Finder:
    """One background update at a time. Asking again while it runs restarts it with the new folders."""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._again = None      # folders for the next round
        self._stop = False
        self._progress = dict(running=False, done=0, total=0, error=False)

    # ---- update
    def update(self, roots):
        with self._lock:
            self._again = list(roots)
            if self._thread:
                self._stop = True
                return
            self._progress.update(running=True, done=0, total=0, error=False)
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def stop(self):
        with self._lock:
            self._again = None
            self._stop = True

    def wait(self, seconds=60):
        t = self._thread
        if t:
            t.join(seconds)
        return not (t and t.is_alive())

    def _run(self):
        while True:
            with self._lock:
                roots, self._again = self._again, None
                self._stop = False
                if roots is None:
                    self._thread = None
                    self._progress["running"] = False
                    return
            try:
                self._build(roots)
            except Exception as e:
                log.error("search index failed: %s", type(e).__name__, exc_info=True)
                self._progress["error"] = True

    def _build(self, roots):
        if not roots:
            self._remove_db()
            return
        self._progress.update(done=0, total=0, error=False)
        with closing(_connect()) as c:
            ok = _allowed(roots)
            # Folders switched off or excluded since last time: their text goes first.
            c.executemany("DELETE FROM files WHERE id=?",
                          [(i,) for i, p in c.execute("SELECT id, path FROM files").fetchall() if not ok(p)])
            c.commit()
            found = list(walk(roots, lambda: self._stop))
            have = {i: rest for i, *rest in c.execute("SELECT id, size, mtime, state, reader FROM files")}
            put = lambda i, f, state, text, reader: c.execute(
                "INSERT OR REPLACE INTO files VALUES (?,?,?,?,?,?,?,?,?,?)",
                (i, f[0], os.path.basename(f[0]), _nfkc(os.path.basename(f[0]) + " " + f[1]), kind(f[0]), f[2], f[3],
                 state, text, reader))
            # 1. Every name first: takes seconds, and searching by name works from then on.
            seen, todo = set(), []
            for f in found:
                path, _, size, mtime, online = f
                if path.encode("utf-8", "replace").decode("utf-8") != path:
                    continue  # a broken name cannot be stored or opened again
                i = file_id(path)
                seen.add(i)
                old = have.get(i)
                if old and old[0] == size and old[1] == mtime and old[3] == READER and (old[2] == "online") == online:
                    continue
                if online:
                    put(i, f, "online", "", READER)
                elif os.path.splitext(path)[1].lower() not in READ_EXT:
                    put(i, f, "type", "", READER)
                else:
                    todo.append((i, f))
                    if not old:
                        put(i, f, "wait", "", 0)
            c.commit()
            # 2. The text: newest first, PDFs last (the slow ones). Saved as it goes, so closing the app loses nothing.
            todo.sort(key=lambda x: (x[1][0].lower().endswith(".pdf"), -x[1][3]))
            self._progress["total"] = len(todo)
            saved = time.monotonic()
            for n, (i, f) in enumerate(todo):
                if self._stop:
                    break
                self._progress["done"] = n
                state, text = read_text(f[0], f[2])
                put(i, f, state, text, READER)
                if time.monotonic() - saved > 1:
                    c.commit()
                    saved = time.monotonic()
            if not self._stop:
                # Gone from the disk. A picked folder that is not there now (USB drive) keeps its entries.
                missing = [norm(r) for r in roots if not os.path.isdir(r)]
                gone = [(i,) for i, p in c.execute("SELECT id, path FROM files").fetchall()
                        if i not in seen and not any(is_inside(norm(p), m) for m in missing)]
                c.executemany("DELETE FROM files WHERE id=?", gone)
                c.execute("INSERT OR REPLACE INTO info VALUES ('updated', ?)", (str(time.time()),))
            c.commit()

    def _remove_db(self):
        for p in (DB, DB + "-wal", DB + "-shm"):
            for _ in range(20):
                try:
                    os.remove(p)
                    break
                except FileNotFoundError:
                    break
                except OSError:  # a search is still reading it
                    time.sleep(0.1)
        return not os.path.exists(DB)

    def delete_index(self):
        self.stop()
        return self.wait() and self._remove_db()

    # ---- state for the screen
    def state(self):
        out = dict(self._progress, files=0, read=0, bytes=0, updated=0)
        if os.path.exists(DB):
            try:
                with closing(_connect()) as c:
                    out["files"], out["read"] = c.execute("SELECT count(*), coalesce(sum(state='ok'),0) FROM files").fetchone()
                    row = c.execute("SELECT v FROM info WHERE k='updated'").fetchone()
                    out["updated"] = float(row[0]) if row else 0
                out["bytes"] = os.path.getsize(DB)
            except (sqlite3.Error, OSError):
                pass
        return out

    # ---- search
    def search(self, query, roots, kinds="all"):
        """Every word must be in the name, the folder or the text. Name matches first, then the newest."""
        words, ok = terms_of(query), _allowed(roots)
        out = dict(hits=[], more=False, kinds=[], words=words)
        if not os.path.exists(DB) or not roots:
            return out
        where = " AND ".join(["(hay LIKE ? ESCAPE '\\' OR text LIKE ? ESCAPE '\\')"] * len(words)) or "1"
        args = [_like(w) for w in words for _ in (0, 1)]
        score = " + ".join(["(name LIKE ? ESCAPE '\\')"] * len(words)) or "0 + 0"
        with closing(_connect()) as c:
            rows = c.execute(f"SELECT id, path, name, kind, size, mtime, state FROM files WHERE {where}"
                             f" ORDER BY {score} DESC, mtime DESC", args + [_like(w) for w in words]).fetchall()
            rows = [r for r in rows if ok(r[1])]
            out["kinds"] = sorted({r[3] for r in rows})
            dl = norm(downloads_folder())
            for i, path, name, k, size, mtime, state in rows:
                if kinds != "all" and k != kinds:
                    continue
                if len(out["hits"]) >= MAX_HITS:
                    out["more"] = True
                    break
                if not os.path.isfile(path):
                    continue  # deleted or moved since the last update
                out["hits"].append(self._hit(c, i, path, name, k, size, mtime, state, words, dl))
        return out

    def _hit(self, c, i, path, name, k, size, mtime, state, words, dl):
        """What a result card needs."""
        return dict(id=i, path=path, label=name, folder=os.path.dirname(path), app=k, size=size, newest=mtime, state=state,
                    can_open=os.path.splitext(name)[1].lower() in OPEN_EXT, can_bin=is_inside(norm(path), dl),
                    snippet=self._snippet(c, i, words) if state == "ok" else "")

    def candidates(self, words, roots, limit, kinds=(), after=0, before=0, excerpt=500):
        """For Ask AI: files with any of the words, best first (a word in the name counts three times), each with an
        excerpt around the first word found."""
        words, ok = [_nfkc(w) for w in words], _allowed(roots)
        if not os.path.exists(DB) or not roots:
            return []
        likes = [_like(w) for w in words]
        score = " + ".join(["3 * (hay LIKE ? ESCAPE '\\') + (text LIKE ? ESCAPE '\\')"] * len(words)) or "1 + 0"
        sql, args = "SELECT * FROM (SELECT id, path, name, kind, size, mtime, state, " + score + " AS score FROM files WHERE 1", []
        args += [x for w in likes for x in (w, w)]
        if kinds:
            sql += f" AND kind IN ({','.join('?' * len(kinds))})"
            args += list(kinds)
        for test, day in (("mtime >= ?", after), ("mtime < ?", before)):
            if day:
                sql += " AND " + test
                args.append(day)
        out, dl = [], norm(downloads_folder())
        with closing(_connect()) as c:
            for *row, _ in c.execute(sql + ") WHERE score > 0 ORDER BY score DESC, mtime DESC", args).fetchall():
                if len(out) >= limit:
                    break
                if not ok(row[1]) or not os.path.isfile(row[1]):
                    continue
                hit = self._hit(c, *row, words, dl)
                text = c.execute("SELECT text FROM files WHERE id=?", (row[0],)).fetchone()
                text = text[0] if text else ""
                a = max(0, self._find(text, words) - excerpt // 5)
                hit["excerpt"] = " ".join(text[a:a + excerpt].split())
                out.append(hit)
        return out

    @staticmethod
    def _find(text, words):
        low = text.lower()
        spots = [p for p in (low.find(w.lower()) for w in words) if p >= 0]
        return min(spots) if spots else -1

    def _snippet(self, c, i, words):
        text = c.execute("SELECT text FROM files WHERE id=?", (i,)).fetchone()[0]
        at = self._find(text, words)
        if at < 0:
            return ""
        a, b = max(0, at - 40), at + 120
        return ("…" if a else "") + " ".join(text[a:b].split()) + ("…" if b < len(text) else "")

    def path_of(self, i, roots):
        """The path behind an id, only if it is still in a picked folder."""
        if not os.path.exists(DB):
            return None
        with closing(_connect()) as c:
            row = c.execute("SELECT path FROM files WHERE id=?", (i,)).fetchone()
        return row[0] if row and _allowed(roots)(row[0]) and os.path.isfile(row[0]) else None

    def preview(self, i, query, roots):
        path = self.path_of(i, roots)
        if not path:
            return dict(type="gone")
        ext = os.path.splitext(path)[1].lower()
        with closing(_connect()) as c:
            state, text = c.execute("SELECT state, text FROM files WHERE id=?", (i,)).fetchone()
        if ext in IMAGE_MIME and state != "online" and os.path.getsize(path) <= MAX_IMAGE:
            with open(path, "rb") as f:
                return dict(type="image", src=f"data:image/{IMAGE_MIME[ext]};base64," + base64.b64encode(f.read()).decode())
        if text:
            a = max(0, self._find(text, terms_of(query)) - 400)
            return dict(type="text", text=text[a:a + 6000], before=a > 0, after=a + 6000 < len(text))
        return dict(type="none", state=state)

    def bin_item(self, i, roots):
        """A cleaner item for a found file, or None. Only files in Downloads; safety.is_safe checks it again."""
        path, dl = self.path_of(i, roots), downloads_folder()
        if not path or not is_inside(norm(path), norm(dl)):
            return None
        name = os.path.basename(path)
        return dict(id=i, cat="files", label=name, app=kind(name), path=path, roots=[dl], mode="path", procs=[],
                    patterns=None, top_only=False, size=os.path.getsize(path), files=1, delete="trash")
