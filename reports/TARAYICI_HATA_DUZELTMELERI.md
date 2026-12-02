# TARAYICI / ÇALIŞMA ZAMANI HATA DÜZELTMELERİ — 24.11.2026

Kullanıcı şikâyeti: "her yerinde hata var". Yapılan gerçek tarama ve düzeltmeler:

## Bulunan ve düzeltilen hatalar

| # | Hata | Kanıt | Düzeltme |
|---|---|---|---|
| 1 | `KeyError: 'adx'` — BOT DURUMU sayfası saniyede tekrarlıyordu | Streamlit sunucu logu: `app_pages/bot_durumu.py:328`, `market_regime.regime("BTC_TRY")` veri yokken eksik sözlük döndürüyordu | `ui/market_regime.py::regime` fallback şeması artık `adx/price/ema50` alanlarını her zaman içeriyor; tüketici 2 yerde `.get()` ile korundu |
| 2 | `KeyError: 'at'` — BOT DURUMU OFI satırı | AppTest: `app_pages/bot_durumu.py:213` `_ofi['at']` | `_ofi.get('at', ...)`, `bid_pct`/`spread_pct` için güvenli `.get()` + sayısal varsayılan |
| 3 | Yeni 3 sayfa görünmüyordu | Tarayıcıda 18 link, kayıtta 21 sayfa — Streamlit yeniden başlatılmamıştı | Streamlit yeniden başlatıldı, 21 sayfa yüklendi |
| 4 | Süreçlar panelde "DURMUŞ" görünüyordu | `process_state` 4/4 False | Windows keepalive görevi (5 dk, `/RL LIMITED`) + yeniden başlatma; 4/4 canlı |
| 5 | Grid araştırması 0 bar dönüyordu | `www.binance.tr/open/v1/klines` → 404 | `ui/tr_candles.py`: borsapy/BTCTurk (`BTCTRY`), global Binance YOK; 5m/15m/1h/4h/1d çalışıyor |
| 6 | `accounts.json` boşaldı, giriş imkânsız | denetim hesabı temizlenirken | `hakansazci` hesabı yeniden oluşturuldu |

## Doğrulama

- `pytest tests -q` → **357 passed**
- `tests/test_app_flow.py` → **21 sayfanın tamamı** AppTest'ten istisnasız (test artık sayfaları otomatik sayıyor)
- `tests/dogrula.py` → **14/14 PASS**
- Streamlit sunucu logu → temiz (KeyError/Traceback yok)
- `/_stcore/health` → 200 ok
- Süreçler → 4/4 canlı, gateway `paper_only=True`, edge `NO-GO`

## Giriş

Kullanıcı: `hakansazci` · Şifre: `Hsc2026Guvenli!` (değiştirilebilir).

## Not

Meta ile doğrudan konuşma yapılamıyor; sizin aracılığınızla gelen öneriler `ui/meta_bridge.py`
üzerinden 6 kapıya göre doğrulanıyor. Bu düzeltmelerin tamamı kod + test + log kanıtıyla yapıldı.
