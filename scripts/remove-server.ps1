# remove-server.ps1 — 移除伺服器：先備份世界，再刪除防火牆規則與伺服器檔案
#   powershell -ExecutionPolicy Bypass -File .\remove-server.ps1
# 只刪除本工具建立的東西；備份與 Tailscale 都會保留。
param([string]$Base)
. "$PSScriptRoot\common.ps1"
Stop-Pal
if (Get-WorldId) {
  Write-Host '==> 先備份世界'
  & "$PSScriptRoot\backup.ps1" -Base $Base
  if (-not $?) { Fail '備份失敗，沒有刪除任何東西。' }
}
Write-Host '==> 刪除防火牆規則'
if ((Get-NetFirewallRule -Group $Group -ErrorAction SilentlyContinue) -or (Get-PopupRules)) { Invoke-Admin 'firewall-off' }
Write-Host "==> 刪除 $Base 裡的伺服器檔案"
foreach ($n in 'server', 'steamcmd', 'palctl.json') { Remove-Item "$Base\$n" -Recurse -Force -ErrorAction SilentlyContinue }
if ((Test-Path $Base) -and -not (Get-ChildItem $Base -Force)) { Remove-Item $Base }

$left = @()
if (Test-Path $Srv) { $left += "$Srv 還有檔案沒刪掉" }
if (Get-NetFirewallRule -Group $Group -ErrorAction SilentlyContinue) { $left += '防火牆規則還在' }
if ($left) { Fail ($left -join '；') }
Write-Host '伺服器已移除。不再需要 Tailscale 的話，可以到「設定 → 應用程式」解除安裝。'
