# HSC güvenlik duvarı kısıtlaması (yönetici olarak çalışır).
$ErrorActionPreference = 'Continue'
Remove-NetFirewallRule -DisplayName 'HSC 8010-8501 yalniz yerel ag' -ErrorAction SilentlyContinue
Remove-NetFirewallRule -DisplayName 'HSC 8010-8501 genel ag BLOK' -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName 'HSC 8010-8501 yalniz yerel ag' -Direction Inbound `
    -Action Allow -Protocol TCP -LocalPort 8010,8501 -RemoteAddress LocalSubnet `
    -Profile Private,Domain | Out-Null
New-NetFirewallRule -DisplayName 'HSC 8010-8501 genel ag BLOK' -Direction Inbound `
    -Action Block -Protocol TCP -LocalPort 8010,8501 -Profile Public | Out-Null
'OK' | Set-Content -Path "$env:TEMP\hsc_firewall_result.txt" -Encoding utf8
