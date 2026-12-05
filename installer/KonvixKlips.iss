; Inno Setup recipe for the KonvixKlips installer. build.bat runs it; see README "Making a release".
; Installs for the current user only (no admin prompt), into %LOCALAPPDATA%\Programs\KonvixKlips.
; Your sessions, settings and key live in %LOCALAPPDATA%\KonvixKlips and are kept on update and uninstall.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{5C1F3E0A-8B7D-4E52-9A61-3F2D7C4B9E10}
AppName=KonvixKlips
AppVersion={#AppVersion}
AppPublisher=GrumpyCat
AppPublisherURL=https://github.com/TheGrumpiestCat/KonvixKlips
DefaultDirName={localappdata}\Programs\KonvixKlips
DefaultGroupName=KonvixKlips
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename=KonvixKlips-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
SetupIconFile=KonvixKlips.ico
UninstallDisplayIcon={app}\KonvixKlips.exe
UninstallDisplayName=KonvixKlips
; Close a running KonvixKlips before replacing its files.
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\engine\dist\KonvixKlips\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; Remove files from older versions that this version no longer has.
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
; The app ID lets Windows show KonvixKlips' own name on its notifications.
Name: "{group}\KonvixKlips"; Filename: "{app}\KonvixKlips.exe"; AppUserModelID: "KonvixKlips"
Name: "{userdesktop}\KonvixKlips"; Filename: "{app}\KonvixKlips.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\KonvixKlips.exe"; Description: "Start KonvixKlips now"; Flags: nowait postinstall skipifsilent
; Automatic updates run this installer with /SILENT: start KonvixKlips again when they finish.
Filename: "{app}\KonvixKlips.exe"; Flags: nowait; Check: WizardSilent
