# META AI ↔ OPENCODE ORTAK ÇALIŞMA RAPORU — 24.11.2026

## Yöntem
Kullanıcı Meta AI sekmesini oturum açık açtı. OpenCode tarayıcı aracıyla sekmeye
bağlandı; gerçek giriş alanının gizli textarea değil `data-testid="composer-input"`
contenteditable DIV (Lexical) olduğu tespit edildi. `execCommand('insertText')` +
gerçek "Gönder" tıklamasıyla 7 tur soru–cevap yapıldı. Her cevap kaydedildi,
`meta_bridge` / `meta_loop` kapılarından geçirildi, kod+test+log ile uygulandı.

## Tur özeti

| Tur | Konu | Meta önerisi | Gerçek sonuç | Karar |
|---|---|---|---|---|
| 1 | İşbirliği algoritması | 5 maddelik protokol (ham veri → 1 hipotez → doğrula → kabul/red → döngü) | 6 kapı geçti | **KABUL + kodlandı** (`ui/meta_loop.py`, 15 test) |
| 2 | Eksik mekanizma | Recenter: band dışında merkez kaydır | İşlem arttı ama net ≤0; 15m kârlıyken zarar | **RED** (kendi çürütmesi) |
| 3 | H3 | Aralık %1,5→%3 | 4h net -1.262%, 15m 5 işlem<30 | **RED** |
| 4 | H4 | Taker → post-only maker dolum | Sahte dolum elendi (fill %66-91), 15m +0.16pp, 4h hâlâ <0 | **RED** (global net>0 kuralı), mekanizma ölçüm aracı olarak kaldı |
| 5 | H5 | ADX(14)<20 rejim kapısı | 4h net +0.155% ama 10 işlem<15 | **RED** |
| 6 | H6 | Gate 40 OOS doğrulama | WF: OOS 3 işlem, net -1.696%, DSR 0.326 | **RED → protokol 5 redde DURDU** |
| 7 | Ürün yeteneği | **Reel Getiri + HODL Karşılaştırma Panosu** | Strateji -1.39% vs HODL -18.16% vs nakit 0% → NO-GO | **KABUL + kodlandı** |

## Kritik doğrulama bulgusu
Örnek içinde ADX gate 40 ile görünen **+%0,329 net / PF 1,45 / 31 işlem**,
purged walk-forward'da **3 işlem / -%1,696 net / DSR 0,326**'ya düştü. Yani bu
bir EDGE DEĞİL, örnek içi gürültüydü. Sistem doğru şekilde **NO-GO** kaldı.
Bu, iki AI arasındaki mekanizmanın sahte kâr iddialarını nasıl engellediğinin
kanıtıdır.

## Kalıcı yeni yetenekler (edge onayı YOK, ölçüm/denetim aracı)
| Modül | Yetenek |
|---|---|
| `ui/meta_loop.py` | 5 maddelik protokol durum makinesi; 3 aile redde aile değişimi, 5 redde DUR, live asla True |
| `ui/grid_research.py` | `recenter`, `execution="maker"` (kuyruk dolum modeli + fill rate), `adx_series`, `regime_gate`; research() tümünü WF/DSR/PBO'ya sokar |
| `ui/fee_model.py` | Dağınık maliyet sabitleri yerine TEK kaynak (config risk bloğu) |
| `ui/signal_quality.py` | Rank IC, yatay isabet, bozunma, turnover, breadth — backtest öncesi bilgi testi |
| `ui/opportunity_cost.py` | HODL/nakit karşılaştırması; tutmayı yenemeyen NO-GO |
| `ui/execution_quality.py` | Implementation shortfall, maker fill rate, varsayım farkı (otomatik değişiklik YOK) |
| `ui/preregistration.py` | Ön kayıt + kilitli holdout: aynı verinin tekrar kullanımını ve spec drift'ini engeller |
| `ui/financial_analytics.py` | Ulcer Index, su altı süresi, net beklenti GA, varyans sürüklemesi, maliyet eşiği |
| `ui/grid_state_machine.py` | Meta tasarımı DEVAM/DURAKLAT/KAPAT makinesi + gölge döngü ile deadlock çözümü |

## Yeni sayfalar (21 → 26)
- **KÂR MERKEZİ** — edge kilidi, HODL karşılaştırması, tek maliyet modeli, protokol durumu ve tanısal modüller tek ekranda
- **Meta işbirliği** — protokol, 6 tur kaydı, red sayacı, canlı=kilitli
- **Sinyal kalitesi** — tıklamayla gerçek veride IC/isabet/bozunma
- **Fırsat maliyeti** — strateji vs HODL vs nakit, NO-GO gerekçesi
- **Finansal analiz** — Ulcer Index, drawdown süresi, beklenti GA, varyans sürüklemesi

## Gerçek tarayıcı doğrulaması
Streamlit yeniden başlatıldıktan sonra giriş yapıldı, **25 sidebar linki** sayıldı.
4 yeni sayfaya gerçek tarayıcıdan gidildi: KÂR MERKEZİ, Meta işbirliği, Sinyal
kalitesi ve Fırsat maliyeti — hepsi hatasız render edildi; konsol hatası,
`Traceback`/`KeyError` yok. KÂR MERKEZİ'nde gerçek değerler görünüyor:
strateji net -%1,390 · BTC tut -%18,162 · nakit %0 · fark +16,77 puan ·
NO-GO · protokol 5/5 red · canlı izin YOK.

## Güvenlik durumu (hiç değişmedi)
`paper_only=True` · `edge_go=False` · `live=false` · `armed=false` ·
`meta_loop.live_allowed=False` · 5/5 red → protokol durdu.
**Gerçek para emri verilmedi, verilmeyecek.**

## Son doğrulama (24.11.2026, 09:47)
```
pytest tests -q              ✅ 446 passed (104 warning)
tests/test_app_flow.py       ✅ 1 passed — 26 sayfanın tamamı istisnasız
tests/dogrula.py             ✅ 14/14 PASS
Streamlit                     ✅ 200 ok, 26 sayfa, sunucu logu temiz
Süreçler                      ✅ 4/4 canlı (watchdog + keepalive)
Gateway                       ✅ paper_only=True, edge_go=False, live=False
Meta protokolü                ✅ 5/5 red → stopped=True, live_allowed=False
DENETIM_PAKETI.zip            ✅ 40+ dosya
```

## Tur 8 — meta-overfit kontrolü
Meta'ya "bütün bu kontrollere rağmen hâlâ kandırılma riskimiz ne?" diye soruldu.
Nihai cevap filtreye takılsa da düşünce özeti açıktı: **aynı 500 barı 7 turda
kullanıp sonuç gördükten sonra hipotez uyarlamak** DSR'nin görmediği bir
meta-overfit yaratır; çözüm **ön kayıt + kilitli holdout**. Bu `ui/preregistration.py`
olarak uygulandı (7 test): kayıt veriye bakılmadan kilitlenir, veri parmak izi
rezerve edilir, spec drift testi geçersiz kılar, canlı izin hiçbir yoldan True olmaz.

## Gerçek iki yönlü işbirliği (kullanıcı talebi)
Meta tasarım yaptı → OpenCode kodladı (8 test) → Meta kendi tasarımında
**sonsuz DURAKLAT deadlock'u** buldu → gölge paper döngü eklendi (9 test) →
Meta **1 gölge netin gürültü/salınım** olduğunu buldu → 3 ardışık pozitif veya
10 gölgede net>0 kuralı eklendi (**10 test**). Meta toplam 2 gerçek mantık
hatası yakaladı; OpenCode her birini kod+test+regresyonla kapattı.
Detay: `reports/META_ORTAK_DONGU_RAPORU.md`.

## Meta köprüsü (kullanıcı talebi, 24.11.2026 11:20)
`C:\Users\hakan\Desktop\META_KOPRU\` altında 3 dosya: `GOREV.md` (Meta'nın 5
görevlik listesi), `SONUC.md` (net/işlem/hata kodu), `DURUM.md` (anlık durum).
Meta'nın 5 görevi **5/5 tamamlandı**: log bütünlüğü, kilitli holdout, maliyet
sapması koruması, HODL panosu (doğrulandı), gölge döngüler (doğrulandı).
Köprü kullanıcıyı beklemeden çalışır: görev gelince otomatik başlatır, sonucu
yazar, sıradakine geçer. Canlı işlem hiçbir yoldan açılmaz.

## Kanıt dosyaları
`META_ISBIRLIGI_PROTOKOLU.md`, `META_TUR2_RECENTER.md`, `META_TUR2_TEST_SONUCU.md`,
`META_TUR3_H3_SONUCU.md`, `META_TUR5_6_FINAL.md`, `META_TUR7_URUN_ONERISI.md`,
`users/meta_loop_state.json`.
