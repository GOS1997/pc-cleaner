"""Where each category looks on macOS. Item dicts as described in rules_windows.py.

The generic helpers and the AI-model finder are shared with Windows (paths under
the home folder are the same there).
"""
import glob
import os

from . import user_files

from .rules_windows import CACHE_NAMES, existing, find_models, find_named, item, rel_label
from .safety import APPSUP, CACHES, HOME, LIB, TMP, downloads_folder, is_link, norm

LOGS = os.path.join(LIB, "Logs")
DEVELOPER = os.path.join(LIB, "Developer")
XCODE = os.path.join(DEVELOPER, "Xcode")
SAFARI_CACHES = [os.path.join(CACHES, "com.apple.Safari", "WebKitCache"),
                 os.path.join(LIB, "Containers", "com.apple.Safari", "Data", "Library", "Caches", "com.apple.Safari",
                              "WebKitCache")]

CATEGORIES = [
    dict(id="temp", name="Temp files", color="#FF9F0A", icon="clock", default=True, pick="auto", delete="direct", aged=True,
         short="Leftovers from installs and apps",
         help="Files apps put in your own temp folder and forgot. Only files older than the minimum age are removed. "
              "If deleted: nothing you use is lost."),
    dict(id="browser", name="Browser cache", color="#BF5AF2", icon="globe", default=True, pick="auto", delete="direct",
         short="Saved copies of web pages",
         help="Images and scripts that Chrome, Edge, Brave, Vivaldi, Opera and Firefox keep so pages open faster "
              "(Safari too, when Full Disk Access is allowed). Cookies, logins, history and bookmarks are never touched. "
              "If deleted: websites load a little slower the first time, then the cache fills up again."),
    dict(id="app", name="App caches", color="#FF375F", icon="grid", default=True, pick="auto", delete="direct",
         short="Spotify, Discord, Slack, VS Code ...",
         help="Each app's own folder in Library/Caches, plus Cache / Code Cache / GPUCache folders inside apps' "
              "Application Support. Apple's own caches are left alone. Chats, settings and logins are kept. "
              "If deleted: the app may open a bit slower once and rebuilds the cache by itself."),
    dict(id="ai_app", name="AI app caches", color="#0A84FF", icon="spark", default=True, pick="auto", delete="direct",
         short="Claude, ChatGPT, Cursor, Copilot",
         help="The same kind of cache folders inside AI desktop apps. Conversations, settings, logins and ~/.claude are never touched. "
              "If deleted: the app may open a bit slower once."),
    dict(id="dev", name="Developer caches", color="#64D2FF", icon="code", default=True, pick="auto", delete="direct",
         short="pip, npm, Homebrew, Xcode build data ...",
         help="Packages that pip, uv, npm, Yarn, pnpm, Homebrew, CocoaPods, Gradle, Cargo, Go and conda downloaded before, "
              "and Xcode's DerivedData (build results). Your projects keep working. "
              "If deleted: the next install downloads again; the next Xcode build takes longer."),
    dict(id="macx", name="Mac extras", color="#FFD60A", icon="window", default=True, pick="auto", delete="direct", aged=True,
         short="App logs and crash reports",
         help="Log files and crash reports that apps write to Library/Logs. Only files older than the minimum age are removed. "
              "If deleted: old crash reports are gone; nothing you use changes."),
    dict(id="models", name="AI models", color="#5E5CE6", icon="cube", default=False, pick="auto", delete="trash",
         short="Hugging Face, Ollama, LM Studio",
         help="AI models you or your programs downloaded. These are not junk: a project that uses one has to download it again "
              "(often several GB). Off by default; tick only models you no longer use."),
    dict(id="xcode", name="Xcode extras", color="#30D158", icon="chip", default=False, pick="manual", delete="trash",
         short="Old iOS device files, simulator caches, archives",
         help="iOS DeviceSupport folders (one per iPhone/iOS version you connected), simulator caches and Xcode Archives "
              "(app builds you exported). Archives may be needed to resubmit or debug an app: tick only ones you are sure about. "
              "Ticked folders go to the Trash."),
    dict(id="installers", name="Old installers", color="#FF453A", icon="box", default=False, pick="manual", delete="trash",
         short="Disk images and packages in Downloads",
         help="Installers and archives (.dmg .pkg .zip .7z .iso .xip) in your Downloads folder, biggest first. "
              "Tick the ones you no longer need; they go to the Trash."),
    dict(id="leftovers", name="Uninstall leftovers", color="#AC8E68", icon="ghost", default=False, pick="manual", delete="trash",
         short="Folders of removed apps",
         help="Folders in Library/Application Support that match no app in Applications. This is a guess: command-line tools "
              "and apps run from elsewhere can show up here too. Nothing is ticked for you; ticked folders go to the Trash."),
    dict(id="files", name="Downloads files", color="#40C8E0", icon="doc", default=False, pick="manual", delete="trash", extra=True,
         short="Photos, PDF, Word, Excel ... in Downloads",
         help="Everything else in your Downloads folder, sorted by type and age. Nothing is ticked for you: these may be "
              "files you still need. Ticked files go to the Trash and can be put back from History."),
    dict(id="big", name="Large files", color="#FF9F0A", icon="weight", default=False, pick="manual", delete="none", extra=True, view=True,
         short="Big files in your own folders",
         help="Files of {min} or more in Documents, Desktop, Pictures, Movies, Music and Downloads. Listed only: nothing "
              "can be deleted from this page. Use the folder button to look at one and decide yourself."),
    dict(id="bin", name="Trash", color="#8E8E93", icon="trash", default=False, pick="manual", delete="bin",
         short="Files you deleted before",
         help="Everything in the Trash. Emptying it is permanent, so it is never part of one-tap Clean. "
              "Without Full Disk Access the size is unknown and Finder empties it for us."),
]

BROWSERS = [
    # name, folders that hold caches (searched for Cache / Code Cache / GPUCache ...), process names
    ("Chrome", [os.path.join(CACHES, "Google", "Chrome"), os.path.join(APPSUP, "Google", "Chrome")], ["Google Chrome"]),
    ("Edge", [os.path.join(CACHES, "Microsoft Edge"), os.path.join(APPSUP, "Microsoft Edge")], ["Microsoft Edge"]),
    ("Brave", [os.path.join(CACHES, "BraveSoftware", "Brave-Browser"),
               os.path.join(APPSUP, "BraveSoftware", "Brave-Browser")], ["Brave Browser"]),
    ("Vivaldi", [os.path.join(CACHES, "Vivaldi"), os.path.join(APPSUP, "Vivaldi")], ["Vivaldi"]),
    ("Opera", [os.path.join(CACHES, "com.operasoftware.Opera"), os.path.join(APPSUP, "com.operasoftware.Opera")],
     ["Opera"]),
    ("Arc", [os.path.join(CACHES, "Arc"), os.path.join(APPSUP, "Arc", "User Data")], ["Arc"]),
]
FIREFOX = [os.path.join(CACHES, "Firefox", "Profiles"), os.path.join(APPSUP, "Firefox", "Profiles")]


def find_temp():
    return [item("Your temp folder", "Temp", TMP, [TMP])] if TMP and os.path.isdir(TMP) else []


def find_browser():
    out = []
    for app, bases, procs in BROWSERS:
        for base in existing(bases):
            for p in find_named(base, maxdepth=3):
                out.append(item(rel_label(app, base, p), app, p, [p], procs=procs))
    for ff in existing(FIREFOX):
        for prof in existing(glob.glob(os.path.join(ff, "*"))):
            for sub in ("cache2", "startupCache", "thumbnails"):
                p = os.path.join(prof, sub)
                if os.path.isdir(p):
                    out.append(item(rel_label("Firefox", ff, p), "Firefox", p, [p], procs=["firefox"]))
    for p in SAFARI_CACHES:  # only readable with Full Disk Access
        try:
            os.listdir(p)
        except OSError:
            continue
        out.append(item("Safari · WebKitCache", "Safari", p, [p], procs=["Safari"]))
    return out


AI_APPS = [
    ("Claude", [os.path.join(APPSUP, "Claude")], [os.path.join(CACHES, "com.anthropic.claudefordesktop")], ["Claude"]),
    ("ChatGPT", [os.path.join(APPSUP, "ChatGPT")], [os.path.join(CACHES, "com.openai.chat")], ["ChatGPT"]),
    ("Cursor", [os.path.join(APPSUP, "Cursor")], [os.path.join(CACHES, "com.todesktop.230313mzl4w4u92")], ["Cursor"]),
    ("Windsurf", [os.path.join(APPSUP, "Windsurf")], [], ["Windsurf"]),
    ("Copilot", [], [os.path.join(CACHES, "com.microsoft.copilot-mac")], ["Copilot"]),
    ("Perplexity", [os.path.join(APPSUP, "Perplexity")], [os.path.join(CACHES, "ai.perplexity.mac")], ["Perplexity"]),
    ("LM Studio", [os.path.join(APPSUP, "LM Studio")], [os.path.join(CACHES, "ai.elementlabs.lmstudio")], ["LM Studio"]),
]


def find_ai_app():
    out = []
    for app, sup, caches, procs in AI_APPS:
        for base in existing(sup):  # Electron apps: only folders named Cache, Code Cache, GPUCache ...
            for p in find_named(base, maxdepth=4):
                out.append(item(rel_label(app, base, p), app, p, [p], procs=procs))
        for p in existing(caches):  # the app's own Library/Caches folder: everything inside
            out.append(item(f"{app} · Caches", app, p, [p], procs=procs))
    return out


DEV = [
    ("pip", [os.path.join(CACHES, "pip"), os.path.join(HOME, ".cache", "pip")], None),
    ("uv", [os.path.join(HOME, ".cache", "uv"), os.path.join(CACHES, "uv")], None),
    ("npm", [os.path.join(HOME, ".npm", "_cacache")], None),
    ("Yarn", [os.path.join(CACHES, "Yarn")], None),
    ("pnpm", [os.path.join(CACHES, "pnpm")], None),
    ("Homebrew", [os.path.join(CACHES, "Homebrew")], None),
    ("CocoaPods", [os.path.join(CACHES, "CocoaPods")], None),
    ("Gradle", [os.path.join(HOME, ".gradle", "caches")], None),
    ("Cargo", [os.path.join(HOME, ".cargo", "registry", "cache")], None),
    ("Go", [os.path.join(CACHES, "go-build")], None),
    ("conda", [os.path.join(HOME, d, "pkgs") for d in ("anaconda3", "miniconda3", "miniforge3", "mambaforge", "opt/anaconda3")],
     ["*.conda", "*.tar.bz2"]),
    ("Xcode", [os.path.join(XCODE, "DerivedData")], None),
]
DEV_PROCS = {"Xcode": ["Xcode"]}


def find_dev():
    out = []
    for app, paths, pats in DEV:
        for p in existing(paths):
            label = "Xcode DerivedData" if app == "Xcode" else f"{app} cache"
            out.append(item(label, app, p, [p], patterns=pats, top_only=bool(pats), procs=DEV_PROCS.get(app, ())))
    return out


def find_macx():
    return [item("App logs and crash reports", "Logs", LOGS, [LOGS])] if os.path.isdir(LOGS) else []


def find_xcode():
    out = []
    for kind in ("iOS DeviceSupport", "watchOS DeviceSupport", "tvOS DeviceSupport", "xrOS DeviceSupport"):
        base = os.path.join(XCODE, kind)
        for p in existing(glob.glob(os.path.join(base, "*"))):
            out.append(item(f"{kind} · {os.path.basename(p)}", "DeviceSupport", p, [base], mode="path", procs=["Xcode"]))
    sim = os.path.join(DEVELOPER, "CoreSimulator", "Caches")
    if os.path.isdir(sim):
        out.append(item("Simulator caches", "Simulator", sim, [sim], procs=["Simulator"]))
    arch = os.path.join(XCODE, "Archives")
    for p in existing(glob.glob(os.path.join(arch, "*", "*.xcarchive"))):
        out.append(item(f"Archive · {os.path.basename(p)}", "Archives", p, [arch], mode="path", procs=["Xcode"]))
    return out


INSTALLER_EXT = {".dmg", ".pkg", ".mpkg", ".zip", ".7z", ".rar", ".iso", ".xip"}


def find_installers():
    dl, out = downloads_folder(), []
    try:
        entries = list(os.scandir(dl))
    except OSError:
        return out
    for e in entries:
        try:
            if is_link(e) or os.path.splitext(e.name)[1].lower() not in INSTALLER_EXT:
                continue
            # .pkg can be a folder bundle; everything else must be a plain file
            if not (e.is_file(follow_symlinks=False) or (e.name.lower().endswith(".pkg") and e.is_dir(follow_symlinks=False))):
                continue
        except OSError:
            continue
        out.append(item(e.name, "Downloads", e.path, [dl], mode="path"))
    return out


# Library/Caches folders the generic App caches search leaves to other categories.
CACHES_SKIP = {"google", "microsoft edge", "bravesoftware", "vivaldi", "com.operasoftware.opera", "arc", "firefox",
               "mozilla", "pip", "uv", "yarn", "pnpm", "homebrew", "cocoapods", "go-build", "cloudkit",
               "familycircle", "geoservices", "pc-cleaner", "pc cleaner", "ms-playwright", "puppeteer"}


def generic_app_skip():
    skip = [p for _, bases, _ in BROWSERS for p in bases] + FIREFOX
    skip += [p for _, sup, caches, _ in AI_APPS for p in sup + caches]
    skip += [os.path.join(APPSUP, d) for d in ("Google", "Microsoft Edge", "BraveSoftware", "Firefox", "Steam")]
    return {norm(s) for s in skip}


def _app_name(folder):
    """com.spotify.client -> Spotify (good enough for grouping and the running-app check)."""
    if folder.count(".") >= 2 and " " not in folder:
        parts = [p for p in folder.split(".")[1:] if p.lower() not in ("mac", "macos", "app", "desktop", "client")]
        return (parts[0] if parts else folder.split(".")[-1]).capitalize()
    return folder


def find_app():
    skip, out = generic_app_skip(), []
    try:
        entries = list(os.scandir(CACHES))
    except OSError:
        entries = []
    for e in entries:
        try:
            if not e.is_dir(follow_symlinks=False) or is_link(e):
                continue
        except OSError:
            continue
        n = e.name
        if n.lower() in CACHES_SKIP or n.startswith((".", "com.apple.")) or norm(e.path) in skip:
            continue
        app = _app_name(n)
        out.append(item(f"{app} · Caches" if app != n else f"{n} · Caches", app, e.path, [e.path], procs=[app]))
    for p in find_named(APPSUP, maxdepth=3, skip=skip):
        rel = os.path.relpath(p, APPSUP)
        app = rel.split(os.sep)[0]
        if app.startswith("com.apple."):
            continue
        out.append(item(f"{app} · " + " · ".join(rel.split(os.sep)[1:]), app, p, [p], procs=[app]))
    return out


def find_files():
    return user_files.find_downloads(INSTALLER_EXT)


FINDERS = dict(temp=find_temp, browser=find_browser, app=find_app, ai_app=find_ai_app, dev=find_dev,
               macx=find_macx, models=find_models, xcode=find_xcode, installers=find_installers, files=find_files)
EXTRAS = ("files", "big")
