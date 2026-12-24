# common.ps1 — 其他腳本共用的路徑與小工具（用 . 載入，不要單獨執行）
# 伺服器資料夾：-Base 參數 > 環境變數 PALSERVER_BASE > C:\PalServer
$ErrorActionPreference = 'Stop'
if ($env:PALSETTER_GUI) {
  # 由主視窗啟動：輸出固定用 UTF-8，任何語系的 Windows 都不會變亂碼
  try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false } catch { }
}
$ProgressPreference = 'SilentlyContinue'
$env:PSModulePath = "$PSHOME\Modules;$env:PSModulePath"     # 從 PowerShell 7 啟動時，避免載到它的模組（Expand-Archive 會壞掉）
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

function Fail([string]$Message) { Write-Host "!! $Message" -ForegroundColor Red; exit 1 }

if (-not $Base) { $Base = $env:PALSERVER_BASE }
if (-not $Base) { $Base = 'C:\PalServer' }
$Base = $Base.TrimEnd('\')
# SteamCMD 不支援中文路徑；不含空格可以避免各種引號問題
if ($Base -notmatch '^[A-Za-z]:\\[A-Za-z0-9_.\\-]+$') { Fail "伺服器資料夾只能用英文、數字、- _ .，不能有空格或中文：$Base" }

$SteamApp = 2394010                       # Palworld Dedicated Server
$Srv      = "$Base\server"
$Cmd      = "$Base\steamcmd"
$Saved    = "$Srv\Pal\Saved"
$CfgDir   = "$Saved\Config\WindowsServer"
$Cfg      = "$CfgDir\PalWorldSettings.ini"
$SaveRoot = "$Saved\SaveGames\0"
$Exe      = "$Srv\Pal\Binaries\Win64\PalServer-Win64-Shipping-Cmd.exe"
$ConfFile = "$Base\palctl.json"
$Group    = 'PalworldGuard'               # 本工具建立的防火牆規則群組
$Utf8     = New-Object Text.UTF8Encoding $false

function Read-Conf {
  $c = [ordered]@{ Mode = 'tailscale'; Port = 8211; Players = 8; BackupDir = '' }
  if (Test-Path $ConfFile) {
    $j = [IO.File]::ReadAllText($ConfFile) | ConvertFrom-Json
    foreach ($p in $j.PSObject.Properties) { $c[$p.Name] = $p.Value }
  }
  $c.Port = [int]$c.Port; $c.Players = [int]$c.Players
  if ($c.Mode -notin 'tailscale', 'public') { Fail "palctl.json 的 Mode 只能是 tailscale 或 public（目前是 $($c.Mode)）" }
  return $c
}
function Write-Conf($c) { [IO.File]::WriteAllText($ConfFile, ($c | ConvertTo-Json), $Utf8) }
$Conf = Read-Conf

function Get-BackupDir {
  if ($Conf.BackupDir) { return $Conf.BackupDir }
  return (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Palworld-backups')
}

# ---- 權限 ----
function Test-Admin {
  ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
function Invoke-Admin([string]$Action) {
  # 只有 admin.ps1 需要系統管理員；其他步驟（含伺服器本身）都用一般權限執行
  $psExe = (Get-Process -Id $PID).Path
  $a = "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\admin.ps1`" -Action $Action -Base $Base -Port $($Conf.Port) -Mode $($Conf.Mode)"
  if (Test-Admin) {
    $p = Start-Process $psExe -ArgumentList $a -PassThru -NoNewWindow
  } else {
    Write-Host '   需要系統管理員權限：請在 Windows 的確認視窗按「是」（沒看到的話，看一下工作列）。'
    try { $p = Start-Process $psExe -ArgumentList $a -PassThru -Verb RunAs }
    catch { Fail '沒有取得系統管理員權限，這一步沒有執行。' }
  }
  $p.WaitForExit()     # 不用 -Wait：它會連安裝程式留下來的背景程式一起等
}

# ---- 伺服器程序 ----
function Get-PalProcess {
  # 只認這個資料夾裡的伺服器；讀不到路徑（以系統管理員開的）也算
  Get-Process -Name 'PalServer*' -ErrorAction SilentlyContinue | Where-Object { -not $_.Path -or $_.Path -like "$Base\*" }
}
function Test-Listening { [bool](Get-NetUDPEndpoint -LocalPort $Conf.Port -ErrorAction SilentlyContinue) }
function Stop-Pal {
  if (-not (Get-PalProcess)) { return }
  Get-PalProcess | Stop-Process -Force -ErrorAction SilentlyContinue
  for ($i = 0; $i -lt 20 -and (Get-PalProcess); $i++) { Start-Sleep -Milliseconds 500 }
  if ((Get-PalProcess) -and -not (Test-Admin)) { Invoke-Admin 'kill'; Start-Sleep 1 }   # 之前用系統管理員開的
  if (Get-PalProcess) { Fail '伺服器沒有關掉，請用工作管理員結束 PalServer。' }
}

# ---- 防火牆 ----
$GuardMark = "port=$($Conf.Port);mode=$($Conf.Mode);exe=$Exe"
function Test-Guard {
  $rules = @(Get-NetFirewallRule -Group $Group -ErrorAction SilentlyContinue)
  $want = if ($Conf.Mode -eq 'tailscale') { 2 } else { 1 }
  return ($rules.Count -eq $want -and -not ($rules | Where-Object { $_.Description -ne $GuardMark -or "$($_.Enabled)" -ne 'True' }))
}
function Get-PopupRules {
  # Windows「允許存取」彈窗自動建立的規則。按「取消」會建立封鎖規則，連 Tailscale 也擋掉
  Get-NetFirewallApplicationFilter -ErrorAction SilentlyContinue | Where-Object { $_.Program -like "$Base\*" } |
    Get-NetFirewallRule | Where-Object { $_.Group -ne $Group }
}
function Confirm-Guard {
  if ((Test-Guard) -and -not (Get-PopupRules)) { return }
  Write-Host '==> 設定 Windows 防火牆規則'
  Invoke-Admin 'firewall'
  if (-not (Test-Guard)) { Fail '防火牆規則沒有設定成功。' }
}

# ---- Tailscale ----
function Get-TailscaleExe {
  $c = Get-Command tailscale -ErrorAction SilentlyContinue
  if ($c) { return $c.Source }
  $p = "$env:ProgramFiles\Tailscale\tailscale.exe"
  if (Test-Path $p) { return $p }
}
function Get-TailscaleIP {
  $ErrorActionPreference = 'Continue'     # PowerShell 5.1：原生程式寫 stderr 不要變成例外
  $ts = Get-TailscaleExe
  if (-not $ts) { return }
  try { $s = (& $ts status --json 2>$null | Out-String) | ConvertFrom-Json } catch { return }
  if ($s.BackendState -eq 'Running') { return ($s.Self.TailscaleIPs | Where-Object { $_ -like '*.*' } | Select-Object -First 1) }
}
function Get-Address {
  if ($Conf.Mode -eq 'tailscale') { $ip = Get-TailscaleIP }
  else { try { $ip = Invoke-RestMethod https://api.ipify.org -TimeoutSec 6 } catch { $ip = $null } }
  if ($ip) { return "${ip}:$($Conf.Port)" }
}

# ---- 世界 ----
function Get-WorldId {
  # GameUserSettings.ini 的 DedicatedServerName；沒有就用最近修改的世界資料夾
  $gus = "$CfgDir\GameUserSettings.ini"
  if (Test-Path $gus) {
    $m = [regex]::Match([IO.File]::ReadAllText($gus), 'DedicatedServerName=([^\r\n]+)')
    if ($m.Success -and (Test-Path "$SaveRoot\$($m.Groups[1].Value.Trim())")) { return $m.Groups[1].Value.Trim() }
  }
  if (Test-Path $SaveRoot) {
    return (Get-ChildItem $SaveRoot -Directory | Sort-Object LastWriteTime -Descending | Select-Object -First 1).Name
  }
}

function Invoke-SteamCmd {
  # 第一次執行會先自我更新，常常要跑第二次才成功
  for ($i = 1; $i -le 3; $i++) {
    & "$Cmd\steamcmd.exe" +force_install_dir $Srv +login anonymous +app_update $SteamApp validate +quit | Out-Host
    if ($LASTEXITCODE -eq 0 -and (Test-Path "$Srv\PalServer.exe")) { return }
    Write-Host "   第 $i 次沒有完成（SteamCMD 第一次自我更新時很常見），重試…"
    Start-Sleep 5
  }
  Fail '下載沒有完成。請確認網路與磁碟空間後再試一次；已下載的部分會接著用。'
}
