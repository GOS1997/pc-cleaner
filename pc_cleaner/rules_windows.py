"""Where each category looks on Windows.

Each finder returns a list of item dicts:
  label   what the user sees ("Chrome · Default · Cache")
  app     group name for Advanced per-app switches ("Chrome")
  path    the folder or file
  roots   allowed roots for safety.is_safe
  mode    "contents" = delete the files inside, keep the folder
          "path"     = delete the folder/file itself
  patterns  optional file name patterns (only these files count / are deleted)
  top_only  only look at files directly inside path (no sub folders)
  procs   process names that lock these files (for the running-app check)
"""
import glob
import os

from . import user_files

from .safety import HOME, LOCAL, ROAMING, LOCALLOW, downloads_folder, is_link, norm

TEMP = os.environ.get("TEMP", os.path.join(LOCAL, "Temp"))

CACHE_NAMES = {"cache", "code cache", "gpucache", "dawncache", "dawnwebgpucache",
               "dawngraphitecache", "graphitedawncache", "shadercache", "grshadercache"}

# ---------------------------------------------------------------- categories
# key, name, colour, icon, default-on in one-tap Clean, pick ("auto" = in one-tap
# Clean when switched on; "manual" = always ticked by hand), delete ("direct"/"trash")
CATEGORIES = [
    dict(id="temp", name="Temp files", color="#FF9F0A", icon="clock", default=True, pick="auto", delete="direct", aged=True,
         short="Leftovers from installs and apps",
         help="Files programs put in the Windows temp folder and forgot. Only files older than the minimum age are removed. "
              "If deleted: nothing you use is lost; a program that is running may keep a few files open, those are skipped."),
    dict(id="browser", name="Browser cache", color="#BF5AF2", icon="globe", default=True, pick="auto", delete="direct",
         short="Saved copies of web pages",
         help="Images and scripts that Chrome, Edge, Brave, Vivaldi, Opera and Firefox keep so pages open faster. "
              "Cookies, logins, history and bookmarks are never touched. "
              "If deleted: websites load a little slower the first time, then the cache fills up again."),
    dict(id="app", name="App caches", color="#FF375F", icon="grid", default=True, pick="auto", delete="direct",
         short="Discord, Zoom, Slack, VS Code ...",
         help="Cache folders of desktop apps (only folders named exactly Cache, Code Cache, GPUCache and similar). "
              "Chats, settings and logins are kept. "
              "If deleted: the app may open a bit slower once and rebuilds the cache by itself."),
    dict(id="ai_app", name="AI app caches", color="#0A84FF", icon="spark", default=True, pick="auto", delete="direct",
         short="Claude, ChatGPT, Cursor, Copilot",
         help="The same kind of cache folders inside AI desktop apps. Conversations, settings, logins and ~/.claude are never touched. "
              "If deleted: the app may open a bit slower once."),
    dict(id="dev", name="Developer caches", color="#64D2FF", icon="code", default=True, pick="auto", delete="direct",
         short="pip, npm, uv, NuGet, Gradle ...",
         help="Packages that pip, uv, npm, Yarn, NuGet, Gradle, Cargo, Go and conda downloaded before. "
              "Your projects and installed packages keep working. "
              "If deleted: the next install of the same package downloads it again."),
    dict(id="winx", name="Windows extras", color="#FFD60A", icon="window", default=True, pick="auto", delete="direct",
         short="Thumbnails, crash dumps, error reports",
         help="Picture thumbnails, crash dumps, Windows error reports and the old Internet Explorer cache. "
              "If deleted: Windows rebuilds thumbnails when you open a folder; old crash reports are gone."),
    dict(id="models", name="AI models", color="#5E5CE6", icon="cube", default=False, pick="auto", delete="trash",
         short="Hugging Face, Ollama, LM Studio",
         help="AI models you or your programs downloaded. These are not junk: a project that uses one has to download it again "
              "(often several GB). Off by default; tick only models you no longer use."),
    dict(id="shader", name="Graphics shader cache", color="#30D158", icon="chip", default=False, pick="auto", delete="direct",
         short="NVIDIA / AMD / DirectX shaders",
         help="Shaders the graphics driver prepared for games and apps. "
              "If deleted: games may stutter for a while as the driver rebuilds them, and the cache grows back. Off by default."),
    dict(id="installers", name="Old installers", color="#FF453A", icon="box", default=False, pick="manual", delete="trash",
         short="Setup files in Downloads",
         help="Installers and archives (.exe .msi .msix .zip .7z .iso) in your Downloads folder, biggest first. "
              "Tick the ones you no longer need; they go to the Recycle Bin."),
    dict(id="leftovers", name="Uninstall leftovers", color="#AC8E68", icon="ghost", default=False, pick="manual", delete="trash",
         short="Folders of removed programs",
         help="Folders in AppData and ProgramData that do not match any installed program. This is a guess: portable apps and "
              "tools without an installer can show up here too. Nothing is ticked for you; ticked folders go to the Recycle Bin."),
    dict(id="files", name="Downloads files", color="#40C8E0", icon="doc", default=False, pick="manual", delete="trash", extra=True,
         short="Photos, PDF, Word, Excel ... in Downloads",
         help="Everything else in your Downloads folder, sorted by type and age. Nothing is ticked for you: these may be "
              "files you still need. Ticked files go to the Recycle Bin and can be put back from History."),
    dict(id="big", name="Large files", color="#FF9F0A", icon="weight", default=False, pick="manual", delete="none", extra=True, view=True,
         short="Big files in your own folders",
         help="Files of {min} or more in Documents, Desktop, Pictures, Videos, Music and Downloads. Listed only: nothing "
              "can be deleted from this page. Use the folder button to look at one and decide yourself."),
    dict(id="apps", name="Apps", color="#30D158", icon="grid", default=False, pick="manual", delete="none", extra=True, view=True,
         short="Size and when you last opened each app",
         help="Installed programs and Store apps, the ones not opened for the longest time first. Last opened is an estimate "
              "from Windows' own records of apps started from Start, the taskbar or a shortcut; 'unknown' means Windows "
              "kept no record. To remove an app, use Windows' Installed apps page (button below)."),
    dict(id="bin", name="Recycle Bin", color="#8E8E93", icon="trash", default=False, pick="manual", delete="bin",
         short="Files you deleted before",
         help="Everything in the Recycle Bin. Emptying it is permanent, so it is never part of one-tap Clean."),
]
CAT = {c["id"]: c for c in CATEGORIES}


# ---------------------------------------------------------------- helpers
def find_named(base, names=CACHE_NAMES, maxdepth=4, skip=()):
    """Folders below `base` whose name is in `names` (case-insensitive).
    Does not descend into a match, into links, or into `skip` (norm'd paths)."""
    out = []

    def walk(d, depth):
        try:
            with os.scandir(d) as it:
                entries = list(it)
        except OSError:
            return
        for e in entries:
            try:
                if not e.is_dir(follow_symlinks=False) or is_link(e):
                    continue
            except OSError:
                continue
            if norm(e.path) in skip:
                continue
            if e.name.lower() in names:
                out.append(e.path)
            elif depth < maxdepth:
                walk(e.path, depth + 1)

    if os.path.isdir(base):
        walk(base, 1)
    return out


def item(label, app, path, roots, mode="contents", procs=(), patterns=None, top_only=False):
    return dict(label=label, app=app, path=path, roots=list(roots), mode=mode,
                procs=[p.lower() for p in procs], patterns=patterns, top_only=top_only)


def existing(paths):
    seen, out = set(), []
    for p in paths:
        if p and os.path.isdir(p) and norm(p) not in seen:
            seen.add(norm(p))
            out.append(p)
    return out


def rel_label(app, base, path):
    rel = os.path.relpath(path, base)
    return f"{app} · " + rel.replace("\\", " · ")


# ---------------------------------------------------------------- finders
def find_temp():
    return [item("Windows temp folder", "Temp", TEMP, [TEMP])] if os.path.isdir(TEMP) else []


BROWSERS = [
    ("Chrome", os.path.join(LOCAL, "Google", "Chrome", "User Data"), ["chrome.exe"]),
    ("Edge", os.path.join(LOCAL, "Microsoft", "Edge", "User Data"), ["msedge.exe"]),
    ("Brave", os.path.join(LOCAL, "BraveSoftware", "Brave-Browser", "User Data"), ["brave.exe"]),
    ("Vivaldi", os.path.join(LOCAL, "Vivaldi", "User Data"), ["vivaldi.exe"]),
    ("Opera", os.path.join(LOCAL, "Opera Software", "Opera Stable"), ["opera.exe"]),
    ("Opera GX", os.path.join(LOCAL, "Opera Software", "Opera GX Stable"), ["opera.exe"]),
]


def browser_roots():
    roots = [b[1] for b in BROWSERS] + [os.path.join(LOCAL, "Mozilla", "Firefox", "Profiles")]
    return [r for r in roots]


def find_browser():
    out = []
    for app, base, procs in BROWSERS:
        for p in find_named(base, maxdepth=2):
            out.append(item(rel_label(app, base, p), app, p, [p], procs=procs))
    ff = os.path.join(LOCAL, "Mozilla", "Firefox", "Profiles")
    for prof in existing(glob.glob(os.path.join(ff, "*"))):
        for sub in ("cache2", "startupCache", "thumbnails"):
            p = os.path.join(prof, sub)
            if os.path.isdir(p):
                out.append(item(rel_label("Firefox", ff, p), "Firefox", p, [p], procs=["firefox.exe"]))
    return out


AI_APPS = [
    ("Claude", [os.path.join(ROAMING, "Claude"), os.path.join(LOCAL, "Claude-Data"),
                os.path.join(LOCAL, "Packages", "Claude_*", "LocalCache", "Roaming", "Claude"),
                os.path.join(LOCAL, "Packages", "AnthropicPBC*", "LocalCache", "Roaming", "Claude")], ["claude.exe"]),
    ("ChatGPT", [os.path.join(ROAMING, "ChatGPT"),
                 os.path.join(LOCAL, "Packages", "OpenAI.ChatGPT*", "LocalCache", "Roaming", "ChatGPT")], ["chatgpt.exe"]),
    ("Cursor", [os.path.join(ROAMING, "Cursor")], ["cursor.exe"]),
    ("Windsurf", [os.path.join(ROAMING, "Windsurf")], ["windsurf.exe"]),
    ("Copilot", [os.path.join(LOCAL, "Packages", "Microsoft.Copilot_*", "LocalState")], ["copilot.exe"]),
    ("Perplexity", [os.path.join(ROAMING, "Perplexity")], ["perplexity.exe"]),
    ("LM Studio", [os.path.join(ROAMING, "LM Studio")], ["lm studio.exe"]),
]


def ai_roots():
    out = []
    for _, pats, _ in AI_APPS:
        for pat in pats:
            out += glob.glob(pat)
    return out


def find_ai_app():
    out = []
    for app, pats, procs in AI_APPS:
        for pat in pats:
            for base in existing(glob.glob(pat)):
                for p in find_named(base, maxdepth=5):
                    out.append(item(rel_label(app, base, p), app, p, [p], procs=procs))
    return out


DEV = [
    ("pip", [os.path.join(LOCAL, "pip", "cache"), os.path.join(HOME, ".cache", "pip")], None),
    ("uv", [os.path.join(LOCAL, "uv", "cache"), os.path.join(HOME, ".cache", "uv")], None),
    ("npm", [os.path.join(LOCAL, "npm-cache"), os.path.join(ROAMING, "npm-cache")], None),
    ("Yarn", [os.path.join(LOCAL, "Yarn", "Cache")], None),
    ("pnpm", [os.path.join(LOCAL, "pnpm-cache")], None),
    ("NuGet", [os.path.join(LOCAL, "NuGet", "v3-cache"), os.path.join(LOCAL, "NuGet", "Cache"),
               os.path.join(HOME, ".nuget", "packages")], None),
    ("Gradle", [os.path.join(HOME, ".gradle", "caches")], None),
    ("Cargo", [os.path.join(HOME, ".cargo", "registry", "cache")], None),
    ("Go", [os.path.join(LOCAL, "go-build")], None),
    ("conda", [os.path.join(HOME, d, "pkgs") for d in ("anaconda3", "miniconda3", "miniforge3", "mambaforge")],
     ["*.conda", "*.tar.bz2"]),
]


def find_dev():
    out = []
    for app, paths, pats in DEV:
        for p in existing(paths):
            out.append(item(f"{app} cache", app, p, [p],
                            patterns=pats, top_only=bool(pats)))
    return out


def find_winx():
    out = []
    exp = os.path.join(LOCAL, "Microsoft", "Windows", "Explorer")
    if os.path.isdir(exp):
        out.append(item("Thumbnail cache", "Thumbnails", exp, [exp], patterns=["thumbcache_*.db"], top_only=True))
    for app, p in [("Crash dumps", os.path.join(LOCAL, "CrashDumps")),
                   ("Error reports", os.path.join(LOCAL, "Microsoft", "Windows", "WER", "ReportArchive")),
                   ("Error reports", os.path.join(LOCAL, "Microsoft", "Windows", "WER", "ReportQueue")),
                   ("Internet cache", os.path.join(LOCAL, "Microsoft", "Windows", "INetCache"))]:
        if os.path.isdir(p):
            out.append(item(f"{app} · {os.path.basename(p)}", app, p, [p]))
    return out


SHADER = [
    ("NVIDIA", os.path.join(LOCAL, "NVIDIA", "DXCache")),
    ("NVIDIA", os.path.join(LOCAL, "NVIDIA", "GLCache")),
    ("NVIDIA", os.path.join(LOCALLOW, "NVIDIA", "PerDriverVersion", "DXCache")),
    ("NVIDIA", os.path.join(LOCALLOW, "NVIDIA", "PerDriverVersion", "GLCache")),
    ("AMD", os.path.join(LOCAL, "AMD", "DxCache")),
    ("AMD", os.path.join(LOCAL, "AMD", "DxcCache")),
    ("AMD", os.path.join(LOCAL, "AMD", "GLCache")),
    ("AMD", os.path.join(LOCAL, "AMD", "VkCache")),
    ("DirectX", os.path.join(LOCAL, "D3DSCache")),
    ("Intel", os.path.join(LOCAL, "Intel", "ShaderCache")),
]


def find_shader():
    return [item(f"{app} · {os.path.basename(p)}", app, p, [p]) for app, p in SHADER if os.path.isdir(p)]


def models_roots():
    hf = os.environ.get("HF_HOME") or os.path.join(HOME, ".cache", "huggingface")
    return dict(
        hf=os.path.join(hf, "hub"),
        torch=os.path.join(HOME, ".cache", "torch", "hub"),
        whisper=os.path.join(HOME, ".cache", "whisper"),
        st=os.path.join(HOME, ".cache", "torch", "sentence_transformers"),
        ollama=os.environ.get("OLLAMA_MODELS") or os.path.join(HOME, ".ollama", "models"),
        lms=[os.path.join(HOME, ".lmstudio", "models"), os.path.join(HOME, ".cache", "lm-studio", "models")],
    )


def find_models():
    r, out = models_roots(), []
    for p in existing(glob.glob(os.path.join(r["hf"], "models--*")) + glob.glob(os.path.join(r["hf"], "datasets--*"))):
        name = os.path.basename(p).split("--", 1)[1].replace("--", "/")
        kind = "dataset" if os.path.basename(p).startswith("datasets") else "model"
        out.append(item(f"Hugging Face {kind} · {name}", "Hugging Face", p, [r["hf"]], mode="path"))
    ck = os.path.join(r["torch"], "checkpoints")
    for p in glob.glob(os.path.join(ck, "*")):
        if os.path.isfile(p):
            out.append(item(f"PyTorch · {os.path.basename(p)}", "PyTorch", p, [ck], mode="path"))
    for p in existing(glob.glob(os.path.join(r["st"], "*"))):
        out.append(item(f"Sentence Transformers · {os.path.basename(p)}", "PyTorch", p, [r["st"]], mode="path"))
    for p in glob.glob(os.path.join(r["whisper"], "*.pt")):
        out.append(item(f"Whisper · {os.path.basename(p)}", "Whisper", p, [r["whisper"]], mode="path"))
    if os.path.isdir(r["ollama"]):
        out.append(item("Ollama · all models", "Ollama", r["ollama"], [os.path.dirname(r["ollama"])],
                        mode="path", procs=["ollama.exe", "ollama app.exe"]))
    for base in existing(r["lms"]):
        for p in existing(glob.glob(os.path.join(base, "*", "*"))):
            out.append(item(f"LM Studio · {os.path.relpath(p, base).replace(os.sep, '/')}", "LM Studio", p, [base],
                            mode="path", procs=["lm studio.exe"]))
    return out


INSTALLER_EXT = {".exe", ".msi", ".msix", ".msixbundle", ".appx", ".zip", ".7z", ".rar", ".iso"}
CLOUD_ONLY = 0x00400000 | 0x00001000  # RECALL_ON_DATA_ACCESS | OFFLINE (OneDrive placeholders)


def find_installers():
    dl, out = downloads_folder(), []
    try:
        entries = list(os.scandir(dl))
    except OSError:
        return out
    for e in entries:
        try:
            if not e.is_file(follow_symlinks=False) or is_link(e):
                continue
            if os.path.splitext(e.name)[1].lower() not in INSTALLER_EXT:
                continue
            if e.stat().st_file_attributes & CLOUD_ONLY:
                continue
        except OSError:
            continue
        out.append(item(e.name, "Downloads", e.path, [dl], mode="path"))
    return out


def generic_app_skip():
    """Places the generic App caches search must not look into."""
    skip = [os.path.join(LOCAL, d) for d in ("Packages", "Temp", "Programs", "Mozilla", "Google", "BraveSoftware",
                                             "Vivaldi", "Opera Software", "NVIDIA", "AMD", "Intel", "D3DSCache",
                                             "pip", "uv", "npm-cache", "Yarn", "pnpm-cache", "NuGet", "go-build",
                                             "CrashDumps", "Microsoft\\Windows", "Microsoft\\Edge")]
    skip += [os.path.join(ROAMING, d) for d in ("npm-cache", "Microsoft\\Windows")]
    skip += browser_roots() + ai_roots()
    return {norm(s) for s in skip}


def find_app():
    skip, out = generic_app_skip(), []
    for base in (ROAMING, LOCAL, LOCALLOW):
        for p in find_named(base, maxdepth=4, skip=skip):
            rel = os.path.relpath(p, base)
            app = rel.split(os.sep)[0]
            out.append(item(f"{app} · " + " · ".join(rel.split(os.sep)[1:]), app, p, [p],
                            procs=[app + ".exe"]))
    return out


def find_files():
    return user_files.find_downloads(INSTALLER_EXT)


def find_apps():
    from .apps_windows import find_apps as f
    return f()


FINDERS = dict(temp=find_temp, browser=find_browser, app=find_app, ai_app=find_ai_app, dev=find_dev,
               winx=find_winx, models=find_models, shader=find_shader, installers=find_installers,
               files=find_files, apps=find_apps)
EXTRAS = ("files", "big", "apps")
