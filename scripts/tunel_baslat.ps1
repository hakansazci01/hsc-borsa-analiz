# HSC hizli tunel: panel (8501) ve backend (8010) icin gecici https adresleri.
# Kart/hesap gerekmez (Cloudflare Quick Tunnel). Adresler surec kapaninca degisir.
$ErrorActionPreference = 'Stop'

$cf = Join-Path $env:USERPROFILE 'cloudflared.exe'
if (-not (Test-Path $cf)) {
    Write-Host 'cloudflared indiriliyor...'
    Invoke-WebRequest -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile $cf -UseBasicParsing
}

function Baslat([string]$ad, [int]$port) {
    $log = Join-Path $env:TEMP "tunnel_$ad.log"
    Remove-Item $log -ErrorAction SilentlyContinue
    Start-Process -FilePath $cf `
        -ArgumentList 'tunnel', '--url', "http://localhost:$port", '--no-autoupdate' `
        -RedirectStandardError $log `
        -RedirectStandardOutput (Join-Path $env:TEMP "tunnel_${ad}_out.log") `
        -WindowStyle Hidden
    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep -Seconds 1
        $m = Select-String -Path $log -Pattern 'https://[a-z0-9-]+\.trycloudflare\.com' -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($m) { return $m.Matches.Value }
    }
    return ''
}

$panel = Baslat 'panel' 8501
$backend = Baslat 'backend' 8010
Write-Host "PANEL:   $panel"
Write-Host "BACKEND: $backend"

$hedef = Join-Path (Split-Path $PSScriptRoot -Parent) 'users\tunel_urls.txt'
New-Item -ItemType Directory -Force (Split-Path $hedef) | Out-Null
@(
    "panel=$panel"
    "backend=$backend"
    "panel_health=$panel/_stcore/health"
    "backend_health=$backend/health"
    "at=$(Get-Date -Format o)"
) | Set-Content $hedef -Encoding utf8
Write-Host "kaydedildi: $hedef"
