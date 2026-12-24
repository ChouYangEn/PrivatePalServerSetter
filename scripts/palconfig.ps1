# palconfig.ps1 — 用文字清單查看與修改伺服器設定（PalWorldSettings.ini）
#   查看全部：powershell -ExecutionPolicy Bypass -File .\palconfig.ps1 show
#   查看部分：powershell -ExecutionPolicy Bypass -File .\palconfig.ps1 show -Filter Rate
#   套用清單：powershell -ExecutionPolicy Bypass -File .\palconfig.ps1 apply
# 清單預設是 <伺服器資料夾>\my-settings.txt（第一次執行會放一份有中文說明的範本進去）。
# apply 要先關服；會先備份原本的 ini 到 <伺服器資料夾>\backups，並列出每一項的「舊值 -> 新值」。
param(
  [Parameter(Mandatory = $true)][ValidateSet('show', 'apply')][string]$Action,
  [string]$Base,
  [string]$File,
  [string]$Filter = ''
)
. "$PSScriptRoot\common.ps1"
if (-not (Test-Path $Cfg)) { Fail "找不到 $Cfg，請先安裝伺服器。" }
if (-not $File) {
  $File = "$Base\my-settings.txt"
  if (-not (Test-Path $File)) { Copy-Item "$PSScriptRoot\my-settings.txt" $File; Write-Host "已放一份設定清單範本：$File" }
}
$ValuePat = '"[^"]*"|\([^)]*\)|[^,)]*'

function Get-Options([string]$text) {
  $line = [regex]::Match($text, 'OptionSettings=\((.*)\)\s*$', 'Multiline')
  if (-not $line.Success) { Fail 'PalWorldSettings.ini 格式和預期不同（找不到 OptionSettings=( ... )）' }
  $opts = [ordered]@{}
  foreach ($m in [regex]::Matches($line.Groups[1].Value, "(\w+)=($ValuePat)")) { $opts[$m.Groups[1].Value] = $m.Groups[2].Value }
  return $opts
}

$text = [IO.File]::ReadAllText($Cfg)
$opts = Get-Options $text

if ($Action -eq 'show') {
  $opts.GetEnumerator() | Where-Object { $_.Key -match $Filter } |
    ForEach-Object { [pscustomobject]@{ 設定 = $_.Key; 目前值 = $_.Value } } | Format-Table -AutoSize | Out-String -Width 200
  return
}

# ---- apply ----
if (Get-PalProcess) { Fail '伺服器正在執行。它關閉時會覆寫設定檔，請先關服再套用。' }
if (-not (Test-Path $File)) { Fail "找不到設定清單 $File" }

$changes = @()
foreach ($raw in Get-Content $File -Encoding UTF8) {
  $l = $raw.Trim()
  if ($l -eq '' -or $l.StartsWith('#')) { continue }
  $i = $l.IndexOf('=')
  if ($i -lt 1) { Write-Host "   略過看不懂的一行: $l" -ForegroundColor Yellow; continue }
  $key = $l.Substring(0, $i).Trim(); $val = $l.Substring($i + 1).Trim()
  $hash = $val.IndexOf(' #'); if ($hash -ge 0) { $val = $val.Substring(0, $hash).Trim() }
  if (-not $opts.Contains($key)) { Write-Host "   略過 $key：設定檔裡沒有這個名稱（拼錯了嗎？大小寫要一致）" -ForegroundColor Yellow; continue }
  $old = $opts[$key]
  if ($old.StartsWith('"') -and -not $val.StartsWith('"')) { $val = '"' + $val + '"' }   # 文字類設定自動加引號
  $pat = '(?<=[(,])' + [regex]::Escape($key) + "=(?:$ValuePat)"
  $newText = [regex]::Replace($text, $pat, { param($m) "$key=$val" }, 'None')
  if ($newText -ne $text) { $text = $newText; $changes += [pscustomobject]@{ 設定 = $key; 舊值 = $old; 新值 = $val } }
}

if ($changes.Count -eq 0) { '沒有任何變更。'; return }
New-Item -ItemType Directory -Force -Path "$Base\backups" | Out-Null
$bak = "$Base\backups\PalWorldSettings-$(Get-Date -Format yyyyMMdd-HHmmss).ini"
Copy-Item $Cfg $bak
[IO.File]::WriteAllText($Cfg, $text, $Utf8)
$changes | Format-Table -AutoSize | Out-String -Width 200
"原本的設定已備份到 $bak"

# 玩家人數由啟動參數 -players 決定，一起同步
$pm = $changes | Where-Object { $_.設定 -eq 'ServerPlayerMaxNum' }
if ($pm) { $Conf.Players = [int]$pm.新值; Write-Conf $Conf; "開服人數已同步為 $($Conf.Players)" }

$world = Get-WorldId
if ($world -and (Test-Path "$SaveRoot\$world\WorldOption.sav")) {
  Write-Host '!! 這個世界有 WorldOption.sav，遊戲會優先用它，世界類設定可能不生效。做法見說明文件的疑難排解。' -ForegroundColor Yellow
}
'完成，下次開服生效。'
