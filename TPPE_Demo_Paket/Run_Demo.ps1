# ТППЕ демо: прави демо инсталација за еднократна употреба во .\DemoRun и го пушта поставувањето без прашања.
# Потребен е ЦЕЛОСЕН Microsoft Access (2016/2019/2021/365, не Access Runtime). Python НЕ е потребен.
# користење:  powershell -NoProfile -ExecutionPolicy Bypass -File Run_Demo.ps1 [-Empty] [-Open]
#   -Empty : празна (продукциска) база наместо демо податоците (3x П-1 + 3x П-2)
#   -Open  : на крајот ја отвора готовата апликација во Access
param([switch]$Empty, [switch]$Open)
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$run  = Join-Path $here 'DemoRun'
try { $t = New-Object -ComObject Access.Application; $v = $t.Version; $t.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($t) }
catch { Write-Host 'FAIL: Microsoft Access не е инсталиран (COM Access.Application не постои).' -ForegroundColor Red; exit 2 }
Write-Host "Верзија на Access: $v"
if (Test-Path $run) { Remove-Item -Recurse -Force $run }
New-Item -ItemType Directory -Path $run | Out-Null
foreach ($f in 'TPPE_Pozari.accdb','modTPPE.bas','Setup_TPPE.ps1','Setup_TPPE.cmd') { Copy-Item (Join-Path $here "App\$f") $run }
$src = if ($Empty) { Join-Path $here 'App\TPPE_Pozari_Data.accdb' } else { Join-Path $here 'Demo\TPPE_Pozari_Data_DEMO.accdb' }
Copy-Item $src (Join-Path $run 'TPPE_Pozari_Data.accdb')
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $run 'Setup_TPPE.ps1') `
    -DataPath (Join-Path $run 'TPPE_Pozari_Data.accdb') -DocPath (Join-Path $run 'Dokumenti') -Quiet
$code = $LASTEXITCODE
Write-Host ''
Write-Host '---- setup_log.txt ----'
$log = Join-Path $run 'setup_log.txt'
if (Test-Path $log) { Get-Content $log } else { Write-Host '(setup_log.txt не е создадена)' }
if ($code -eq 0) {
  Write-Host "DEMO READY - демото е подготвено: $run\TPPE_Pozari.accdb" -ForegroundColor Green
  if ($Open) { Start-Process (Join-Path $run 'TPPE_Pozari.accdb') }
} else { Write-Host "SETUP FAILED - поставувањето не успеа (код $code) - вратете ја DemoRun\setup_log.txt" -ForegroundColor Red }
exit $code
