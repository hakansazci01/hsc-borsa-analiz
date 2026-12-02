# MALİYET-FARKINDALIKLI STRATEJİ RAPORU

2026 literatürü: sinyal büyüklüğü işlem maliyetini aşmadan pozisyon değiştirilmez (λ=2). Gerçek saatlik fiyatlarla walk-forward karşılaştırma yapıldı. Gerçek emir YOK.

## BTC_TRY · 1000 saat

- trend: net %-6.6110 · bar başına %-0.007555 · işlem 12
- meanrev: net %-27.3717 · bar başına %-0.031282 · işlem 30
- DSR: 0.001 — Şansla uyumlu; strateji kanıtlanmadı.
- Maliyet: %0.600 · λ=2.0

## ETH_TRY · 1000 saat

- trend: net %-8.7984 · bar başına %-0.010055 · işlem 19
- meanrev: net %-26.5194 · bar başına %-0.030308 · işlem 44
- DSR: 0.076 — Şansla uyumlu; strateji kanıtlanmadı.
- Maliyet: %0.600 · λ=2.0

**Yorum:** Modellerin brüt sinyali olsa bile komisyon, spread ve kayma sonrası net getiri negatif veya sıfıra yakın. Bu, gerçek parayla işlem açmak için yeterli kenar olmadığını gösterir.

Karar: **NO-GO** — gerçek emir kapalı, `live_allowed=false`.

