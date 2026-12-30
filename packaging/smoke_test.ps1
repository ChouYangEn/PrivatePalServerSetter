<#
  安裝檔的冒煙測試：靜默安裝到暫存資料夾 → 用內附的 Python 開主視窗自我測試 → 用主視窗的方式更新 → 解除安裝。
  需要系統管理員；這台電腦已經裝了 PrivatePalServerSetter 時會拒絕執行（同一個 AppId）。
    powershell -ExecutionPolicy Bypass -File packaging\smoke_test.ps1 -Installer packaging\dist\PrivatePalServerSetter-Setup.exe
#>
param([Parameter(Mandatory = $true)][string]$Installer)
$ErrorActionPreference = 'Stop'
$key = 'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{B7C2D6E4-3E0B-4B57-9C39-5A1F7E2D8C61}_is1'
if (Test-Path $key) { throw '這台電腦已經安裝了 PrivatePalServerSetter，不執行測試。' }
$work = Join-Path $env:TEMP 'palsetter smoke'     # 路徑故意有空格
$dir = Join-Path $work 'app dir'
if (Test-Path $work) { Remove-Item $work -Recurse -Force }
New-Item -ItemType Directory $work | Out-Null

$p = Start-Process $Installer -Wait -PassThru -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/TASKS=""', "/DIR=`"$dir`""
if ($p.ExitCode -ne 0) { throw "安裝失敗（$($p.ExitCode)）" }
foreach ($f in 'app\launcher.pyw', 'app\scripts\palctl.ps1', 'python\pythonw.exe', 'THIRD-PARTY-NOTICES.txt') {
  if (-not (Test-Path (Join-Path $dir $f))) { throw "缺少 $f" }
}
$env:PALSETTER_LOCAL = Join-Path $work 'local'
$out = Join-Path $work 'selftest.json'
$p = Start-Process (Join-Path $dir 'python\pythonw.exe') -PassThru -ArgumentList "`"$dir\app\launcher.pyw`"", '--selftest', "`"$out`""
if (-not $p.WaitForExit(60000)) { $p.Kill(); throw '主視窗 60 秒內沒有結束' }
if (-not (Test-Path $out)) { throw "主視窗沒有開起來：$(Get-Content "$env:PALSETTER_LOCAL\launcher.log" -Raw -ErrorAction SilentlyContinue)" }
Write-Host "主視窗：$(Get-Content $out -Raw)"

# 主視窗的「更新」：執行安裝檔，裝回原本的資料夾，並自動重新開啟主視窗
$mark = Join-Path $dir 'app\old-version.txt'
Set-Content $mark 'x'
$setup = (Resolve-Path $Installer).Path
& (Join-Path $dir 'python\python.exe') -I -c "import sys; from pathlib import Path; sys.path.insert(0, r'$dir\app'); from palsetter import updates; assert updates.can_self_update(); updates.install(Path(r'$setup'))"
if ($LASTEXITCODE) { throw '更新沒有執行' }
for ($i = 0; $i -lt 90; $i++) {
  $w = Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -like "*$dir*launcher.pyw*" }
  if ($w) { break }
  Start-Sleep 1
}
if (Test-Path $mark) { throw '更新後舊檔還在' }
if (-not $w) { throw '更新後主視窗沒有重新開啟' }
Start-Sleep 5
if (-not (Get-Process -Id $w.ProcessId -ErrorAction SilentlyContinue)) { throw '重新開啟的主視窗馬上就結束了' }
Stop-Process -Id $w.ProcessId -Force
Write-Host "更新：$i 秒後重新開啟"
Start-Sleep 2

Start-Process (Join-Path $dir 'unins000.exe') -Wait -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'
for ($i = 0; $i -lt 30 -and (Test-Path $dir); $i++) { Start-Sleep 1 }
if (Test-Path $dir) { throw "解除安裝後還有檔案：$dir" }
if (Test-Path $key) { throw '解除安裝登錄還在' }
Remove-Item $work -Recurse -Force
Write-Host 'ALL PASS'
