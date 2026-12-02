# HSC Borsa Analiz — Windows tek EXE derleme
$ErrorActionPreference = 'Continue'
$root = $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$dist = Join-Path $root 'dist_windows'
$build = Join-Path $root 'build_exe'
$work = Join-Path $root 'C:\Users\hakan\AppData\Local\Temp\hsc_pyinstaller'

Write-Host "[HSC-WIN] PyInstaller ile tek EXE uretiliyor..."
& $py -m PyInstaller --noconfirm --clean --onefile --windowed `
  --name "HSC_Borsa_Analiz" `
  --distpath $dist --workpath $build --specpath $root `
  --add-data "$root\streamlit_app.py;." `
  --add-data "$root\app_pages;app_pages" `
  --add-data "$root\ui;ui" `
  --add-data "$root\borsa_bot;borsa_bot" `
  --add-data "$root\config.yaml;." `
  --add-data "$root\KULLANIM_KILAVUZU.md;." `
  --hidden-import "streamlit" `
  --hidden-import "pandas" `
  --hidden-import "numpy" `
  --hidden-import "yaml" `
  --hidden-import "plotly" `
  --hidden-import "segno" `
  (Join-Path $root 'desktop_launcher.py') 2>&1 | Out-Host

if ($LASTEXITCODE -ne 0) { Write-Host "[HSC-WIN] DERLEME BASARISIZ"; exit 1 }
$exe = Join-Path $dist 'HSC_Borsa_Analiz.exe'
if (Test-Path $exe) {
  Write-Host "[HSC-WIN] TAMAM: $exe"
  Get-Item $exe | Select-Object Name, Length, LastWriteTime
} else {
  Write-Host "[HSC-WIN] EXE bulunamadi"
}
