; Halo — Inno Setup script
; ========================
; Builds Halo-Setup-<version>.exe from the PyInstaller onedir output
; (dist\Halo) with the portable tools folder already copied next to
; Halo.exe by the release workflow. Per-user install: no admin
; rights needed, nothing written outside the user's own folders.
;
; Compile (from the repo root):
;   ISCC /DAppVersion=1.0.0 packaging\halo.iss

#define AppName "Halo"
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#define AppPublisher "DodaPro"
#define AppURL "https://github.com/DodaPro/Halo"

[Setup]
AppId={{B7E5A2C4-3D1F-4E8A-9C6B-2F5D8A1E4B70}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}
DefaultDirName={localappdata}\Programs\Halo
DefaultGroupName=Halo
PrivilegesRequired=lowest
OutputDir=..\dist-installer
OutputBaseFilename=Halo-Setup-{#AppVersion}
SetupIconFile=..\assets\halo.ico
UninstallDisplayIcon={app}\Halo.exe
UninstallDisplayName=Halo {#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; \
  GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Halo\*"; DestDir: "{app}"; \
  Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Halo"; Filename: "{app}\Halo.exe"
Name: "{group}\{cm:UninstallProgram,Halo}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Halo"; Filename: "{app}\Halo.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Halo.exe"; Description: "{cm:LaunchProgram,Halo}"; \
  Flags: nowait postinstall skipifsilent
