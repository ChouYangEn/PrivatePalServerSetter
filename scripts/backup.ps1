# backup.ps1 — 把世界存檔＋設定檔打包成一個 zip
#   powershell -ExecutionPolicy Bypass -File .\backup.ps1
#   powershell -ExecutionPolicy Bypass -File .\backup.ps1 -Dest "$env:USERPROFILE\OneDrive\Palworld"
# 存放位置：-Dest > palctl.json 的 BackupDir > 桌面\Palworld-backups
# 伺服器開著也能備份（會是最近一次自動存檔的內容）；想要最新進度，先在遊戲內用管理員指令 /Save。
# zip 內容：
#   SaveGames\0\<世界ID>\          世界、據點、玩家、帕魯（Level.sav、Players\ 等）
#   Config\PalWorldSettings.ini    世界與伺服器設定（含密碼，不要公開分享這個 zip）
#   Config\GameUserSettings.ini    伺服器要載入哪個世界（DedicatedServerName）
#   backup-info.json               世界 ID、建立時間
param([string]$Base, [string]$Dest, [string]$Prefix = 'palworld')
. "$PSScriptRoot\common.ps1"
if (-not $Dest) { $Dest = Get-BackupDir }

$world = Get-WorldId
if (-not $world) { Fail '還沒有世界可以備份（伺服器至少要開過一次）。' }
if (Get-PalProcess) { Write-Host '   伺服器開著：備份的是最近一次自動存檔的進度。' }

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$tmp = Join-Path $env:TEMP "palbackup-$stamp"
try {
  New-Item -ItemType Directory -Force -Path "$tmp\zip\SaveGames\0", "$tmp\zip\Config" | Out-Null
  Copy-Item "$SaveRoot\$world" "$tmp\zip\SaveGames\0\" -Recurse
  foreach ($f in 'PalWorldSettings.ini', 'GameUserSettings.ini') {
    if (Test-Path "$CfgDir\$f") { Copy-Item "$CfgDir\$f" "$tmp\zip\Config\" }
  }
  $info = [ordered]@{ WorldId = $world; Created = (Get-Date).ToString('s') } | ConvertTo-Json
  [IO.File]::WriteAllText("$tmp\zip\backup-info.json", $info, $Utf8)

  # 先在暫存區壓好再搬過去，雲端同步資料夾才不會上傳到一半的檔案
  $name = "$Prefix-$stamp.zip"
  Compress-Archive -Path "$tmp\zip\*" -DestinationPath "$tmp\$name"
  New-Item -ItemType Directory -Force -Path $Dest | Out-Null
  Move-Item "$tmp\$name" (Join-Path $Dest $name)
} finally {
  Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
$zip = Get-Item (Join-Path $Dest $name)
Write-Host "備份完成：$($zip.FullName)（$([math]::Round($zip.Length / 1MB, 1)) MB）"
