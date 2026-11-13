# ТППЕ Скопје - поставување на базата за пожари (П-1 + П-2). Се стартува ЕДНАШ на компјутер со целосен Microsoft Access.
# Ги гради формите и извештаите во TPPE_Pozari.accdb и ја поврзува со базата на податоци.
# Интерактивно:  двоен клик на Setup_TPPE.cmd
# Без прашања:   powershell -ExecutionPolicy Bypass -File Setup_TPPE.ps1 -DataPath "\\PC\TPPE\TPPE_Pozari_Data.accdb" -DocPath "\\PC\TPPE\Dokumenti" -Quiet
param(
  [string]$DataPath = '',
  [string]$DocPath  = '',
  [switch]$Quiet
)
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$fe   = Join-Path $here 'TPPE_Pozari.accdb'
$bas  = Join-Path $here 'modTPPE.bas'
$beDefault = Join-Path $here 'TPPE_Pozari_Data.accdb'
$log = Join-Path $here 'setup_log.txt'

Write-Host ''
Write-Host 'ТППЕ Скопје - поставување (П-1 + П-2)' -ForegroundColor Cyan
foreach ($f in @($fe, $bas)) { if (-not (Test-Path -LiteralPath $f)) { throw "Недостасува датотека: $f" } }

$be = $DataPath
if ([string]::IsNullOrWhiteSpace($be) -and -not $Quiet) {
  Write-Host 'Совет: ПРВО копирајте ја TPPE_Pozari_Data.accdb во споделената папка на главниот компјутер, па тука внесете ја МРЕЖНАТА патека, пр. \\PC-NAME\TPPE\TPPE_Pozari_Data.accdb'
  $be = Read-Host "Патека до БАЗАТА НА ПОДАТОЦИ [$beDefault]"
}
if ([string]::IsNullOrWhiteSpace($be)) { $be = $beDefault }
$be = $be.Trim('"')
if (-not (Test-Path -LiteralPath $be)) { throw "Базата на податоци не е пронајдена: $be" }

$docDefault = Join-Path (Split-Path -Parent $be) 'Dokumenti'
$doc = $DocPath
if ([string]::IsNullOrWhiteSpace($doc) -and -not $Quiet) { $doc = Read-Host "Папка за скенови/фотографии [$docDefault]" }
if ([string]::IsNullOrWhiteSpace($doc)) { $doc = $docDefault }
$doc = $doc.Trim('"').TrimEnd('\')
New-Item -ItemType Directory -Force -Path $doc | Out-Null

Write-Host "База на податоци : $be"
Write-Host "Документи        : $doc"
Write-Host 'Се стартува Access...'
$a = New-Object -ComObject Access.Application
$a.Visible = -not $Quiet
try { $a.AutomationSecurity = 1 } catch {}
$a.OpenCurrentDatabase($fe)
try { $a.DoCmd.DeleteObject(5, 'modTPPE') } catch {}
$a.LoadFromText(5, 'modTPPE', $bas)
$ok = $a.Run('TPPE_Setup', $be, $doc, [bool]$Quiet)
$a.CloseCurrentDatabase()
$a.Quit()
[void][Runtime.InteropServices.Marshal]::ReleaseComObject($a)

if (Test-Path $log) { Get-Content $log -Tail 5 }
if ($ok) {
  Write-Host ''
  Write-Host 'ГОТОВО (DONE). Копирајте ја TPPE_Pozari.accdb на секој компјутер за внес (секој компјутер своја копија).' -ForegroundColor Green
  exit 0
} else {
  Write-Host 'Поставувањето НЕ УСПЕА (FAILED) - испратете ја setup_log.txt до ИТ.' -ForegroundColor Red
  exit 1
}
