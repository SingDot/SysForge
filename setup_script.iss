; Versão pode ser injetada pelo deploy.bat via /DMyAppVersion=x.y.z
; (mantém este fallback para compilação manual direta no Inno Setup)
#ifndef MyAppVersion
  #define MyAppVersion "1.2.0"
#endif

[Setup]
AppId={{A7E4C912-6B5D-4F81-9E3A-2C8D5F1A7B40}
AppName=SysForge
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\SysForge_Host_v{#MyAppVersion}.exe
AppVersion={#MyAppVersion}
AppPublisher=Singularity Dot
AppCopyright=Copyright (C) 2026 Singularity Dot
VersionInfoCompany=Singularity Dot
VersionInfoDescription=SysForge Host - Motor de Implantação e Manutenção
VersionInfoVersion={#MyAppVersion}.0
VersionInfoProductName=SysForge
VersionInfoCopyright=Copyright (C) 2026 Singularity Dot
VersionInfoProductVersion={#MyAppVersion}.0
DefaultDirName={autopf}\SysForge
DefaultGroupName=SysForge
OutputDir=Output
OutputBaseFilename=SysForge_Setup_v{#MyAppVersion}
WizardStyle=modern
Compression=lzma2/ultra64
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
PrivilegesRequired=admin
CloseApplications=yes
RestartApplications=yes

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
Type: files; Name: "{app}\SysForge_Host_v*.exe"

[Files]
Source: "dist\SysForge_Host_v{#MyAppVersion}.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\SysForge"; Filename: "{app}\SysForge_Host_v{#MyAppVersion}.exe"
Name: "{commondesktop}\SysForge"; Filename: "{app}\SysForge_Host_v{#MyAppVersion}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SysForge_Host_v{#MyAppVersion}.exe"; Description: "{cm:LaunchProgram,SysForge}"; Flags: nowait postinstall skipifsilent shellexec
Filename: "{app}\SysForge_Host_v{#MyAppVersion}.exe"; Flags: nowait shellexec; Check: WizardSilent
