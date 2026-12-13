; Inno Setup script: builds build\installer\PC-Cleaner-Setup-<version>.exe
; Run through scripts\build.ps1 (it passes /DAppVersion=...).
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6F1C2A4E-8B7D-4E35-9A61-3C2B1A0F9E77}
AppName=PC Cleaner
AppVersion={#AppVersion}
AppPublisher=PC Cleaner
DefaultDirName={localappdata}\Programs\PC Cleaner
DefaultGroupName=PC Cleaner
DisableProgramGroupPage=yes
; Per-user install: no admin prompt.
PrivilegesRequired=lowest
OutputDir=..\build\installer
OutputBaseFilename=PC-Cleaner-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\PC Cleaner.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\build\dist\PC Cleaner\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\PC Cleaner"; Filename: "{app}\PC Cleaner.exe"
Name: "{autodesktop}\PC Cleaner"; Filename: "{app}\PC Cleaner.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\PC Cleaner.exe"; Description: "{cm:LaunchProgram,PC Cleaner}"; Flags: nowait postinstall skipifsilent
