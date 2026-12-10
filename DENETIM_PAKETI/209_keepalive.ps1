$ErrorActionPreference = 'SilentlyContinue'
$root = 'C:\Users\hakan\OneDrive\Desktop\al sat boto'
$py = Join-Path $root '.venv\Scripts\pythonw.exe'  # pencereresiz: Start-Process WT penceresi acmasin
$app = Join-Path $root 'launch_app.py'
$mods = @('ui.watchdog_runner','ui.tr_runner','ui.autonomous_scheduler','ui.autonomous','ui.olasilik_motor')
$log = Join-Path $root 'users\keepalive.log'

function Write-KeepAliveLog([string]$line) {
    Add-Content -Path $log -Value "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $line" -Encoding UTF8
}

# NOT: Bu sistemde .venv\python.exe bir launcher'dir; gerçek işi global
# Python child yapar (bkz. autonomous_ops.process_state notu). Bu yüzden
# "global kopyaları temizle" YAPILMAZ — gerçek işçiler öldürülürdü.
foreach ($m in $mods) {
    $alive = Get-CimInstance Win32_Process -Filter "Name like '%python%'" |
        Where-Object { $_.CommandLine -like "*-m $m*" }
    if (-not $alive) {
        Start-Process -FilePath $py -ArgumentList @('-m', $m) -WorkingDirectory $root `
            -WindowStyle Hidden
        Write-KeepAliveLog "RESTART $m"
    }
}

# ::DEV222 — Streamlit daha önce izlenmiyordu; sunucu düşünce arayüz kapalı
# kalıyordu. launch_app.py zaten ayakta değilse başlatır (çift süreç açmaz).
$healthy = $false
try {
    $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8501/_stcore/health' `
        -UseBasicParsing -TimeoutSec 5
    $healthy = ($r.StatusCode -eq 200 -and "$($r.Content)".Trim() -eq 'ok')
} catch {
    $healthy = $false
}
if (-not $healthy) {
    & $py $app | Out-Null
    Write-KeepAliveLog 'RESTART streamlit (health check failed)'
}
