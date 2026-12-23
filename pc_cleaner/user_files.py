"""Your own files: Downloads sorted by type, and large files in your personal folders.

Shared by Windows and macOS. Reads only.
- Downloads files can be sent to the Recycle Bin / Trash (picked one by one).
- Large files are listed only: their items have no allowed roots, so safety.is_safe
  refuses every delete, and the category's delete mode is "none".
"""
import os

from .safety import GAME_NAMES, BLOCKED_NAMES, BLOCKED_PREFIXES, HOME, IS_MAC, IS_WIN, downloads_folder, is_link, norm

# File type of a Downloads file, by extension. Anything else is "other".
KINDS = {
    "photo": {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".bmp", ".tif", ".tiff", ".raw", ".dng",
              ".cr2", ".nef", ".arw", ".svg"},
    "pdf": {".pdf"},
    "word": {".doc", ".docx", ".odt", ".rtf", ".pages"},
    "excel": {".xls", ".xlsx", ".xlsm", ".csv", ".ods", ".numbers"},
    "ppt": {".ppt", ".pptx", ".odp", ".key"},
    "video": {".mp4", ".mov", ".mkv", ".avi", ".wmv", ".webm", ".m4v", ".flv", ".3gp"},
}
KIND_OF = {ext: k for k, exts in KINDS.items() for ext in exts}
SKIP_NAMES = {"desktop.ini", "thumbs.db", ".ds_store", ".localized"}
CLOUD_ONLY = 0x00400000 | 0x00001000  # OneDrive "online-only" placeholder: reading it would download it


def kind(name):
    return KIND_OF.get(os.path.splitext(name)[1].lower(), "other")


def _cloud_only(entry):
    if not IS_WIN:
        return False
    try:
        return bool(entry.stat(follow_symlinks=False).st_file_attributes & CLOUD_ONLY)
    except OSError:
        return True


def _item(label, app, path, roots, mode="path"):
    return dict(label=label, app=app, path=path, roots=list(roots), mode=mode, procs=[], patterns=None, top_only=False)


def find_downloads(installer_ext):
    """Files directly in Downloads, except installers (they have their own category)."""
    dl, out = downloads_folder(), []
    try:
        entries = list(os.scandir(dl))
    except OSError:
        return out
    for e in entries:
        try:
            if is_link(e) or not e.is_file(follow_symlinks=False):
                continue
        except OSError:
            continue
        low = e.name.lower()
        if low in SKIP_NAMES or low.endswith((".crdownload", ".part", ".partial", ".download", ".tmp")):
            continue  # unfinished downloads
        if os.path.splitext(low)[1] in installer_ext or _cloud_only(e):
            continue
        out.append(_item(e.name, kind(e.name), e.path, [dl]))
    return out


def personal_folders():
    names = ["Documents", "Desktop", "Pictures", "Music", "Downloads"] + (["Movies"] if IS_MAC else ["Videos"])
    out = [downloads_folder()] + [os.path.join(HOME, n) for n in names]
    if IS_WIN:
        from .safety import _shell_folder
        out += [_shell_folder(n) for n in ("Personal", "Desktop", "My Pictures", "My Video", "My Music")]
    seen, uniq = set(), []
    for p in out:
        if p and os.path.isdir(p) and norm(p) not in seen:
            seen.add(norm(p))
            uniq.append(p)
    return uniq


def find_big(min_bytes, excluded=()):
    """Files of at least min_bytes in the personal folders. Listed only, never deleted."""
    excluded = {norm(x) for x in excluded}
    out, seen = [], set()
    stack = personal_folders()
    while stack:
        d = stack.pop()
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
                    if (low in BLOCKED_NAMES or low in GAME_NAMES or low.startswith(BLOCKED_PREFIXES)
                            or low in ("node_modules", "$recycle.bin", "site-packages", ".venv", "venv", "__pycache__")
                            or low.endswith((".photoslibrary", ".app", ".musiclibrary", ".tvlibrary"))):
                        continue
                    if norm(e.path) in excluded:
                        continue
                    stack.append(e.path)
                    continue
                if not e.is_file(follow_symlinks=False) or _cloud_only(e):
                    continue
                size = e.stat(follow_symlinks=False).st_size
            except OSError:
                continue
            if size >= min_bytes and norm(e.path) not in seen:
                seen.add(norm(e.path))
                folder = os.path.basename(os.path.dirname(e.path))
                out.append(_item(e.name, folder, e.path, []))
    return out
