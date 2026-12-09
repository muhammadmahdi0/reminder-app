; Light Alarm — Inno Setup installer script
; বানানো: ISCC.exe installer.iss  (GitHub Actions-এ অটো বানানো হয়)
; ইনস্টল হয়: C:\Program Files\Light Alarm\LightAlarm.exe
; অ্যালার্ম + ইতিহাস থাকে %APPDATA%\LightAlarm-এ — ইনস্টলার / আনইনস্টলার
; ওই ফোল্ডার ছোঁয় না, তাই আপডেট / রি-ইনস্টল করলেও সবকিছু থেকে যায়।

#define MyAppName "Light Alarm"
#define MyAppVersion "1.2.0"
#define MyAppPublisher "Light Alarm"
#define MyAppExeName "LightAlarm.exe"

[Setup]
AppId={{8A3F2C1D-4E5B-4A7C-9D1E-6F8A9B0C1D2E}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=dist-installer
OutputBaseFilename=LightAlarm-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startup"; Description: "Windows চালু হলে অটো চালু হবে"; GroupDescription: "স্টার্টআপ:"; Flags: unchecked

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; স্টার্টআপ টাস্ক বেছে নিলে Registry Run key-তে যোগ হবে
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "LightAlarm"; ValueData: """{app}\{#MyAppExeName}"""; Tasks: startup

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; ইচ্ছা করে %APPDATA%\LightAlarm মোছা হয়নি — অ্যালার্ম ও ইতিহাস থেকে যাবে
