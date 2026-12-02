# TAM QA TARAMASI RAPORU (::DEV63)

Tarih: 2026-12-01T05:54:29 · Süre: 242.6 sn
Sayfa: 45 · hatalı: 0
Endpoint: 63 · hatalı: 0
Karar: NO-GO · gerçek emir YOK · salt okunur tarama

| Sayfa | Exception | Teknik Sızıntı | NO-GO görünür |
|---|---|---|---|
| acil_denetim | 0 | yok | evet |
| admin | 0 | yok | hayır |
| ajans | 0 | yok | hayır |
| akilli_panel | 0 | yok | evet |
| akilli_yaptirim | 0 | yok | evet |
| ana_panel | 0 | yok | evet |
| anlik | 0 | yok | evet |
| ayarlar | 0 | yok | hayır |
| bot | 0 | yok | hayır |
| bot_durumu | 0 | yok | evet |
| canli | 0 | yok | evet |
| cihaz_aynasi | 0 | yok | evet |
| denetim | 0 | yok | hayır |
| dunya_borsalari | 0 | yok | evet |
| dunya_izleme | 0 | yok | hayır |
| finansal_analiz | 0 | yok | hayır |
| firsat_maliyeti | 0 | yok | evet |
| grid_ve_arbitraj | 0 | yok | evet |
| hata_panosu | 0 | yok | hayır |
| hesabim | 0 | yok | hayır |
| hisse | 0 | yok | hayır |
| kapsamli_tarama | 0 | yok | evet |
| kar_merkezi | 0 | yok | evet |
| kar_stratejisi | 0 | yok | evet |
| kimlik_ve_erisim | 0 | yok | evet |
| kullanici_karari | 0 | yok | evet |
| kurallarim | 0 | yok | evet |
| laboratuvar | 0 | yok | evet |
| meta_isbirligi | 0 | yok | evet |
| olasilik_portfoyu | 0 | yok | evet |
| otonom_durum | 0 | yok | evet |
| paper_raporu | 0 | yok | hayır |
| performans | 0 | yok | hayır |
| piyasa | 0 | yok | hayır |
| piyasa_korumasi | 0 | yok | evet |
| portfoy | 0 | yok | evet |
| risk | 0 | yok | hayır |
| sermaye_rotasyonu | 0 | yok | evet |
| sinyal_kalitesi | 0 | yok | hayır |
| sistem_durumu | 0 | yok | evet |
| tarayici | 0 | yok | hayır |
| terminal | 0 | yok | hayır |
| varliklarim | 0 | yok | hayır |
| yonetim_merkezi | 0 | yok | evet |
| streamlit_app | 0 | yok | evet |

| Endpoint | Status | Verdict | GO | Live |
|---|---|---|---|---|
| /health | 200 | None | None | False |
| /timeframes | 200 | NO-GO | None | False |
| /experiment-config/nearest | 200 | NO-GO | False | False |
| /experiment-config | 200 | NO-GO | False | False |
| /experiment-config/load | 200 | NO-GO | False | False |
| /evidence/suggest | 200 | NO-GO | False | False |
| /evidence-archive | 200 | NO-GO | None | False |
| /evidence-chain | 200 | NO-GO | False | False |
| /performance/panel | 200 | NO-GO | False | False |
| /bot/audit | 200 | NO-GO | False | False |
| /global/markets | 200 | NO-GO | False | False |
| /global/validate | 200 | NO-GO | False | False |
| /global/fetch | 200 | NO-GO | None | False |
| /watchlist | 200 | NO-GO | False | False |
| /watchlist/history | 200 | NO-GO | False | False |
| /watchlist/export | 200 | NO-GO | False | False |
| /auth/verify | 200 | NO-GO | False | False |
| /gate/status | 200 | NO-GO | False | False |
| /deploy/checklist | 200 | NO-GO | False | False |
| /alerts/scheduler-status | 200 | None | None | False |
| /gate/alerts | 200 | NO-GO | False | False |
| /action/feedback | 200 | NO-GO | False | False |
| /install/bridge | 200 | NO-GO | False | False |
| /install/status | 200 | NO-GO | False | False |
| /install/manifest | 200 | None | None | False |
| /install/verify | 200 | None | None | False |
| /apk | 200 | None | None | None |
| /install/download | 200 | None | None | None |
| /experiment-log | 200 | NO-GO | False | False |
| /experiment-log/audit | 200 | NO-GO | False | False |
| /experiment-plan | 200 | NO-GO | False | False |
| /go-gap | 200 | NO-GO | False | False |
| /digest | 200 | NO-GO | None | False |
| /overview | 200 | NO-GO | None | False |
| /archive/status | 200 | NO-GO | None | False |
| /report/modules | 200 | NO-GO | False | False |
| /report/text | 200 | NO-GO | None | False |
| /setup-code | 200 | None | None | False |
| /report | 200 | NO-GO | None | False |
| /journal | 200 | NO-GO | None | False |
| /data/freshness/policy | 200 | NO-GO | False | False |
| /data/freshness/check | 200 | NO-GO | False | False |
| /freshness | 200 | NO-GO | None | False |
| /price/check | 200 | NO-GO | None | False |
| /perf | 200 | NO-GO | None | False |
| /suggestions/v2 | 200 | NO-GO | None | False |
| /regressions | 200 | NO-GO | None | False |
| /params/versions | 200 | NO-GO | None | False |
| /weekly | 200 | NO-GO | None | False |
| /risk | 200 | NO-GO | None | False |
| /health/resilient | 200 | None | None | False |
| /health/ready | 200 | None | None | False |
| /export | 200 | NO-GO | None | False |
| /portfolio | 200 | NO-GO | None | False |
| /varliklar | 200 | None | None | None |
| /changes | 200 | NO-GO | None | False |
| /suggestions | 200 | NO-GO | None | False |
| /history | 200 | NO-GO | None | False |
| /health/panel | 200 | NO-GO | None | False |
| /decisions | 200 | NO-GO | None | False |
| /metrics | 200 | None | None | False |
| /sync | 200 | None | None | False |
| /state | 200 | None | None | False |

::DEV119 — tarama artık ANA BETİĞİ de içerir. Ana betikteki global zamanlayıcı ve kurulum akışı da hatasız açılır. Global NO-GO satırı içerik caption'ları gerçek uygulamada her sayfada görünür; QA izole AppTest ile yakalamaz.


Replay parmak izi: e3a9a1125333 (::DEV171 — kanıtın kod sürümü)


Bulunan eksikler için kök neden + farklı yöntem `HATA_VE_DENETIM_LOGU.md` içinde kaydedilir.
