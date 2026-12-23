#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{8E5F3E94-6A4B-4C7D-9F12-7A3B2D4E9C01}
AppName=桌面闪念便签
AppVersion={#AppVersion}
AppPublisher=passion-daohe
AppPublisherURL=https://github.com/passion-daohe/desktop-sticky-notes
AppSupportURL=https://github.com/passion-daohe/desktop-sticky-notes/issues
AppUpdatesURL=https://github.com/passion-daohe/desktop-sticky-notes/releases
DefaultDirName={localappdata}\Programs\DesktopStickyNotes
DefaultGroupName=桌面闪念便签
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=Output
OutputBaseFilename=DesktopStickyNotes_Setup_v{#AppVersion}
SetupIconFile=app.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
AppMutex=Local\DesktopStickyNotesApp_Mutex_v1

[Languages]
Name: "chinesesimp"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式(&D)"; GroupDescription: "附加任务:"

[Files]
Source: "dist\DesktopStickyNotes\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\桌面闪念便签"; Filename: "{app}\DesktopStickyNotes.exe"
Name: "{autodesktop}\桌面闪念便签"; Filename: "{app}\DesktopStickyNotes.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\DesktopStickyNotes.exe"; Description: "立即启动桌面闪念便签"; Flags: nowait postinstall skipifsilent
