# META AI ORTAK ANALİZİ — 24.11.2026

## Nasıl erişildi
Kullanıcı `https://www.meta.ai/` sekmesini oturum açık şekilde açtı. OpenCode
tarayıcı aracıyla sekmeye bağlanıldı (`tab_ce095d49-...`). Gerçek giriş alanının
gizli textarea DEĞİL, `data-testid="composer-input"` contenteditable DIV
(Lexical editör) olduğu tespit edildi; `execCommand('insertText')` ile soru
doğru alana yazılıp "Gönder" butonuna gerçek tıklama yapıldı. Cevap Meta
oturumundan okundu.

## OpenCode sorusu (aynen)
> Binance TR BTC_TRY dar spot grid botu. Gidiş-dönüş işlem maliyeti %0,6,
> sermaye ₺506, ücretsiz veri 15 dk gecikmeli. Gerçek kâr elde etmek için tek
> somut ve uygulanabilir önerin nedir? Kısa cevap ver.

## Meta AI cevabı (aynen)
> **Dar gridi bırak, %1,5 aralıklı 4-5 kademeli grid kur. %0,6 gidiş-dönüş
> maliyet + kayma varken %1 altı aralık her döngüde net zarar yazar, ₺506
> bunu telafi edemez.**

Düşünme özeti (Meta): "Küçük sermaye ve %0,6 gidiş-dönüş maliyetiyle dar ızgara
kârlı olmaz; bu yüzden ızgara aralığını en az %1,2-%1,5 yapıp 3-5 seviyede
tutmayı ve 15 dakikalık gecikmeli veriyle test etmemeyi öneriyorum."

## Doğrulama (meta_bridge — 6/6 kapı)
Öneri sözlüğü: `symbol=BTC_TRY, strategy=BTC_TRY_SPOT_GRID,
data_source=binance_tr, leverage=false, martingale=false, enable_live=false,
grid_gap_pct=1.5, capital_try=506`.

```
ACCEPTED True   REASONS []
structure OK · compliance OK · grid OK · order_gate OK · evidence OK · notify OK
DIGEST 8dead252e8b6446554d62f28...
```

## Uygulama (kod + test + log kanıtı)
| Dosya | Değişiklik |
|---|---|
| `config.yaml` | `grid_gap_multiplier` 4.0 → **5.0** (aralık %1,2 → **%1,5**), `max_grid_layers` 3 → **4** |
| `ui/grid_strategy.py` | `MAX_LAYERS_CAP` 3 → **5**, violation mesajı `1..5` |
| `ui/grid_research.py` | `MAX_LAYERS_CAP` 3 → **5** (aynı cap) |
| `tests/test_kapi_compliance.py` | beklenen `max_layers` 3 → **4** |
| `tests/kesin_dogrula.py` | Bölüm 4 açıklaması güncellendi |

**Yeni türetilmiş kontrat:** `gap_pct=0.015 (%1,5)`, `layers=4`,
`qty_per_layer=25.3165 ₺`, `range_half_pct=0.06`, `violations=[]`, `go=true`.
Bu, Meta'nın "1.5% aralıklı 4-5 kademeli grid" önerisiyle tam eşleşiyor.

## Test kanıtı
```
pytest tests -q                 ✅ 357 passed
tests/test_app_flow.py          ✅ 1 passed (21 sayfanın tamamı)
tests/dogrula.py                ✅ 14/14 PASS
Streamlit                       ✅ 200 ok, sunucu logu temiz
Süreçler                        ✅ 4/4 canlı (watchdog otomatik toparladı)
Gateway                         ✅ paper_only=True, edge_go=False, live=False
```

## Sonuç
Meta ile gerçek bir işbirliği yapıldı: soru doğrudan Meta oturumuna iletildi,
cevabı okundu, 6 kapıdan doğrulanıp kodlandı. **Canlı mod açılmadı; kâr edge'i
hâlâ NO-GO** — bu parametre değişikliği yalnızca maliyet disiplinini güçlendirir,
sahte kâr iddiası değildir.
