"""Installed apps with size and an estimate of when each was last opened (Windows). Reads only.

Sources
- Programs: the Uninstall keys in the registry (what Settings > Installed apps lists).
- Store apps: the AppModel package repository in the registry (size is unknown: Windows locks their folder).
- Last used: UserAssist, where Explorer counts apps started from Start, the taskbar or a shortcut.
  It misses apps started in other ways, so the time is an estimate and "unknown" is common.
"""
import codecs
import os
import re
import struct
import winreg

from .safety import LOCAL, ROAMING, PROGRAMDATA, WINDIR, is_link

# Known-folder ids UserAssist uses instead of the real path.
FOLDER_IDS = {
    "{6D809377-6AF0-444B-8957-A3773F02200E}": os.environ.get("ProgramW6432", r"C:\Program Files"),
    "{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}": os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
    "{905E63B6-C1BF-494E-B29C-65B732D3D21A}": os.environ.get("ProgramFiles", r"C:\Program Files"),
    "{F38BF404-1D43-42F2-9305-67DE0B28FC23}": WINDIR,
    "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}": os.path.join(WINDIR, "System32"),
    "{D65231B0-B2F1-4857-A4CE-A8E7C6EA7D27}": os.path.join(WINDIR, "SysWOW64"),
    "{F1B32785-6FBA-4FCF-9D55-7B8E7F157091}": LOCAL,
    "{3EB685DB-65F9-4CF6-A03A-E3EF65729F3D}": ROAMING,
    "{0139D44E-6AFE-49F2-8690-3DAFCAE6FFB8}": os.path.join(PROGRAMDATA, "Microsoft", "Windows", "Start Menu", "Programs"),
    "{A77F5D77-2E2B-44C3-A6A2-ABA601054A51}": os.path.join(ROAMING, "Microsoft", "Windows", "Start Menu", "Programs"),
    "{9E3995AB-1F9C-4F13-B827-48B24B6C7174}": os.path.join(ROAMING, "Microsoft", "Internet Explorer", "Quick Launch",
                                                           "User Pinned"),
}
# Store packages that are parts of Windows, not apps people chose.
STORE_SKIP = ("microsoft.vclibs", "microsoft.net", "microsoft.ui.xaml", "microsoft.windowsappruntime", "microsoft.directx",
              "microsoft.services.store", "microsoft.aad", "microsoft.windows.", "microsoft.ecapp", "microsoft.lockapp",
              "microsoft.accountscontrol", "microsoft.asynctextservice", "microsoft.bioenrollment", "microsoft.creddialoghost",
              "microsoft.ink.", "microsoft.aifabric", "microsoft.languageexperiencepack", "windows.", "microsoftwindows.",
              "microsoft.storepurchaseapp", "microsoft.desktopappinstaller", "microsoft.webpimageextension",
              "microsoft.vp9videoextensions", "microsoft.heifimageextension", "microsoft.hevcvideoextension",
              "microsoft.av1videoextension", "microsoft.avcencodervideoextension", "microsoft.webmediaextensions",
              "microsoft.rawimageextension", "microsoft.mpeg2videoextension", "microsoftcorporationii.winappruntime",
              "ncsiuwpapp", "microsoft.sechealthui", "microsoft.xboxgamecallableui", "microsoft.gamingservices")


def tok(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def _filetime(ft):
    return (ft - 116444736000000000) / 1e7 if ft > 0 else 0.0


def user_assist():
    """[(path or app id, last run as unix time)] from UserAssist."""
    out = []
    base = r"Software\Microsoft\Windows\CurrentVersion\Explorer\UserAssist"
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, base)
    except OSError:
        return out
    for i in range(winreg.QueryInfoKey(root)[0]):
        try:
            count = winreg.OpenKey(root, winreg.EnumKey(root, i) + r"\Count")
        except OSError:
            continue
        for j in range(winreg.QueryInfoKey(count)[1]):
            try:
                name, data, _ = winreg.EnumValue(count, j)
            except OSError:
                continue
            if not isinstance(data, bytes) or len(data) < 68:
                continue
            when = _filetime(struct.unpack_from("<q", data, 60)[0])
            if when <= 0:
                continue
            name = codecs.decode(name, "rot13")
            for gid, path in FOLDER_IDS.items():
                if name.upper().startswith(gid):
                    name = path + name[len(gid):]
                    break
            out.append((name, when))
    return out


def _val(key, name):
    try:
        return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return None


def programs():
    seen, out = set(), []
    for hive, view in [(winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY),
                       (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
                       (winreg.HKEY_CURRENT_USER, 0)]:
        try:
            root = winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\Uninstall", 0, winreg.KEY_READ | view)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(root)[0]):
            try:
                sub = winreg.OpenKey(root, winreg.EnumKey(root, i))
            except OSError:
                continue
            name = _val(sub, "DisplayName")
            if not name or _val(sub, "SystemComponent") == 1 or _val(sub, "ParentKeyName") \
                    or _val(sub, "ReleaseType") in ("Update", "Hotfix", "Security Update"):
                continue
            if tok(name) in seen:
                continue
            seen.add(tok(name))
            loc = (_val(sub, "InstallLocation") or "").strip().strip('"')
            icon = (_val(sub, "DisplayIcon") or "").split(",")[0].strip().strip('"')
            if not loc and icon.lower().endswith(".exe"):
                loc = os.path.dirname(icon)
            est = _val(sub, "EstimatedSize")
            out.append(dict(name=name, publisher=_val(sub, "Publisher") or "", loc=loc if os.path.isdir(loc) else "",
                            exe=icon if icon.lower().endswith(".exe") else "",
                            size=int(est) * 1024 if isinstance(est, int) and est > 0 else 0, store=False, family=""))
    return out


def store_apps():
    out, seen = [], set()
    try:
        root = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\Local Settings\Software\Microsoft\Windows"
                                                        r"\CurrentVersion\AppModel\Repository\Packages")
    except OSError:
        return out
    for i in range(winreg.QueryInfoKey(root)[0]):
        full = winreg.EnumKey(root, i)
        family = full.split("_")[0]
        if family.lower().startswith(STORE_SKIP) or family.lower() in seen:
            continue
        try:
            name = _val(winreg.OpenKey(root, full), "DisplayName") or ""
        except OSError:
            continue
        if not name or name.startswith(("@", "ms-resource:")) or ("." in name and " " not in name):
            continue  # resource strings and component names, not apps
        if re.search(r"runtime|utility|tcui|winget|printer", name, re.I) or tok(name) in seen:
            continue  # helper parts of other apps, and the same app twice
        seen.add(family.lower())
        seen.add(tok(name))
        out.append(dict(name=name, publisher="", loc="", exe="", size=0, store=True, family=family))
    return out


def folder_size(path, limit=200000, skip=()):
    """Size of an install folder (gives up after `limit` files: then 0 = unknown)."""
    total, n, stack = 0, 0, [path]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    if is_link(e):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        if os.path.normcase(os.path.normpath(e.path)) not in skip:
                            stack.append(e.path)
                    elif e.is_file(follow_symlinks=False):
                        total += e.stat(follow_symlinks=False).st_size
                        n += 1
                        if n > limit:
                            return 0
        except OSError:
            continue
    return total


def last_used(app, runs):
    """Newest UserAssist time that belongs to this app, or 0 (unknown)."""
    best = 0.0
    loc = os.path.normcase(app["loc"]).rstrip("\\") + "\\" if app["loc"] else None
    exe = os.path.normcase(app["exe"]) if app["exe"] else None
    name = tok(app["name"])
    fam = app["family"].lower()
    for path, when in runs:
        low = os.path.normcase(path)
        hit = (fam and low.startswith(fam)) or (loc and low.startswith(loc)) or (exe and low == exe)
        if not hit and low.endswith(".lnk") and len(name) >= 4:
            hit = tok(os.path.splitext(os.path.basename(low))[0]) == name
        if hit:
            best = max(best, when)
    return best


def find_apps():
    runs = user_assist()
    out = []
    apps = programs() + store_apps()
    locs = {os.path.normcase(os.path.normpath(a["loc"])) for a in apps if a["loc"]}
    for a in apps:
        if not a["size"] and a["loc"]:
            # leave out apps installed inside this one (Steam's games): they are listed on their own
            own = os.path.normcase(os.path.normpath(a["loc"]))
            a["size"] = folder_size(a["loc"], skip=locs - {own})
        out.append(dict(label=a["name"], app=a["publisher"] or ("Microsoft Store" if a["store"] else ""),
                        path=a["loc"], roots=[], mode="path", procs=[], patterns=None, top_only=False,
                        app_size=a["size"], last_used=last_used(a, runs), store=a["store"]))
    return out
