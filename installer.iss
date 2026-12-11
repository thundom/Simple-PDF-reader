; Build with Inno Setup 6.5 or newer. Private Google configuration is opt-in.
#ifdef IncludeGoogle
  #define AppExeName "Simple PDF reader Version for Frank with Google.exe"
#else
  #define AppExeName "Simple PDF reader.exe"
#endif
#ifndef SourceDir
  #ifdef IncludeGoogle
    #define SourceDir "dist\Simple PDF reader Version for Frank with Google"
  #else
    #define SourceDir "dist\Simple PDF reader"
  #endif
#endif
#ifndef OutputFolder
  #define OutputFolder "dist"
#endif
; Same name for every release: the in-app updater looks for this asset on GitHub.
#ifndef OutputName
  #ifdef IncludeGoogle
    #define OutputName "Simple PDF reader Version for Frank with Google Setup"
  #else
    #define OutputName "Simple-PDF-reader-Setup"
  #endif
#endif
; The build passes /DAppVersion from version.py.
#ifndef AppVersion
  #define AppVersion "0.13.1"
#endif

[Setup]
AppId=SimplePDFreader.thundom
AppName=Simple PDF reader
AppVersion={#AppVersion}
AppPublisher=thundom
DefaultDirName={localappdata}\Programs\Simple PDF reader
DefaultGroupName=Simple PDF reader
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
SetupIconFile=assets\brand.ico
DisableWelcomePage=no
DisableDirPage=no
DisableProgramGroupPage=no
DisableReadyPage=no
DisableFinishedPage=no
AlwaysShowDirOnReadyPage=yes
ShowLanguageDialog=yes
LanguageDetectionMethod=none
AllowNoIcons=yes
CloseApplications=yes
RestartApplications=no
AppPublisherURL=https://github.com/thundom/Simple-PDF-reader
AppSupportURL=https://github.com/thundom/Simple-PDF-reader/issues
OutputDir={#OutputFolder}
OutputBaseFilename={#OutputName}
Compression=lzma2/ultra64
SolidCompression=yes
ChangesAssociations=yes
InfoBeforeFile=LICENSE
UninstallDisplayIcon={app}\{#AppExeName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "chinesesimp"; MessagesFile: "installer-languages\ChineseSimplified.isl"
Name: "japanese"; MessagesFile: "compiler:Languages\Japanese.isl"

[CustomMessages]
english.DesktopShortcut=Create a desktop shortcut
chinesesimp.DesktopShortcut=创建桌面快捷方式
japanese.DesktopShortcut=デスクトップにショートカットを作成
english.LaunchReader=Launch Simple PDF reader
chinesesimp.LaunchReader=启动 Simple PDF reader
japanese.LaunchReader=Simple PDF reader を起動

english.SetDefaultPDF=Set as default PDF app (confirm in Windows)
chinesesimp.SetDefaultPDF=设为默认 PDF 程序（需在 Windows 中确认）
japanese.SetDefaultPDF=既定の PDF アプリに設定（Windows で確認）

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopShortcut}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Excludes: "portable.flag,Data\*,oauth-clients.json"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "README.md"; DestDir: "{app}"
Source: "CLOUD_SETUP.md"; DestDir: "{app}"
Source: "LICENSE"; DestDir: "{app}"
Source: "THIRD_PARTY_NOTICES.md"; DestDir: "{app}"

#if Defined(IncludeGoogle) || Defined(BundledOAuth)
Source: "oauth-clients.json"; DestDir: "{app}"; Flags: ignoreversion
#endif

[Icons]
Name: "{group}\Simple PDF reader"; Filename: "{app}\{#AppExeName}"

Name: "{autodesktop}\Simple PDF reader"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; Description: "{cm:LaunchReader}"; Flags: postinstall nowait skipifsilent
; In-app update ("/SILENT /RELAUNCH=1"): start the reader again once the upgrade is done.
Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; Flags: nowait; Check: IsRelaunch

Filename: "ms-settings:defaultapps?registeredAppUser=Simple%20PDF%20reader"; Description: "{cm:SetDefaultPDF}"; Flags: postinstall shellexec nowait skipifsilent unchecked

[Registry]
Root: HKCU; Subkey: "Software\Classes\SimplePDFreader.Document"; ValueType: string; ValueData: "PDF Document"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SimplePDFreader.Document\shell\open\command"; ValueType: string; ValueData: """{app}\{#AppExeName}"" ""%1"""
Root: HKCU; Subkey: "Software\Classes\.pdf\OpenWithProgids"; ValueName: "SimplePDFreader.Document"; ValueType: none; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Simple PDF reader\Capabilities"; ValueName: "ApplicationName"; ValueType: string; ValueData: "Simple PDF reader"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Simple PDF reader\Capabilities"; ValueName: "ApplicationDescription"; ValueType: string; ValueData: "Free PDF reader and editor"
Root: HKCU; Subkey: "Software\Simple PDF reader\Capabilities\FileAssociations"; ValueName: ".pdf"; ValueType: string; ValueData: "SimplePDFreader.Document"
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueName: "Simple PDF reader"; ValueType: string; ValueData: "Software\Simple PDF reader\Capabilities"; Flags: uninsdeletevalue

[Code]
function IsRelaunch: Boolean;
begin
  Result := ExpandConstant('{param:RELAUNCH|0}') = '1';
end;
