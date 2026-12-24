# palctl.ps1 — 帕魯伺服器開關（一般權限的 PowerShell 就可以）
#   powershell -ExecutionPolicy Bypass -File .\palctl.ps1 start | stop | status | info | update
param(
  [Parameter(Mandatory = $true)][ValidateSet('start', 'stop', 'status', 'info', 'update')][string]$Action,
  [string]$Base
)
. "$PSScriptRoot\common.ps1"
if (-not (Test-Path "$Srv\PalServer.exe")) { Fail "$Base 還沒有安裝伺服器，請先執行安裝。" }

function Show-Address {
  $a = Get-Address
  if ($a) { Write-Host "朋友在遊戲裡輸入：$a" } else { Write-Host '!! 查不到連線位址（Tailscale 沒連線，或沒有網路）。' -ForegroundColor Yellow }
}

switch ($Action) {
  'start' {
    if (Get-PalProcess) { Write-Host '伺服器已經開著。'; Show-Address; break }
    if ($Conf.Mode -eq 'tailscale' -and -not (Get-TailscaleIP)) { Fail 'Tailscale 還沒連線。請在右下角的 Tailscale 圖示登入／連線，再開服。' }
    Confirm-Guard
    Write-Host '==> 開服'
    Start-Process -FilePath "$Srv\PalServer.exe" -ArgumentList "-port=$($Conf.Port)", "-players=$($Conf.Players)" -WorkingDirectory $Srv -WindowStyle Minimized
    for ($i = 0; $i -lt 45 -and -not (Test-Listening); $i++) { Start-Sleep 2 }
    if (-not (Test-Listening)) {
      if (Select-String -Path "$Srv\Mods\PalModSettings.ini" -Pattern '^bGlobalEnableMod=True' -Quiet -ErrorAction SilentlyContinue) {
        Write-Host '!! 伺服器有使用模組。先在「模組」取消勾選「使用模組」再開服，就知道是不是模組造成的。' -ForegroundColor Yellow
      }
      Fail "等了 90 秒，伺服器還沒有開始接受連線（UDP $($Conf.Port)）。如果跳出 DirectX 視窗，請看說明文件的疑難排解。"
    }
    Confirm-Guard     # 開服途中 Windows 若又跳彈窗並建立封鎖規則，這裡會清掉
    Write-Host '伺服器已經開好了。'
    Show-Address
  }
  'stop' {
    Stop-Pal
    Write-Host '伺服器已關閉。'
  }
  'status' {
    $p = @(Get-PalProcess | Select-Object -ExpandProperty ProcessName)
    Write-Host "伺服器：$(if ($p) { '執行中（' + ($p -join ', ') + '）' } else { '關閉' })"
    Write-Host "接受連線（UDP $($Conf.Port)）：$(if (Test-Listening) { '是' } else { '否' })"
    Write-Host "防火牆規則：$(if (Test-Guard) { '正常' } else { '尚未設定或已被改動，開服時會重新設定' })"
    $popup = @(Get-PopupRules)
    if ($popup) { Write-Host "!! 有 $($popup.Count) 條 Windows 彈窗自動建立的規則，可能擋住連線；重新開服會清掉。" -ForegroundColor Yellow }
    if ($Conf.Mode -eq 'tailscale') { $ip = Get-TailscaleIP; Write-Host "Tailscale：$(if ($ip) { $ip } else { '未連線' })" }
    Write-Host "世界：$(if (Get-WorldId) { Get-WorldId } else { '還沒有（第一次開服時建立）' })"
  }
  'info' {
    Show-Address
    $t = [IO.File]::ReadAllText($Cfg)
    Write-Host "遊戲密碼（給朋友）：$([regex]::Match($t, 'ServerPassword="([^"]*)"').Groups[1].Value)"
    Write-Host "管理員密碼（只給自己）：$([regex]::Match($t, 'AdminPassword="([^"]*)"').Groups[1].Value)"
  }
  'update' {
    Stop-Pal
    if (Get-WorldId) {
      Write-Host '==> 更新前先備份'
      & "$PSScriptRoot\backup.ps1" -Base $Base
      if (-not $?) { Fail '備份失敗，沒有更新。' }
    }
    Write-Host '==> 從 Steam 更新伺服器'
    Invoke-SteamCmd
    Write-Host '更新完成，可以開服了。'
  }
}
