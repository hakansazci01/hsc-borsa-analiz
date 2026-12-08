# HSC Borsa Analiz — Windows tek EXE derleme
# ::DEV117 — Streamlit static + ui + app_pages + assets + PWA + metadata packaging.
$ErrorActionPreference = 'Continue'
$root = $PSScriptRoot
$py = Join-Path $root '.venv\Scripts\python.exe'
$dist = Join-Path $root 'dist_windows'
$build = Join-Path $root 'build_exe'
$work = Join-Path $env:TEMP 'hsc_pyinstaller'
$spec = Join-Path $root 'HSC_Borsa_Analiz.spec'

Write-Host "[HSC-WIN] PyInstaller ile tek EXE uretiliyor..."

if (Test-Path $spec) {
    # Checked-in custom spec; don't let PyInstaller rewrite it.
    & $py -m PyInstaller --noconfirm --clean `
      --distpath $dist --workpath $build `
      $spec 2>&1 | Out-Host
} else {
    # Fallback: generate PyInstaller spec from CLI if checked-in spec is missing.
    & $py -m PyInstaller --noconfirm --clean --onefile --windowed `
      --name "HSC_Borsa_Analiz" `
      --distpath $dist --workpath $build --specpath $root `
      --add-data "$root\streamlit_app.py;." `
      --add-data "$root\app_pages;app_pages" `
      --add-data "$root\ui;ui" `
      --add-data "$root\borsa_bot;borsa_bot" `
      --add-data "$root\assets;assets" `
      --add-data "$root\static;static" `
      --add-data "$root\config.yaml;." `
      --add-data "$root\KULLANIM_KILAVUZU.md;." `
      --collect-all "streamlit" `
      --hidden-import "streamlit" `
      --hidden-import "pandas" `
      --hidden-import "numpy" `
      --hidden-import "yaml" `
      --hidden-import "plotly" `
      --hidden-import "segno" `
      --hidden-import "altair" `
      --hidden-import "borsapy" `
      --hidden-import "croniter" `
      --hidden-import "dotenv" `
      --hidden-import "jsonschema" `
      --hidden-import "matplotlib" `
      --hidden-import "psutil" `
      --hidden-import "requests" `
      --hidden-import "websocket" `
      --hidden-import "yfinance" `
      --copy-metadata "streamlit" `
      --copy-metadata "altair" `
      --copy-metadata "pandas" `
      --copy-metadata "numpy" `
      --copy-metadata "plotly" `
      --copy-metadata "yfinance" `
      --copy-metadata "borsapy" `
      --copy-metadata "croniter" `
      --copy-metadata "segno" `
      --copy-metadata "jsonschema" `
      --copy-metadata "psutil" `
      --copy-metadata "matplotlib" `
      --copy-metadata "requests" `
      --copy-metadata "websocket-client" `
      (Join-Path $root 'desktop_launcher.py') 2>&1 | Out-Host
}

if ($LASTEXITCODE -ne 0) { Write-Host "[HSC-WIN] DERLEME BASARISIZ"; exit 1 }
$exe = Join-Path $dist 'HSC_Borsa_Analiz.exe'
if (Test-Path $exe) {
    $sizeMB = [math]::Round((Get-Item $exe).Length / 1MB, 1)
    Write-Host "[HSC-WIN] TAMAM: $exe ($sizeMB MB)"
} else {
    Write-Host "[HSC-WIN] DERLEME BASARISIZ: EXE bulunamadi"; exit 1
}
