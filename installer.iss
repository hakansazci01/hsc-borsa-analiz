; HSC Borsa Analiz — Inno Setup 7 kurulum betiği
#define MyAppName "HSC Borsa Analiz"
#define MyAppVersion "1.0"
#define MyAppPublisher "HSC"
#define MyExe "HSC_Borsa_Analiz.exe"

[Setup]
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\HSC Borsa Analiz
DefaultGroupName={#MyAppName}
OutputDir=C:\Users\hakan\Desktop\HSC_APP_PAKETI\Windows
OutputBaseFilename=HSC_Borsa_Analiz_Kurulum
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyExe}
LicenseFile=C:\Users\hakan\OneDrive\Desktop\al sat boto\KULLANIM_KILAVUZU.md

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "C:\Users\hakan\OneDrive\Desktop\al sat boto\dist_windows\{#MyExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "C:\Users\hakan\OneDrive\Desktop\al sat boto\KULLANIM_KILAVUZU.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyExe}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Masaüstü kısayolu oluştur"; GroupDescription: "Ek seçenekler:"

[Run]
Filename: "{app}\{#MyExe}"; Description: "Uygulamayı şimdi başlat"; Flags: nowait postinstall skipifsilent
