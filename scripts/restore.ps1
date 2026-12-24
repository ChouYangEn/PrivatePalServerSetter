# restore.ps1 — 把 backup.ps1 做的 zip 載回伺服器（回到以前的進度，或搬到新電腦）
#   powershell -ExecutionPolicy Bypass -File .\restore.ps1 -Zip "D:\Backup\palworld-20260101-090000.zip"
#   -WithSettings : 連同 PalWorldSettings.ini（世界設定、伺服器名稱、密碼）一起還原
# 會先關服，並把目前的世界另外備份一份（before-restore-*.zip）。
param([string]$Base, [Parameter(Mandatory = $true)][string]$Zip, [switch]$WithSettings)
. "$PSScriptRoot\common.ps1"
if (-not (Test-Path -LiteralPath $Zip)) { Fail "找不到 $Zip" }
if (-not (Test-Path "$Srv\PalServer.exe")) { Fail '這台還沒有安裝伺服器，請先安裝再還原。' }

Write-Host '==> 1/4 檢查備份檔'
$tmp = Join-Path $env:TEMP ("palrestore-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
try {
  Expand-Archive -LiteralPath $Zip -DestinationPath $tmp
  $dir = Get-ChildItem "$tmp\SaveGames\0" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $dir -or -not (Test-Path (Join-Path $dir.FullName 'Level.sav'))) {
    Fail '這個 zip 不是本工具做的備份（裡面沒有 SaveGames\0\<世界ID>\Level.sav），沒有更動任何東西。'
  }
  $world = $dir.Name

  Write-Host '==> 2/4 關服，並備份目前的世界'
  Stop-Pal
  if (Get-WorldId) {
    & "$PSScriptRoot\backup.ps1" -Base $Base -Prefix 'before-restore'
    if (-not $?) { Fail '目前的世界備份失敗，還原已取消。' }
  }

  Write-Host "==> 3/4 放回世界 $world"
  New-Item -ItemType Directory -Force -Path $SaveRoot, $CfgDir | Out-Null
  if (Test-Path "$SaveRoot\$world") { Remove-Item "$SaveRoot\$world" -Recurse -Force }
  Copy-Item $dir.FullName $SaveRoot -Recurse
  $gus = "$CfgDir\GameUserSettings.ini"     # 讓伺服器載入這個世界
  $t = if (Test-Path $gus) { [IO.File]::ReadAllText($gus) } else { '' }
  if ($t -match 'DedicatedServerName=') { $t = [regex]::Replace($t, 'DedicatedServerName=[^\r\n]*', "DedicatedServerName=$world") }
  else { $t = ($t.TrimEnd() + "`r`n[/Script/Pal.PalGameLocalSettings]`r`nDedicatedServerName=$world`r`n").TrimStart() }
  [IO.File]::WriteAllText($gus, $t, $Utf8)

  Write-Host '==> 4/4 設定檔'
  if ($WithSettings -and (Test-Path "$tmp\Config\PalWorldSettings.ini")) {
    Copy-Item "$tmp\Config\PalWorldSettings.ini" $Cfg -Force
    Write-Host '   已還原設定，遊戲密碼也變回備份當時的密碼。'
  } else { Write-Host '   保留目前的設定與密碼。' }
} finally {
  Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host '還原完成，可以開服了。'
