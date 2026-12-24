<#
.SYNOPSIS
  建置 Windows 安裝檔 packaging\dist\PrivatePalServerSetter-Setup-<版本>.exe

.DESCRIPTION
  1. 下載固定版本的可攜式 CPython 3.11（核對 SHA-256），去掉用不到的部分。
  2. 複製程式檔、產生 THIRD-PARTY-NOTICES.txt。
  3. 用 Inno Setup 編譯 packaging\app.iss；電腦上沒有 Inno Setup 時會下載（核對 SHA-256）並解到暫存資料夾，不會安裝到電腦。
  4. 寫出 .sha256，並複製一份固定檔名的 PrivatePalServerSetter-Setup.exe（README 的下載按鈕用）。

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File packaging\build.ps1
#>
param([string]$WorkDir, [string]$OutDir, [string]$Iscc)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$PyBuild  = 'cpython-3.11.18+20261110'
$PyUrl    = 'https://github.com/astral-sh/python-build-standalone/releases/download/20261110/cpython-3.11.18%2B20261110-x86_64-pc-windows-msvc-install_only.tar.gz'
$PySha    = '5ca7e23bbcc8933a75f4ae9c3a5e5d1ffae5fd143aec9a9d77cf5124cc6e0eef'
$InnoUrl  = 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe'
$InnoSha  = 'a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c'
$IslUrl   = 'https://raw.githubusercontent.com/jrsoftware/issrc/is-6_7_4/Files/Languages/Unofficial/ChineseTraditional.isl'
$IslSha   = 'ab22b0ebf82969d1c9a7208e0e9f60e5119c0c95b9dacc00eb8e5582c7d3c604'

$Name = 'PrivatePalServerSetter'
$Pack = $PSScriptRoot
$Root = Split-Path -Parent $Pack
if (-not $WorkDir) { $WorkDir = Join-Path $Pack '_build' }
if (-not $OutDir) { $OutDir = Join-Path $Pack 'dist' }
$Dl = Join-Path $WorkDir 'downloads'
$Stage = Join-Path $WorkDir 'stage'
New-Item -ItemType Directory -Force $Dl, $OutDir | Out-Null

$m = Select-String -Path (Join-Path $Root 'palsetter/__init__.py') -Pattern '__version__\s*=\s*"([^"]+)"'
$Version = $m.Matches[0].Groups[1].Value
$NumVersion = ($Version -split '-')[0]     # Windows 的版本欄位只收數字：2.1-alpha1 → 2.1

function Get-Verified([string]$Url, [string]$Sha, [string]$File) {
  $dest = Join-Path $Dl $File
  if (-not (Test-Path $dest) -or (Get-FileHash $dest -Algorithm SHA256).Hash -ne $Sha) {
    Write-Host "    下載 $Url"
    Invoke-WebRequest -UseBasicParsing -Uri $Url -OutFile $dest
    if ((Get-FileHash $dest -Algorithm SHA256).Hash -ne $Sha) { Remove-Item $dest; throw "SHA-256 不符：$Url" }
  }
  return $dest
}

Write-Host "==> 1/4 $PyBuild"
$tgz = Get-Verified $PyUrl $PySha 'python.tar.gz'
if (Test-Path $Stage) { Remove-Item -Recurse -Force $Stage }
New-Item -ItemType Directory -Force $Stage | Out-Null
tar -xzf $tgz -C $Stage
if ($LASTEXITCODE -ne 0) { throw 'tar 解壓失敗' }
$Py = Join-Path $Stage 'python'
$hostPy = if ($env:OS -eq 'Windows_NT') { Join-Path $Py 'python.exe' } else { 'python3' }
& $hostPy -I (Join-Path $Pack 'make_notices.py') $Py (Join-Path $Stage 'THIRD-PARTY-NOTICES.txt') --version $Version --python-build $PyBuild
if ($LASTEXITCODE -ne 0) { throw 'make_notices.py 失敗' }
foreach ($d in 'include', 'libs', 'Scripts', 'Lib/site-packages', 'Lib/ensurepip', 'Lib/test', 'Lib/idlelib', 'Lib/lib2to3', 'Lib/turtledemo', 'Lib/tkinter/test') {
  $p = Join-Path $Py $d
  if (Test-Path $p) { Remove-Item -Recurse -Force $p }
}
Get-ChildItem $Py -Recurse -Include '*.pdb', '_test*.pyd' | Remove-Item -Force
Get-ChildItem $Py -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force

Write-Host "==> 2/4 程式檔（$Version）"
$App = Join-Path $Stage 'app'
New-Item -ItemType Directory -Force (Join-Path $App 'packaging') | Out-Null
Copy-Item (Join-Path $Root 'launcher.pyw'), (Join-Path $Root 'LICENSE.md') $App
Copy-Item (Join-Path $Pack 'app.ico') (Join-Path $App 'packaging')
foreach ($d in 'palsetter', 'scripts') { Copy-Item (Join-Path $Root $d) $App -Recurse }
Get-ChildItem $App -Recurse -Directory -Filter '__pycache__' | Remove-Item -Recurse -Force

Write-Host '==> 3/4 Inno Setup'
if (-not $Iscc) {
  $Iscc = Join-Path $WorkDir 'inno/ISCC.exe'
  if (-not (Test-Path $Iscc)) {
    $exe = Get-Verified $InnoUrl $InnoSha 'innosetup.exe'
    $dir = Split-Path $Iscc     # portable 模式：不寫登錄、不建捷徑
    $p = Start-Process $exe -Wait -PassThru -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CURRENTUSER', '/PORTABLE=1', '/NOICONS', "/DIR=`"$dir`""
    if ($p.ExitCode -ne 0 -or -not (Test-Path $Iscc)) { throw "Inno Setup 解壓失敗（$($p.ExitCode)）" }
  }
}
$isl = Get-Verified $IslUrl $IslSha 'ChineseTraditional.isl'
& $Iscc /Qp "/DAppVersion=$Version" "/DNumVersion=$NumVersion" "/DStageDir=$Stage" "/DOutDir=$OutDir" "/DIslFile=$isl" (Join-Path $Pack 'app.iss')
if ($LASTEXITCODE -ne 0) { throw "ISCC 失敗（$LASTEXITCODE）" }

Write-Host '==> 4/4 雜湊'
$setup = Join-Path $OutDir "$Name-Setup-$Version.exe"
$sha = (Get-FileHash $setup -Algorithm SHA256).Hash.ToLower()
[IO.File]::WriteAllText("$setup.sha256", "$sha *$Name-Setup-$Version.exe`n")
Copy-Item $setup (Join-Path $OutDir "$Name-Setup.exe") -Force
Write-Host ("完成：{0}（{1:N1} MB）`nSHA-256：{2}" -f $setup, ((Get-Item $setup).Length / 1MB), $sha)
