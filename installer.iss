; Inno Setup script. Build the program first (python build.py), then:
;   iscc /DAppVersion=0.1.3 installer.iss
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{7E4C1B52-9A0D-4C35-8E57-5B2F6D1A93C4}
AppName=Stay Here
AppVersion={#AppVersion}
AppPublisher=Abanoub Nasser
AppPublisherURL=https://abanoubnasser.com/
AppSupportURL=https://abanoubnasser.com/stay-here
AppUpdatesURL=https://github.com/abanoubnasser1/stay-here/releases
DefaultDirName={localappdata}\Programs\Stay Here
DisableProgramGroupPage=yes
DisableDirPage=yes
; Installs for the current user, so no administrator password is needed.
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
SetupIconFile=assets\stay-here.ico
UninstallDisplayIcon={app}\Stay Here.exe
OutputDir=dist
OutputBaseFilename=Stay-Here-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableWelcomePage=no
; Pictures from assets/make_setup_art.py, one size per display scale.
WizardImageFile=assets\setup\side-100.bmp,assets\setup\side-125.bmp,assets\setup\side-150.bmp,assets\setup\side-200.bmp
WizardSmallImageFile=assets\setup\small-55.bmp,assets\setup\small-69.bmp,assets\setup\small-83.bmp,assets\setup\small-110.bmp
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"

[Messages]
WelcomeLabel1=Your iPhone, on your PC screen
WelcomeLabel2=Stay Here shows your iPhone at its real size and lets you control it with your mouse and keyboard.%n%nYou also need Apple Devices from the Microsoft Store, and a cable for the first connection.
FinishedHeadingLabel=Stay Here is ready
FinishedLabelNoIcons=Connect your iPhone by cable, unlock it and tap Trust. After that you can switch to Wi-Fi.%n%nI'm Abanoub Nasser, and I made this tool. There are more free ones on my website, along with my design work.
FinishedLabel=Connect your iPhone by cable, unlock it and tap Trust. After that you can switch to Wi-Fi.%n%nI'm Abanoub Nasser, and I made this tool. There are more free ones on my website, along with my design work.
ClickFinish=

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
Filename: "https://abanoubnasser.com/"; Description: "Visit abanoubnasser.com"; Flags: shellexec nowait postinstall skipifsilent

[Code]
const
  Deep = $3D3607;  { #07363d, written as BGR }
  Pale = $F5F6EA;  { #eaf6f5 }

{ The program's dark teal instead of white, with light text. }
procedure Paint(Parent: TWinControl);
var
  I: Integer;
  C: TControl;
begin
  for I := 0 to Parent.ControlCount - 1 do
  begin
    C := Parent.Controls[I];
    if C is TNewStaticText then
    begin
      TNewStaticText(C).Color := Deep;
      TNewStaticText(C).Font.Color := Pale;
    end
    else if C is TNewCheckListBox then
    begin
      TNewCheckListBox(C).Color := Deep;
      TNewCheckListBox(C).Font.Color := Pale;
    end
    else if C is TNewMemo then
    begin
      TNewMemo(C).Color := Deep;
      TNewMemo(C).Font.Color := Pale;
    end
    else if C is TNewNotebookPage then
      TNewNotebookPage(C).Color := Deep
    else if C is TPanel then
      TPanel(C).Color := Deep;
    if C is TWinControl then
      Paint(TWinControl(C));
  end;
end;

procedure InitializeWizard;
begin
  WizardForm.Color := Deep;
  Paint(WizardForm);
  WizardForm.Bevel.Visible := False;
  WizardForm.Bevel1.Visible := False;
end;
