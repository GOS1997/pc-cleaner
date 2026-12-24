# PC Cleaner

A small junk-file cleaner for Windows and macOS. It scans your computer, shows how much space temp files, caches, old installers, the Recycle Bin and uninstall leftovers take, and cleans them safely. It never touches the operating system or your games, and your own files only ever go to the Recycle Bin / Trash, when you pick them.

English and Traditional Chinese (follows the Windows language, or pick one in Settings).

<p>
<img src="share/out/pc-cleaner-1.png" width="19%">
<img src="share/out/pc-cleaner-2.png" width="19%">
<img src="share/out/pc-cleaner-3.png" width="19%">
<img src="share/out/pc-cleaner-4.png" width="19%">
<img src="share/out/pc-cleaner-5.png" width="19%">
</p>

## Download

**[Go to the latest release](https://github.com/GOS1997/pc-cleaner/releases/latest)** and pick your file.

### Windows 10/11: `PC-Cleaner-Setup-x.y.z.exe` (about 15 MB)

- Double-click it. It installs for your user only (no admin prompt) into `%LOCALAPPDATA%\Programs\PC Cleaner`, adds a Start menu shortcut, and can be removed from Settings > Apps like any other app.
- The app is not code-signed, so Windows may show **"Windows protected your PC"**. Click **More info** > **Run anyway**. Some antivirus tools also flag apps packed with PyInstaller.
- The installer wizard is in English; the app itself is English or Chinese.

### Mac (Apple Silicon, M1 or newer, macOS 12+): `PC-Cleaner-x.y.z-mac.dmg`

The Mac version is new and has had little testing on real Macs yet. Try a scan first and look at what is listed before you clean.

1. Open the `.dmg` and drag **PC Cleaner** onto **Applications**.
2. Open PC Cleaner from Applications. macOS blocks it the first time because the app is not from an identified developer (no paid Apple certificate). Press **Done** (or **OK**).
3. Open **System Settings > Privacy & Security**, scroll down, and press **Open Anyway** next to "PC Cleaner was blocked". Confirm with your password. From then on it opens normally.
4. If macOS instead says the app "is damaged", open Terminal and run `xattr -dr com.apple.quarantine "/Applications/PC Cleaner.app"`, then open it again.

macOS may also ask to let PC Cleaner see your Downloads folder (for old installers) and to control Finder (only to empty the Trash). Saying no just skips those parts.

**Full Disk Access (optional):** without it, the Trash size is unknown and Safari's cache is skipped. To add both, turn on PC Cleaner in System Settings > Privacy & Security > Full Disk Access (Settings in the app has a button for it).

## What it cleans

| Category | What | How | In one-tap Clean |
|---|---|---|---|
| Temp files | `%TEMP%`, files older than 1 day | deleted | yes |
| Browser cache | Chrome / Edge / Brave / Firefox cache folders only (never cookies, logins, history) | deleted | yes |
| App caches | `Cache`, `Code Cache`, `GPUCache` folders of apps such as Discord, Teams, Spotify, VS Code | deleted | yes |
| AI app caches | the same cache folders inside ChatGPT, Claude, Cursor, Copilot (never chats or settings) | deleted | yes |
| Developer caches | pip, uv, npm, Yarn, pnpm, NuGet, Gradle, Cargo, Go, conda packages | deleted (downloaded again when needed) | yes |
| Windows extras / Mac extras | Windows: thumbnail cache, crash dumps, error reports. Mac: app logs and crash reports | deleted | yes |
| AI models | Hugging Face, PyTorch, Ollama, LM Studio models | Recycle Bin | off (can be turned on) |
| Graphics shader cache (Windows) | NVIDIA / AMD / DirectX shader caches | deleted | off (can be turned on) |
| Xcode extras (Mac) | old iOS DeviceSupport, simulator caches, Xcode archives | Trash | never: you tick each |
| Old installers | Windows `.exe .msi .zip .7z .iso`, Mac `.dmg .pkg .zip .iso` in Downloads | Recycle Bin / Trash | never: you tick each file |
| Uninstall leftovers | Windows AppData / ProgramData, Mac Application Support folders with no matching installed app, unused for 30 days | Recycle Bin / Trash | never: you tick each folder |
| Recycle Bin / Trash | empty it | permanent, after a confirm | never |

### Optional tools (off until you turn them on, never part of one-tap Clean)

- **Downloads files**: filter by type and age, tick, send to the Recycle Bin / Trash.
- **Large files**: a list of files over 500 MB in your personal folders. List only.
- **Apps** (Windows): size and, where known, about when each was last opened. Removing is left to Windows.

Also: a C: drive space bar, a **Biggest** list of everything sorted by size, plain-language help on every category, a check for running apps before cleaning (it never closes them), and **History** with a Restore button for anything sent to the Recycle Bin.

## Find files, and Ask AI (optional)

- **Find files** searches names and the text inside documents (txt, md, csv, docx, xlsx, pptx, PDF) in the folders you pick. It works offline and needs no AI. The index stays on your computer (it is not encrypted) and can be deleted in the app.
- **Ask AI** answers questions such as "which files are about knee rehab?" with files you can open. It is off until you set it up:
  - **On your computer:** [Ollama](https://ollama.com) or [LM Studio](https://lmstudio.ai). Nothing leaves your computer.
  - **Online, with your own API key:** GPT, Claude, Gemini, Grok, Muse, or another OpenAI-style address. File names, folders, dates and short excerpts are sent to that service, after you agree. API use is usually charged separately from a monthly plan, and not every service is available in every region.
- Keys are kept in Windows Credential Manager / the Mac Keychain. The AI cannot delete or change anything. Folders under Excluded folders are never searched or sent.
- Without Ask AI, the app does not use the network.

## Safety

- Only files inside each category's own folders can be deleted. Every path is checked again right before it is deleted, with links and junctions resolved.
- Always blocked on Windows: `C:\Windows`, Program Files, your Documents / Desktop / Pictures / Videos / Music / OneDrive.
- Always blocked on Mac: system folders (`/System`, `/Library`, `/Applications` ...), your Documents / Desktop / Pictures (and Photos library) / Movies / Music, iCloud Drive and cloud folders, Mail, Messages, Keychains, iPhone backups, every Apple `com.apple.*` folder.
- Both: game folders (Steam, Epic, Riot, Battle.net, Xbox, Minecraft launchers, emulators), any `.git` folder, and any folder you add under Settings > Excluded folders.
- Files in use are skipped, never forced. Runs without admin rights.
- Installers, leftovers and models go to the Recycle Bin / Trash first, so you can put them back from History (on a Mac without Full Disk Access, use Finder's Put Back instead).

**Use at your own risk.** Look at what is ticked before you press Clean. The software comes with no warranty (see [LICENSE](LICENSE)).

## Limits

- Caches grow back; apps and websites load a bit slower the first time after cleaning.
- Without admin rights, `C:\Windows\Temp` and the Windows Update cache are left alone; on the Mac, system caches are left alone.
- Leftover detection is a guess (portable apps can look orphaned), so nothing there is pre-ticked.
- Mac: Apple Silicon only for now; files are not locked while apps run, so the app asks you to quit apps whose cache it cleans.

## Run from source

```powershell
pip install -r requirements.txt
python -m pc_cleaner                  # open the app
python -m pc_cleaner --scan --items 5 # dry run in the console, deletes nothing
python tools\check_safety.py          # safety self-test in throw-away folders
python tools\check_finder.py          # file search; check_ai.py tests Ask AI with a fake AI
```

Build the installer (needs `pip install pyinstaller` and [Inno Setup 6](https://jrsoftware.org/isinfo.php)):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

Output: `build\installer\PC-Cleaner-Setup-<version>.exe`. On a Mac: `bash scripts/build_mac.sh` gives `build/installer/PC-Cleaner-<version>-mac.dmg`. GitHub Actions tests every push on Windows and macOS and attaches the `.dmg` to each `v*` release. Settings, history and logs are kept in `%USERPROFILE%\.pc-cleaner\`.

Built with Python, [pywebview](https://pywebview.flowrl.com/) and [Send2Trash](https://github.com/arsenetar/send2trash) and [pypdf](https://github.com/py-pdf/pypdf).

## Credits

Made by [GOS1997](https://github.com/GOS1997), with thanks to [ccc202](https://github.com/ccc202) (co-author).

## License

[MIT](LICENSE)
