; PrivatePalServerSetter 安裝程式（Inno Setup 6.7），由 packaging\build.ps1 編譯。
; 裝在 Program Files（需要系統管理員）：會以系統管理員執行的防火牆腳本放在一般程式改不到的地方。
; 解除安裝只移除本工具與它的防火牆規則；伺服器（預設 C:\PalServer）、世界存檔與備份都保留。

[Setup]
AppId={{B7C2D6E4-3E0B-4B57-9C39-5A1F7E2D8C61}
AppName=PrivatePalServerSetter
AppVersion={#AppVersion}
AppVerName=帕魯私人伺服器 {#AppVersion}
AppPublisher=ChouYangEn
AppPublisherURL=https://github.com/ChouYangEn/PrivatePalServerSetter
AppSupportURL=https://github.com/ChouYangEn/PrivatePalServerSetter/issues
AppUpdatesURL=https://github.com/ChouYangEn/PrivatePalServerSetter/releases
VersionInfoVersion={#NumVersion}
DefaultDirName={autopf}\PrivatePalServerSetter
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#OutDir}
OutputBaseFilename=PrivatePalServerSetter-Setup-{#AppVersion}
SetupIconFile=app.ico
UninstallDisplayIcon={app}\app\packaging\app.ico
UninstallDisplayName=帕魯私人伺服器 {#AppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
WizardStyle=modern
ShowLanguageDialog=no
; 主視窗開著時提醒先關閉（launcher.pyw 建立的 mutex）
AppMutex=PrivatePalServerSetter

[Languages]
Name: "zhtw"; MessagesFile: "{#IslFile}"

[Messages]
zhtw.FinishedLabel=安裝完成。%n%n第一次開啟時按「開始安裝」，會從 Steam 下載帕魯伺服器並設定好環境；之後開服、關服、備份都在同一個視窗。

[CustomMessages]
zhtw.LaunchApp=開啟帕魯私人伺服器
zhtw.UninstallNote=這會移除本工具與它建立的防火牆規則。%n%n伺服器、世界存檔與備份都會保留。要連伺服器一起刪除，請先取消，在主視窗按「工具 → 移除伺服器」。

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\python"

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\帕魯私人伺服器"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\launcher.pyw"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\packaging\app.ico"
Name: "{autodesktop}\帕魯私人伺服器"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\launcher.pyw"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\packaging\app.ico"; Tasks: desktopicon

[Run]
; 不沿用安裝程式的系統管理員權限：主視窗和伺服器都以一般權限執行
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\launcher.pyw"""; WorkingDir: "{app}\app"; Description: "{cm:LaunchApp}"; Flags: postinstall nowait skipifsilent runasoriginaluser
; 主視窗的「更新」用 /SILENT /RELAUNCH=1 執行這個安裝檔，裝完自動重新開啟
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app\launcher.pyw"""; WorkingDir: "{app}\app"; Flags: nowait runasoriginaluser; Check: Relaunch

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\app\scripts\admin.ps1"" -Action firewall-off"; Flags: runhidden waituntilterminated; RunOnceId: "FirewallOff"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\app"
Type: filesandordirs; Name: "{app}\python"

[Code]
function Relaunch(): Boolean;
begin
  Result := WizardSilent() and (ExpandConstant('{param:RELAUNCH|0}') = '1');
end;

function InitializeUninstall(): Boolean;
begin
  Result := UninstallSilent() or (MsgBox(CustomMessage('UninstallNote'), mbInformation, MB_OKCANCEL) = IDOK);
end;
