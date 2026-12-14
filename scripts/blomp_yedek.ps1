# HSC sifreli yedekleri Blomp'a (S3) yukler.
#
# Gereken: users/blomp_s3.json  (git disi; ornek: scripts/blomp_s3.example.json)
#   { "access_key_id": "BLMP...", "secret_access_key": "...",
#     "bucket": "kullanici-at-ornek.com", "endpoint": "https://storage.blomp.com",
#     "region": "us-east-1" }
#
# Yalnizca SIFRELI yedekler yuklenir (users/backups). Keystore yedegi gibi
# duz dosyalar buluta KONULMAZ; onlar USB/cihaz yedegi olarak kalir.
$ErrorActionPreference = 'Stop'

$kok = Split-Path $PSScriptRoot -Parent
$cfgYol = Join-Path $kok 'users\blomp_s3.json'
$rclone = Join-Path $env:USERPROFILE 'rclone\rclone.exe'
if (-not (Test-Path $rclone)) { throw "rclone bulunamadi: $rclone" }
if (-not (Test-Path $cfgYol)) {
    throw "Blomp S3 anahtari yok: $cfgYol (ornek: scripts/blomp_s3.example.json)"
}
$cfg = Get-Content $cfgYol -Raw | ConvertFrom-Json
foreach ($alan in 'access_key_id', 'secret_access_key', 'bucket') {
    if (-not $cfg.$alan) { throw "Blomp ayari eksik: $alan" }
}
$endpoint = if ($cfg.endpoint) { $cfg.endpoint } else { 'https://storage.blomp.com' }
$region = if ($cfg.region) { $cfg.region } else { 'us-east-1' }

# Sirlar rclone yapilandirmasina YAZILMAZ; yalnizca bu surece ortam degiskeni.
$env:RCLONE_CONFIG_BLOMP_TYPE = 's3'
$env:RCLONE_CONFIG_BLOMP_PROVIDER = 'Other'
$env:RCLONE_CONFIG_BLOMP_ENDPOINT = $endpoint
$env:RCLONE_CONFIG_BLOMP_REGION = $region
$env:RCLONE_CONFIG_BLOMP_ACCESS_KEY_ID = "$($cfg.access_key_id)"
$env:RCLONE_CONFIG_BLOMP_SECRET_ACCESS_KEY = "$($cfg.secret_access_key)"

$kaynak = Join-Path $kok 'users\backups'
if (-not (Test-Path $kaynak)) {
    Write-Host "Yedek klasoru yok: $kaynak (once panelden yedek alin)"
    exit 0
}

function Rclone {
    # PowerShell 5.1 yerel programların stderr'ini hata sayar; çıkış kodunu
    # kendimiz denetleriz. Çıktı doğrudan yazılır, dönüş değeri YALNIZ koddur.
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arg)
    $onceki = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & $rclone @Arg --log-level ERROR 2>&1 | ForEach-Object { Write-Host "$_" }
    $kod = $LASTEXITCODE
    $ErrorActionPreference = $onceki
    return $kod
}

Write-Host "== Blomp baglantisi =="
if ((Rclone lsd blomp:) -ne 0) { throw "Blomp baglantisi kurulamadi (anahtar/kova adi?)" }

Write-Host "== Sifreli yedekler yukleniyor =="
# copy (sync DEGIL): buluttaki eski yedekler asla silinmez.
if ((Rclone copy $kaynak "blomp:$($cfg.bucket)/hsc-yedek" --transfers 2) -ne 0) {
    throw "Yukleme basarisiz"
}

Write-Host "== Dogrulama =="
$kod = Rclone ls "blomp:$($cfg.bucket)/hsc-yedek"
Write-Host "TAMAM: yedekler Blomp'ta (sifreli)."
