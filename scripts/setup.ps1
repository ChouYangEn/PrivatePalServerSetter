# setup.ps1 — 安裝帕魯專用伺服器（不需要 Steam 帳號，也不需要買遊戲）
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Base D:\PalServer -ServerName "My Palworld" -Players 8
#   -Mode tailscale（預設，推薦）：不對網際網路開 port，朋友用 Tailscale 連
#   -Mode public              ：直接開 UDP port，要自己在路由器做 port forwarding
# 可以重複執行：已下載的檔案會接著用，已有的密碼與世界不會被改掉。
param(
  [string]$Base,
  [ValidateSet('tailscale', 'public')][string]$Mode = 'tailscale',
  [string]$ServerName = 'My Palworld',
  [ValidateRange(1024, 65535)][int]$Port = 8211,
  [ValidateRange(1, 32)][int]$Players = 8
)
. "$PSScriptRoot\common.ps1"

if ((Test-Path $Base) -and (Get-ChildItem $Base -Force) -and -not (Test-Path $ConfFile) -and -not (Test-Path $Cmd)) {
  Fail "$Base 裡已經有其他檔案。請選一個空的資料夾，例如 $Base\PalServer"
}
if (Get-PalProcess) { Fail '伺服器正在執行，請先關服再安裝。' }

Write-Host "==> 1/4 準備資料夾 $Base"
New-Item -ItemType Directory -Force -Path $Cmd, $Srv | Out-Null
$free = (Get-PSDrive $Base.Substring(0, 1)).Free / 1GB
if ($free -lt 15) { Write-Host ("!! 這顆磁碟只剩 {0:N0} GB，伺服器加上存檔與備份建議留 15 GB 以上。" -f $free) -ForegroundColor Yellow }
$Conf.Mode = $Mode; $Conf.Port = $Port; $Conf.Players = $Players
$GuardMark = "port=$Port;mode=$Mode;exe=$Exe"
Write-Conf $Conf

Write-Host '==> 2/4 安裝執行元件、Tailscale 與防火牆規則'
Invoke-Admin 'prereqs'
if (-not (Test-Guard)) { Fail '防火牆規則沒有設定成功，請再按一次安裝，並在確認視窗按「是」。' }
if (-not (Test-Path "$env:WINDIR\System32\xinput1_3.dll")) {
  Write-Host '!! 還缺舊版 DirectX 元件（xinput1_3.dll），開服時會跳出「DirectX Runtime required」。' -ForegroundColor Yellow
  Write-Host '   請到 https://www.microsoft.com/download/details.aspx?id=35 下載 dxwebsetup.exe 執行，再開服。'
}
if ($Mode -eq 'tailscale' -and -not (Get-TailscaleExe)) {
  Write-Host '!! Tailscale 沒有裝起來，請到 https://tailscale.com/download/windows 下載安裝。' -ForegroundColor Yellow
}

Write-Host '==> 3/4 從 Steam 下載帕魯伺服器（數 GB，請等它跑完）'
if (-not (Test-Path "$Cmd\steamcmd.exe")) {
  Invoke-WebRequest -UseBasicParsing -Uri 'https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip' -OutFile "$Cmd\steamcmd.zip"
  Expand-Archive -Force "$Cmd\steamcmd.zip" $Cmd
}
Invoke-SteamCmd

Write-Host '==> 4/4 產生設定檔'
function New-Password([int]$Length) {
  $chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789'     # 不含容易看錯的 0 O 1 l I
  $bytes = New-Object byte[] $Length
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  -join ($bytes | ForEach-Object { $chars[$_ % $chars.Length] })
}
New-Item -ItemType Directory -Force -Path $CfgDir | Out-Null
$new = -not (Test-Path $Cfg) -or (Get-Item $Cfg).Length -lt 100     # 伺服器自己會先產生一個空檔
if ($new) { Copy-Item "$Srv\DefaultPalWorldSettings.ini" $Cfg -Force }
$t = [IO.File]::ReadAllText($Cfg)
if ($t -notmatch 'ServerPassword="' -or $t -notmatch 'AdminPassword="') { Fail "設定檔格式和預期不同：$Cfg" }
if ($new) {
  $name = ($ServerName -replace '[^A-Za-z0-9 _-]', '').Trim()
  if (-not $name) { $name = 'My Palworld' }
  $t = $t -replace 'ServerName="[^"]*"', "ServerName=`"$name`""
}
# 已經有密碼就保留，重跑安裝不會讓朋友突然連不進來
if ($t -match 'ServerPassword=""') { $t = $t -replace 'ServerPassword=""', "ServerPassword=`"$(New-Password 10)`"" }
if ($t -match 'AdminPassword=""')  { $t = $t -replace 'AdminPassword=""',  "AdminPassword=`"$(New-Password 16)`"" }
$t = $t -replace 'RCONEnabled=\w+', 'RCONEnabled=False'
$t = $t -replace 'RESTAPIEnabled=\w+', 'RESTAPIEnabled=False'
$t = $t -replace 'PublicPort=\d+', "PublicPort=$Port"
$t = $t -replace 'ServerPlayerMaxNum=\d+', "ServerPlayerMaxNum=$Players"
[IO.File]::WriteAllText($Cfg, $t, $Utf8)

Write-Host '安裝完成。'
if ($Mode -eq 'tailscale' -and -not (Get-TailscaleIP)) { Write-Host '下一步：在右下角的 Tailscale 圖示登入，然後就可以開服。' }
Write-Host "遊戲密碼與管理員密碼：主視窗可以查看，或執行 palctl.ps1 info"
