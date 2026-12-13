# PC Cleaner

A small junk-file cleaner for Windows. It scans your PC, shows how much space temp files, caches, old installers, the Recycle Bin and uninstall leftovers take, and cleans them safely. It never touches Windows, your personal files or your games.

English and Traditional Chinese (follows the Windows language, or pick one in Settings).

<p>
<img src="share/out/pc-cleaner-1.png" width="19%">
<img src="share/out/pc-cleaner-2.png" width="19%">
<img src="share/out/pc-cleaner-3.png" width="19%">
<img src="share/out/pc-cleaner-4.png" width="19%">
<img src="share/out/pc-cleaner-5.png" width="19%">
</p>

## Download

**[Download the latest installer](https://github.com/GOS1997/pc-cleaner/releases/latest)** (`PC-Cleaner-Setup-x.y.z.exe`, about 15 MB, Windows 10/11).

- Double-click it. It installs for your user only (no admin prompt) into `%LOCALAPPDATA%\Programs\PC Cleaner`, adds a Start menu shortcut, and can be removed from Settings > Apps like any other app.
- The app is not code-signed, so Windows may show **"Windows protected your PC"**. Click **More info** > **Run anyway**. Some antivirus tools also flag apps packed with PyInstaller.
- The installer wizard is in English; the app itself is English or Chinese.

## What it cleans

| Category | What | How | In one-tap Clean |
|---|---|---|---|
| Temp files | `%TEMP%`, files older than 1 day | deleted | yes |
| Browser cache | Chrome / Edge / Brave / Firefox cache folders only (never cookies, logins, history) | deleted | yes |
| App caches | `Cache`, `Code Cache`, `GPUCache` folders of apps such as Discord, Teams, Spotify, VS Code | deleted | yes |
| AI app caches | the same cache folders inside ChatGPT, Claude, Cursor, Copilot (never chats or settings) | deleted | yes |
| Developer caches | pip, uv, npm, Yarn, pnpm, NuGet, Gradle, Cargo, Go, conda packages | deleted (downloaded again when needed) | yes |
| Windows extras | thumbnail cache, crash dumps, error reports | deleted | yes |
| AI models | Hugging Face, PyTorch, Ollama, LM Studio models | Recycle Bin | off (can be turned on) |
| Graphics shader cache | NVIDIA / AMD / DirectX shader caches | deleted | off (can be turned on) |
| Old installers | `.exe .msi .zip .7z .iso` in Downloads | Recycle Bin | never: you tick each file |
| Uninstall leftovers | AppData / ProgramData folders with no matching installed program, unused for 30 days | Recycle Bin | never: you tick each folder |
| Recycle Bin | empty it | permanent, after a confirm | never |

Also: a C: drive space bar, a **Biggest** list of everything sorted by size, plain-language help on every category, a check for running apps before cleaning (it never closes them), and **History** with a Restore button for anything sent to the Recycle Bin.

## Safety

- Only files inside each category's own folders can be deleted. Every path is checked again right before it is deleted, with links and junctions resolved.
- Always blocked: `C:\Windows`, Program Files, your Documents / Desktop / Pictures / Videos / Music / OneDrive, game folders (Steam, Epic, Riot, Battle.net, Xbox, Minecraft launchers, emulators), any `.git` folder, and any folder you add under Settings > Excluded folders.
- Files in use are skipped, never forced. Runs without admin rights.
- Installers, leftovers and models go to the Recycle Bin first, so you can put them back from History.

**Use at your own risk.** Look at what is ticked before you press Clean. The software comes with no warranty (see [LICENSE](LICENSE)).

## Limits

- Caches grow back; apps and websites load a bit slower the first time after cleaning.
- Without admin rights, `C:\Windows\Temp` and the Windows Update cache are left alone.
- Leftover detection is a guess (portable apps can look orphaned), so nothing there is pre-ticked.
- Windows only for now. A Mac version may follow.

## Run from source

```powershell
pip install -r requirements.txt
python -m pc_cleaner                  # open the app
python -m pc_cleaner --scan --items 5 # dry run in the console, deletes nothing
python tools\check_safety.py          # safety self-test in throw-away folders
```

Build the installer (needs `pip install pyinstaller` and [Inno Setup 6](https://jrsoftware.org/isinfo.php)):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

Output: `build\installer\PC-Cleaner-Setup-<version>.exe`. Settings, history and logs are kept in `%USERPROFILE%\.pc-cleaner\`.

Built with Python, [pywebview](https://pywebview.flowrl.com/) and [Send2Trash](https://github.com/arsenetar/send2trash).

## License

[MIT](LICENSE)
