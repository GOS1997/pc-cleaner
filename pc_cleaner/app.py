"""The window: pywebview + the functions the UI (ui/app.js) calls."""
import logging
import os
import subprocess
import threading
import traceback

import webview

from . import cleaner, store, trash
from .scanner import scan
from .safety import IS_MAC, set_excluded

from . import __version__

HERE = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(store.DIR, "logs")  # %USERPROFILE%\.pc-cleaner\logs (writable even when installed)
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(filename=os.path.join(LOG_DIR, "app.log"), level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pc-cleaner")

# Fields the UI needs (keeps the bridge light: no roots/patterns).
UI_FIELDS = ("id", "cat", "label", "app", "path", "size", "files", "newest", "mode", "delete", "checked")


class Api:
    def __init__(self):
        self._window = None
        self._lock = threading.Lock()
        self._progress = dict(scanning=False, text="", frac=0.0, error=None)
        self._result = None
        self._items = {}

    # ------------------------------------------------------------ scan
    def start_scan(self):
        with self._lock:
            if self._progress["scanning"]:
                return False
            self._progress.update(scanning=True, text="start", frac=0.0, error=None)
        threading.Thread(target=self._scan, daemon=True).start()
        return True

    def _scan(self):
        try:
            r = scan(store.load_settings(), lambda t, f: self._progress.update(text=t, frac=f))
            self._items = {it["id"]: it for c in r["categories"] for it in c["items"]}
            for c in r["categories"]:
                c["items"] = [{k: it.get(k) for k in UI_FIELDS} for it in c["items"]]
            self._result = r
        except Exception:
            log.error("scan failed\n%s", traceback.format_exc())
            self._progress["error"] = "Scan failed. See logs/app.log."
        finally:
            self._progress["scanning"] = False

    def progress(self):
        return dict(self._progress)

    def result(self):
        return self._result

    # ------------------------------------------------------------ clean
    def check_running(self, ids):
        return cleaner.running_apps([self._items[i] for i in ids if i in self._items])

    def clean(self, ids, allow_permanent=False, skip_apps=None):
        items = [self._items[i] for i in ids if i in self._items]
        try:
            res = cleaner.clean(items, allow_permanent=allow_permanent, skip_apps=skip_apps or [])
        except Exception:
            log.error("clean failed\n%s", traceback.format_exc())
            return dict(error="Cleaning failed. See logs/app.log.")
        cats = sorted({it["cat"] for it in items})
        log.info("cleaned %s: freed=%s deleted=%s skipped=%s trashed=%s", cats, res["freed"], res["deleted"],
                 res["skipped"], len(res["trashed"]))
        if res["freed"] or res["trashed"]:
            store.add_history(dict(kind="clean", cats=cats, freed=res["freed"], deleted=res["deleted"],
                                   skipped=res["skipped"], trashed=res["trashed"], restored=False))
        return res

    def empty_bin(self):
        size, count = trash.info()
        size, count = max(size, 0), max(count, 0)
        ok = trash.empty()
        if ok and size:
            store.add_history(dict(kind="bin", cats=["bin"], freed=size, deleted=count, skipped=0,
                                   trashed=[], restored=False))
        return dict(ok=ok, freed=size if ok else 0)

    # ------------------------------------------------------------ history
    def history(self):
        return store.load_history()

    def restore(self, entry_id):
        for e in store.load_history():
            if e.get("id") == entry_id:
                out = dict(ok=0, gone=0, exists=0, denied=0)
                for t in e.get("trashed", []):
                    try:
                        r = trash.restore(t["path"], t.get("where"))
                    except OSError:
                        r = "gone"
                    out[r if r in out else "gone"] += 1
                if not out["denied"]:
                    store.update_history(entry_id, restored=True)
                return out
        return dict(ok=0, gone=0, exists=0, denied=0)

    # ------------------------------------------------------------ settings
    def version(self):
        return __version__

    def platform(self):
        """What the UI needs to know about the OS."""
        if IS_MAC:
            from . import trash_mac
            return dict(os="mac", fda=trash_mac.has_full_disk_access())
        return dict(os="win", fda=True)

    def open_trash(self):
        if IS_MAC:
            from . import trash_mac
            trash_mac.open_trash()
        else:
            subprocess.Popen(["explorer", "shell:RecycleBinFolder"])

    def open_fda_settings(self):
        if IS_MAC:
            from . import trash_mac
            trash_mac.open_full_disk_access_settings()

    def system_lang(self):
        """'zh' when the OS display language is Chinese, else 'en'."""
        if IS_MAC:
            try:
                out = subprocess.run(["defaults", "read", "-g", "AppleLanguages"], capture_output=True,
                                     text=True).stdout
                first = out.replace("(", "").strip().split("\n")[0].strip(' ",')
                return "zh" if first.lower().startswith("zh") else "en"
            except OSError:
                return "en"
        try:
            import ctypes
            return "zh" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x04 else "en"
        except OSError:
            return "en"

    def get_settings(self):
        return store.load_settings()

    def save_settings(self, s):
        store.save_settings(s)
        set_excluded(s.get("excluded", []))
        return True

    def reset_settings(self):
        s = store.defaults()
        old = store.load_settings()
        s["excluded"] = old.get("excluded", [])  # keep the user's exclusions and language
        s["lang"] = old.get("lang", "auto")
        store.save_settings(s)
        return s

    def pick_folder(self):
        r = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return r[0] if r else None

    def open_folder(self, path):
        if IS_MAC:
            if os.path.exists(path):
                subprocess.Popen(["open", "-R", path] if os.path.isfile(path) else ["open", path])
            return
        if os.path.isfile(path):
            subprocess.Popen(["explorer", "/select,", path])
        elif os.path.isdir(path):
            os.startfile(path)


def run():
    api = Api()
    win = webview.create_window("PC Cleaner", os.path.join(HERE, "ui", "index.html"), js_api=api,
                                width=500, height=920, min_size=(420, 640), background_color="#000000")
    api._window = win
    webview.start(debug=os.environ.get("PC_CLEANER_DEBUG") == "1")
