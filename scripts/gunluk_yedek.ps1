# Gunluk yedek: sifreli yedek al + Blomp'a yukle.
# Zamanlanmis gorev: HSC Gunluk Yedek (her gun 03:00).
$ErrorActionPreference = 'Stop'
$kok = Split-Path $PSScriptRoot -Parent
$py = Join-Path $kok '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { throw "Python bulunamadi: $py" }

Write-Host "== Sifreli yedek aliniyor =="
& $py -c "from ui import backup_recovery as br; r = br.create_backup(); print('yedek:', r.get('path'))"
if ($LASTEXITCODE -ne 0) { throw "Yedek alinamadi" }

Write-Host "== Blomp'a yukleniyor =="
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'blomp_yedek.ps1')
if ($LASTEXITCODE -ne 0) { throw "Blomp yuklemesi basarisiz" }
Write-Host "GUNLUK YEDEK TAMAM"
