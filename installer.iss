; Inno Setup script. Build the program first (python build.py), then:
;   iscc /DAppVersion=0.1.0 installer.iss
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{7E4C1B52-9A0D-4C35-8E57-5B2F6D1A93C4}
AppName=Stay Here
AppVersion={#AppVersion}
AppPublisher=Abanoub Nasser
AppPublisherURL=https://github.com/abanoubnasser1/stay-here
DefaultDirName={localappdata}\Programs\Stay Here
DisableProgramGroupPage=yes
DisableDirPage=yes
; Installs for the current user, so no administrator password is needed.
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile=LICENSE
SetupIconFile=assets\stay-here.ico
UninstallDisplayIcon={app}\Stay Here.exe
OutputDir=dist
OutputBaseFilename=Stay-Here-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "ar"; MessagesFile: "compiler:Languages\Arabic.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"

[InstallDelete]
; An update must not mix with files of the previous version.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\Stay Here\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Stay Here"; Filename: "{app}\Stay Here.exe"
Name: "{autodesktop}\Stay Here"; Filename: "{app}\Stay Here.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Stay Here.exe"; Description: "{cm:LaunchProgram,Stay Here}"; Flags: nowait postinstall skipifsilent
