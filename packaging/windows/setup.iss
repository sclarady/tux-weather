; The Windows installer. build.py runs this and passes the version number.
; It installs for the current user only, so Windows does not ask for an administrator's password.

[Setup]
AppId=TuxWeather
AppName=Tux Weather
AppVersion={#Version}
AppPublisher=Shawn M. Clarady
AppPublisherURL=https://github.com/sclarady/tux-weather
VersionInfoVersion={#Version}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DefaultDirName={autopf}\Tux Weather
DisableProgramGroupPage=yes
DisableDirPage=yes
WizardStyle=modern
SetupIconFile=..\..\build\windows\tux-weather.ico
UninstallDisplayIcon={app}\Tux Weather.exe
OutputDir=..\..\dist
OutputBaseFilename=tux-weather_{#Version}_windows_setup
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[InstallDelete]
; parts of the version being replaced
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\..\build\windows\app\Tux Weather\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "third-party.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\Tux Weather"; Filename: "{app}\Tux Weather.exe"

[Registry]
; written by the program itself when "Start when I log in" is on; only removed here
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "Tux Weather"; ValueType: none; Flags: uninsdeletevalue

[Run]
Filename: "{app}\Tux Weather.exe"; Description: "Open Tux Weather"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im ""Tux Weather.exe"""; Flags: runhidden; RunOnceId: "Close"
