# P0-23 — PAPER MOTORU (envanter + bağlantı)

Repo: `C:\Users\hakan\OneDrive\Desktop\al sat boto`, dal `p0-edge-gate`, commit YOK.
Taban: 483 passed / 1 skipped (P0-22 sonrası).

## 1) Eski durum (dosya:satır)

| Ne | Nerede | Sürece bağlı mı |
|----|--------|-----------------|
| Paper emir oluşturma | `ui/paper.py:54` `open_position` (panel formu: `app_pages/bot.py:600`, `app_pages/canli.py:279`, `app_pages/terminal.py:116`, `app_pages/ajans.py:104`, `app_pages/akilli_panel.py:317`, `app_pages/anlik.py:247`, `app_pages/hesabim.py:163`) | ✅ Streamlit süreci |
| Eşleşme (dolum) | `ui/paper.py:119-127` — pozisyon verilen fiyattan doğrudan listeye eklenir | ✅ |
| Pozisyon saklama | `ui/paper.py:22-28` → `users/<ad>/portfolio.json` (`auth.portfolio_path`) | dosya panel süreci yazar |
| Kasa / equity | YOK. `borsa_bot/portfolio.py:25-33` yalnız bellekte (`Portfolio.cash/equity`), kalıcı değil; backend `backend/app/services/portfolio.py:41` ayrı `PortfolioManager` (DB, farklı kullanıcı modeli) | ✅ panel belleği |
| Kapatma | `ui/paper.py:148` `close_position` → kayıt + `portfolio.json` | ✅ |
| Değerleme | `ui/paper.py:182` `evaluate` (canlı fiyat) | ✅ panel |

Sonuç: panel kapalıyken dolum/kasa güncellemesi yok; iki ayrı "portföy" modeli
(panel JSON, backend DB) birbirinden habersiz.

## 2) Yeni motor (`backend/app/services/paper_engine.py`)

| Öğe | Kanıt |
|-----|-------|
| Durum kökü / dosya | `:31` `STATE_DIR` (`users/<ad>/paper_engine.json`), `:32` `DOSYA_ADI` |
| Dolum defteri sınırı | `:34` `MAKS_DOLUM = 500` |
| Kilit (süreç içi + dosya) | `:76` `_kilit` — `threading.Lock` + `O_CREAT\|O_EXCL` kilit dosyası, 5 sn bekleme, 10 sn bayat |
| Guard | `:142` `_guard` — kill-switch/HALT + `order_gate.trip_reason()` |
| Niyet anahtarı | `:159` `_niyet` → `ui.emir_defteri.niyet_anahtari` + `zaman_bucket` (P0-16 yaklaşımı) |
| Equity / kasa | `:168` `ozet(username, prices)` |
| Yürütme | `:189` `calistir(...)`: kilit → tekrar kontrolü → guard → bakiye/pozisyon → dolum → yazım |
| Panel köprüsü | `:289` `portfoy`, `:294` `portfoy_kaydet`, `:303` `kapat`, `:329` `status` |
| Eski defter devri | `:105` `_eski_pozisyonlar`, `:120` `_oku` — ilk açılışta `portfolio.json` pozisyonları devralınır, kasa maliyet kadar azalır |

Ret kodları: `gecersiz_yon`, `gecersiz_sembol`, `qty_gecersiz`, `price_gecersiz`,
`guard_reddi`, `yetersiz_bakiye`, `pozisyon_yok`, `pozisyon_yetersiz`, `tekrar`.

Komisyon alınmaz (panel davranışı korunur). Başlangıç kasası `config.yaml`
`risk.initial_capital` (100000).

## 3) Panel bağlantısı (`ui/paper.py`)

| Eski çağrı | Yeni |
|-----------|------|
| `load_positions` (`:22`) | `:44` → `paper_engine.portfoy` |
| `save_positions` (`:27`) | `:49` → `paper_engine.portfoy_kaydet` |
| `open_position` gövdesi (`:119-127`) | `:131` `paper_engine.calistir(...)`; ret `ValueError` ile aynı kullanıcı mesajına çevrilir |
| `close_position` (`:148`) | `:157` `paper_engine.kapat(...)`; K/Z, geçmiş ve performans kaydı aynı |
| `evaluate` (`:182`) | değişmedi (aynı `load_positions`/`save_positions`) |

`_motor()` (`:22`) backend'i `sys.path`e ekler; panel import sırası değişmez.

Mesajlar korunur: yetersiz bakiye → `ValueError("Yetersiz bakiye: ...")`,
guard → `ValueError("Paper emir engellendi: ...")`. Seans/kill/izin kontrolleri
`open_position` içinde aynen kaldı (`ui/paper.py:69-129`).

## 4) Test
`tests/test_p0_23_paper_motoru.py` (15 test): normal dolum, satış, yetersiz bakiye,
pozisyon aşımı, guard reddi, idempotent tekrar, deterministik niyet, yeniden
başlatma kalıcılığı, eşzamanlı çift çağrı, equity, dolum sınırı, panel köprüsü,
eski defter devri, `status`.

## 5) Açık maddeler
1. Komisyon yok (davranış korunması için). Komisyon eklenecekse ayrı iş.
2. `backend/app/services/portfolio.py:41` `PortfolioManager` (DB) hâlâ ayrı model;
   panel/mobil onu okumuyor. Birleştirme ayrı iş.
3. Mobil/panel için hazır `paper_engine.status()`; FastAPI rotası bu turda açılmadı.
4. `Portfolio` (`borsa_bot/portfolio.py`) hâlâ bellekte; P0-19 hattı onu kullanıyor,
   paper motoruyla birleştirilmedi.
