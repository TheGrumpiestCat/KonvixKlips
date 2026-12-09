; Inno Setup recipe for the KonvixKlips installer. build.bat runs it; see README "Making a release".
; Installs for the current user only (no admin prompt), into %LOCALAPPDATA%\Programs\KonvixKlips.
; Your sessions, settings, key and watermark live in %LOCALAPPDATA%\KonvixKlips and are kept on update and
; uninstall; only the re-makeable temp and update folders there are removed on uninstall.
;
; Test builds: ISCC /DTest makes "KonvixKlips Test" with its own app ID, folder, shortcuts and Apps entry, so
; testing can never touch a real install (one sharing the real ID once overwrote the owner's real install).

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifdef Test
  #define AppName "KonvixKlips Test"
  #define AppGuid "9E4B2A71-3C5D-4F8E-B610-7A2C9D3E5F21"
#else
  #define AppName "KonvixKlips"
  #define AppGuid "5C1F3E0A-8B7D-4E52-9A61-3F2D7C4B9E10"
#endif

[Setup]
AppId={{{#AppGuid}}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=GrumpyCat
AppPublisherURL=https://github.com/TheGrumpiestCat/KonvixKlips
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=Output
OutputBaseFilename={#StringChange(AppName, " ", "-")}-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
SetupIconFile=KonvixKlips.ico
UninstallDisplayIcon={app}\KonvixKlips.exe
UninstallDisplayName={#AppName}
; Close a running KonvixKlips (this install's copy only) before replacing or removing its files. "force",
; because since 1.0.2 the app has no window to ask politely.
CloseApplications=force
; Only one KonvixKlips installer at a time (e.g. a manual install while an automatic update runs).
SetupMutex={#StringChange(AppName, " ", "")}Setup

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\engine\dist\KonvixKlips\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; Remove the previous version's program files first, so files it had and this one doesn't can't pile up.
[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\ui"

; On uninstall, also remove the re-makeable data: temp files and a downloaded update. Sessions, settings, the
; Gemini key, the watermark and the speech model stay, so reinstalling picks up where you left off.
[UninstallDelete]
Type: filesandordirs; Name: "{%LOCALAPPDATA}\KonvixKlips\temp"
Type: filesandordirs; Name: "{%LOCALAPPDATA}\KonvixKlips\update"
Type: files; Name: "{app}\updated_from.txt"

[Icons]
; The app ID lets Windows show KonvixKlips' own name on its notifications.
Name: "{group}\{#AppName}"; Filename: "{app}\KonvixKlips.exe"; AppUserModelID: "KonvixKlips"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\KonvixKlips.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\KonvixKlips.exe"; Description: "Start {#AppName} now"; Flags: nowait postinstall skipifsilent
; Automatic updates run this installer with /SILENT: start KonvixKlips again when they finish.
Filename: "{app}\KonvixKlips.exe"; Flags: nowait; Check: WizardSilent

[Code]
var
  Installed: String; // the version being replaced ('' on a fresh install)

// Never replace a newer installed version with an older one (e.g. an old installer downloaded again).
function InitializeSetup(): Boolean;
var
  Have, Mine: Int64;
begin
  Result := True;
  if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{{#AppGuid}}_is1',
                         'DisplayVersion', Installed)
     and StrToVersion(Installed, Have) and StrToVersion('{#AppVersion}', Mine)
     and (ComparePackedVersion(Have, Mine) > 0) then
  begin
    SuppressibleMsgBox('{#AppName} ' + Installed + ' is already installed, which is newer than this installer ({#AppVersion}). ' +
                       'Nothing was changed.', mbInformation, MB_OK, IDOK);
    Result := False;
  end;
end;

// Tell the app which version it was updated from, so Patch notes can show what's new since then.
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and (Installed <> '') and (Installed <> '{#AppVersion}') then
    SaveStringToFile(ExpandConstant('{app}\updated_from.txt'), Installed, False);
end;
