# check.ps1 — 檢查這台電腦適不適合開服。只讀取資訊，不改任何設定。
#   powershell -ExecutionPolicy Bypass -File .\check.ps1
# 回報問題時可以附上輸出，但請先把「外界看到的 IPv4」與本機位址遮掉。
if ($env:PALSETTER_GUI) { try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding $false } catch { } }
"===== 1. 系統 ====="
$os = Get-CimInstance Win32_OperatingSystem
"OS: $($os.Caption) $($os.Version)  $($os.OSArchitecture)"
"CPU logical cores: $([Environment]::ProcessorCount)"
"RAM: {0:N1} GB" -f ($os.TotalVisibleMemorySize/1MB)
Get-PSDrive -PSProvider FileSystem | Where-Object { $_.Free } | ForEach-Object { "{0}: free {1:N1} GB" -f $_.Name, ($_.Free/1GB) }

"`n===== 2. 網路位址 ====="
$local = Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' }
$local | ForEach-Object { "  $($_.InterfaceAlias)  $($_.IPAddress)/$($_.PrefixLength)" }
"IPv6 (global):"
Get-NetIPAddress -AddressFamily IPv6 | Where-Object { $_.PrefixOrigin -ne 'WellKnown' -and $_.IPAddress -notlike 'fe80*' -and $_.IPAddress -ne '::1' } | ForEach-Object { "  $($_.InterfaceAlias)  $($_.IPAddress)" }
try { $pub = (Invoke-RestMethod -Uri https://api.ipify.org -TimeoutSec 6) } catch { $pub = $null }
"外界看到的 IPv4: $pub"
if ($pub -and ($local.IPAddress -contains $pub)) { "=> 結論: 這台『直接』拿到公網 IP，不需要路由器 port forwarding。" }
else { "=> 結論: 這台在 NAT 後面。直接開 port 需要在路由器設定 port forwarding；用 Tailscale 就不需要。" }

"`n===== 3. Windows 防火牆 ====="
Get-NetFirewallProfile | Select-Object Name, Enabled, DefaultInboundAction | Format-Table -AutoSize | Out-String
Get-NetConnectionProfile | Select-Object InterfaceAlias, NetworkCategory | Format-Table -AutoSize | Out-String

"===== 4. 有程式在用 8211 / 27015 嗎 ====="
$u = Get-NetUDPEndpoint -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in 8211, 27015 }
if ($u) { $u | Format-Table LocalAddress, LocalPort, OwningProcess } else { "沒有 (正常)" }

"`n===== 5. 既有工具 ====="
foreach ($c in 'tailscale','winget') { "  {0,-10} {1}" -f $c, ((Get-Command $c -ErrorAction SilentlyContinue).Source) }
if (Get-Command tailscale -ErrorAction SilentlyContinue) { tailscale status 2>&1 | Select-Object -First 5 }

"`n===== 6. 對外連線測試 ====="
foreach ($url in 'https://steamcdn-a.akamaihd.net','https://tailscale.com') {
  try { $r = Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 6 -Method Head; "  $url -> $($r.StatusCode)" } catch { "  $url -> $($_.Exception.Message)" }
}
"`n===== 7. 伺服器需要的執行元件 ====="
"  舊版 DirectX (xinput1_3.dll): $(if (Test-Path "$env:WINDIR\System32\xinput1_3.dll") { '有' } else { '沒有（安裝時會自動補）' })"
"`n檢查完成。"
