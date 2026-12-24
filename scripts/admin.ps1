# admin.ps1 — 需要系統管理員的步驟都集中在這裡（由其他腳本呼叫，不用自己執行）
#   prereqs      : 安裝伺服器需要的 DirectX／VC++ 執行元件、Tailscale，並設定防火牆
#   firewall     : 重設防火牆規則        firewall-off : 刪除本工具建立的防火牆規則
#   kill         : 結束以系統管理員身分開啟的伺服器
param(
  [Parameter(Mandatory = $true)][ValidateSet('prereqs', 'firewall', 'firewall-off', 'kill')][string]$Action,
  [string]$Base,
  [ValidateRange(1024, 65535)][int]$Port = 8211,
  [ValidateSet('tailscale', 'public')][string]$Mode = 'tailscale'
)
. "$PSScriptRoot\common.ps1"
if (-not (Test-Admin)) { Fail '這支腳本需要系統管理員權限。' }
$Conf.Port = $Port; $Conf.Mode = $Mode
$GuardMark = "port=$Port;mode=$Mode;exe=$Exe"

function Remove-Guard { Get-NetFirewallRule -Group $Group -ErrorAction SilentlyContinue | Remove-NetFirewallRule }
function Set-Guard {
  Remove-Guard
  Get-PopupRules | Remove-NetFirewallRule
  # 放行規則綁定伺服器程式，所以 Windows 不會再跳出「允許存取」彈窗
  $allow = @{ Group = $Group; Description = $GuardMark; Direction = 'Inbound'; Action = 'Allow'; Protocol = 'UDP'; LocalPort = $Port; Program = $Exe }
  if ($Mode -eq 'tailscale') {
    # 只放行 Tailscale 網段（100.64.0.0/10、fd7a:115c:a1e0::/48），其餘來源一律封鎖；Windows 的封鎖規則優先於允許規則
    New-NetFirewallRule @allow -DisplayName 'Palworld allow Tailscale' -RemoteAddress '100.64.0.0/10', 'fd7a:115c:a1e0::/48' | Out-Null
    New-NetFirewallRule -Group $Group -Description $GuardMark -DisplayName 'Palworld block non-Tailscale' -Direction Inbound -Action Block -Protocol UDP -LocalPort $Port `
      -RemoteAddress '0.0.0.0-100.63.255.255', '100.128.0.0-255.255.255.255', '::-fd7a:115c:a1df:ffff:ffff:ffff:ffff:ffff', 'fd7a:115c:a1e1::-ffff:ffff:ffff:ffff:ffff:ffff:ffff:ffff' | Out-Null
  } else {
    New-NetFirewallRule @allow -DisplayName 'Palworld public UDP' | Out-Null
  }
}

function Install-FromMicrosoft([string]$Name, [string]$Url, [string]$Arguments) {
  Write-Host "==> 安裝 $Name"
  $f = Join-Path $env:TEMP ([IO.Path]::GetFileName(([Uri]$Url).AbsolutePath))
  Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $f
  $sig = Get-AuthenticodeSignature $f
  if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { throw "$Name 的安裝檔簽章不對，沒有執行" }
  $p = Start-Process $f -ArgumentList $Arguments -PassThru
  $p.WaitForExit()
}

switch ($Action) {
  'prereqs' {
    # 每一項各自處理：一項失敗不影響其他項，最後由 setup.ps1 檢查結果
    if (-not (Test-Path "$env:WINDIR\System32\xinput1_3.dll")) {
      # Windows 11 只內建 DirectX 12，不含伺服器需要的 xinput1_3.dll 等舊元件
      try { Install-FromMicrosoft 'DirectX 執行元件（舊版）' 'https://download.microsoft.com/download/1/7/1/1718CCC4-6315-4D8E-9543-8E28A4E18C4C/dxwebsetup.exe' '/Q' }
      catch { Write-Host "!! $($_.Exception.Message)" -ForegroundColor Yellow }
    }
    if ((Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\X64' -ErrorAction SilentlyContinue).Installed -ne 1) {
      try { Install-FromMicrosoft 'Visual C++ 執行元件' 'https://aka.ms/vs/17/release/vc_redist.x64.exe' '/install /quiet /norestart' }
      catch { Write-Host "!! $($_.Exception.Message)" -ForegroundColor Yellow }
    }
    if ($Mode -eq 'tailscale' -and -not (Get-TailscaleExe) -and (Get-Command winget -ErrorAction SilentlyContinue)) {
      Write-Host '==> 安裝 Tailscale'
      winget install --id Tailscale.Tailscale -e --accept-source-agreements --accept-package-agreements
    }
    Set-Guard
  }
  'firewall'     { Set-Guard }
  'firewall-off' { Remove-Guard; Get-PopupRules | Remove-NetFirewallRule }
  'kill'         { Get-PalProcess | Stop-Process -Force }
}
exit 0
