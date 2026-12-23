"""The window: pywebview + the functions the UI (ui/app.js) calls."""
import logging
import os
import subprocess
import threading
import traceback

import webview

from . import ai, cleaner, finder, store, trash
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
UI_FIELDS = ("id", "cat", "label", "app", "path", "size", "files", "newest", "mode", "delete", "checked", "store")


def mask(text, user):
    """Hide the home folder, the user name and e-mail addresses in text that leaves the PC."""
    import re
    home = os.path.expanduser("~")
    for h in {home, home.replace("\\", "/"), home.lower()}:
        text = text.replace(h, "~")
    if user and len(user) >= 2:
        text = re.sub(re.escape(user), "<user>", text, flags=re.I)
    return re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<email>", text)


class Api:
    def __init__(self):
        self._window = None
        self._lock = threading.Lock()
        self._progress = dict(scanning=False, text="", frac=0.0, error=None)
        self._result = None
        self._items = {}
        self._finder = finder.Finder()
        self._asker = ai.Asker(self._finder)
        set_excluded(store.load_settings().get("excluded", []))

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

    def _item(self, i):
        """A scanned item, or a file from Find files (ids start with "find:")."""
        if str(i).startswith("find:"):
            return self._finder.bin_item(i, self._folders())
        return self._items.get(i)

    def clean(self, ids, allow_permanent=False, skip_apps=None):
        items = [self._item(i) for i in ids]
        items = [it for it in items if it]
        try:
            res = cleaner.clean(items, allow_permanent=allow_permanent, skip_apps=skip_apps or [])
        except Exception:
            log.error("clean failed\n%s", traceback.format_exc())
            return dict(error="Cleaning failed. See logs/app.log.")
        cats = sorted({it["cat"] for it in items})
        log.info("cleaned %s: freed=%s deleted=%s skipped=%s trashed=%s", cats, res["freed"], res["deleted"],
                 res["skipped"], len(res["trashed"]))
        if res["freed"] or res["trashed"]:
            e = store.add_history(dict(kind="clean", cats=cats, freed=res["freed"], in_bin=res["in_bin"],
                                       deleted=res["deleted"], skipped=res["skipped"], trashed=res["trashed"],
                                       restored=False))
            res["history_id"] = e["id"]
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
        old = store.load_settings()
        store.save_settings(s)
        set_excluded(s.get("excluded", []))
        if any(sorted(old.get(k, [])) != sorted(s.get(k, [])) for k in ("search_folders", "excluded")):
            if s.get("search_folders") or os.path.exists(finder.DB):
                self._finder.update(s.get("search_folders", []))  # also removes what is no longer picked
        return True

    def reset_settings(self):
        s = store.defaults()
        old = store.load_settings()
        s["excluded"] = old.get("excluded", [])  # keep the user's exclusions and language
        s["lang"] = old.get("lang", "auto")
        s["search_folders"], s["ai"] = old.get("search_folders", []), old["ai"]
        s["seen_intro"], s["intro_version"] = old.get("seen_intro", False), old.get("intro_version", 0)
        store.save_settings(s)
        return s

    def pick_folder(self):
        r = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        return r[0] if r else None

    # ------------------------------------------------------------ find files
    def _folders(self):
        return store.load_settings().get("search_folders", [])

    def search_suggested(self):
        return finder.suggested()

    def search_folder_problem(self, path):
        return finder.folder_problem(path)

    def search_state(self):
        return self._finder.state()

    def search_update(self):
        if self._folders():
            self._finder.update(self._folders())

    def search_stop(self):
        self._finder.stop()

    def search_delete(self):
        """Delete the index and forget the folders, so it is not built again by itself."""
        s = store.load_settings()
        s["search_folders"] = []
        store.save_settings(s)
        return self._finder.delete_index()

    def search(self, query, kind="all"):
        return self._finder.search(query, self._folders(), kind)

    def search_preview(self, i, query=""):
        try:
            return self._finder.preview(i, query, self._folders())
        except OSError:
            return dict(type="gone")

    def search_here(self, ids):
        """Which of these files are still there (a card may have been moved to the bin)."""
        return [i for i in ids if self._finder.path_of(i, self._folders())]

    def search_open(self, i):
        """Open a found file in its usual program: "ok", "gone", or "folder" when it was only shown in its folder."""
        path = self._finder.path_of(i, self._folders())
        if not path:
            return "gone"
        if os.path.splitext(path)[1].lower() in finder.OPEN_EXT:
            try:
                if IS_MAC:
                    if subprocess.run(["open", path], capture_output=True).returncode == 0:
                        return "ok"
                else:
                    os.startfile(path)
                    return "ok"
            except OSError:  # no program for this type
                pass
        self.open_folder(path)
        return "folder"

    # ------------------------------------------------------------ ask AI
    def ai_info(self, url):
        """What the settings page shows for an address."""
        try:
            _, origin, local = ai.parse(url)
            return dict(ok=True, origin=origin, local=local, has_key=bool(ai.get_key(origin)))
        except ai.AIError:
            return dict(ok=False)

    def ai_services(self):
        return ai.SERVICES

    def ai_page(self, service, which):
        """Open a service's own page in the browser: only the addresses listed in ai.SERVICES."""
        import webbrowser
        for s in ai.SERVICES:
            if s["id"] == service and which in ("key", "regions") and s[which]:
                webbrowser.open(s[which])

    def ai_key(self, url, key):
        try:
            return ai.set_key(ai.parse(url)[1], key)
        except ai.AIError:
            return False

    def ai_models(self, url):
        try:
            return dict(models=ai.models(url))
        except ai.AIError as e:
            return dict(error=e.code)

    def ai_ask(self, question):
        conf = store.load_settings()["ai"]
        try:
            # Checked here as well as on screen: nothing goes to an address the person has not agreed to.
            if not conf["on"] or not conf["model"] or conf["consent"] != ai.parse(conf["url"])[1]:
                return dict(error="off")
            import getpass
            user = getpass.getuser()
            return self._asker.ask(question, conf, self._folders(), lambda s: mask(s, user))
        except ai.AIError as e:
            return dict(error=e.code)
        except Exception as e:
            log.error("ask ai failed: %s", type(e).__name__, exc_info=True)
            return dict(error="server")

    def ai_progress(self):
        return self._asker.progress

    def ai_cancel(self):
        self._asker.cancel()

    def ai_sent(self):
        return "\n\n".join(self._asker.sent)

    def open_storage_settings(self):
        """Windows' own Storage page (Cleanup recommendations, previous Windows, update files: needs admin, so
        Windows does it, not us). macOS: Storage settings."""
        if IS_MAC:
            subprocess.Popen(["open", "x-apple.systempreferences:com.apple.settings.Storage"])
        else:
            os.startfile("ms-settings:storagesense")

    def open_apps_settings(self):
        if not IS_MAC:
            os.startfile("ms-settings:appsfeatures")

    def report(self):
        """Problem report for the user to copy and send: version, OS, recent log lines.
        The user name and home folder are replaced, so no personal paths go out."""
        import getpass
        import platform
        import sys
        lines = []
        try:
            with open(os.path.join(LOG_DIR, "app.log"), encoding="utf-8", errors="replace") as f:
                lines = f.readlines()[-60:]
        except OSError:
            pass
        text = (f"PC Cleaner {__version__}\n{platform.platform()} ({platform.machine()})\n"
                f"Python {sys.version.split()[0]}\n\n" + "".join(lines))
        return mask(text, getpass.getuser())

    def copy_text(self, text):
        try:
            if IS_MAC:
                subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
            else:
                subprocess.run(["clip"], input=text.encode("utf-16"), check=True, creationflags=0x08000000)
            return True
        except (OSError, subprocess.CalledProcessError):
            return False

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
