; Skrip Inno Setup untuk membuat AITrafficCounter_Setup.exe
[Setup]
AppName=AI Traffic Counter
AppVersion=2.0.0
AppPublisher=AI Traffic Counter
DefaultDirName={autopf}\AITrafficCounter
DefaultGroupName=AI Traffic Counter
OutputDir=dist
OutputBaseFilename=AITrafficCounter_Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\AITrafficCounter\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AI Traffic Counter"; Filename: "{app}\AITrafficCounter.exe"
Name: "{autodesktop}\AI Traffic Counter"; Filename: "{app}\AITrafficCounter.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\AITrafficCounter.exe"; Description: "Jalankan AI Traffic Counter"; Flags: nowait postinstall skipifsilent
