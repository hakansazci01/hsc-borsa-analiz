# YETENEK ENVANTERİ VE BOŞLUK KAYDI

Tarih: 14.12.2026 · Kaynak: 3Commas, Bitsgap, Freqtrade, Hummingbot (13.12.2026
ürün sayfaları/dokümanları) + kendi kod envanterimiz.
**Emir kapısı NO-GO; bu belge onu değiştirmez.**

İşaretler: ✅ var · 🟡 kısmi · ❌ yok · 🔒 hesap/anahtar/sertifika/cihaz gerekir ·
🚫 bilinçli kapsam dışı

## A. İşlem ve stratejiler
| Yetenek | Bizde | Onlarda |
|---|---|---|
| Spot manuel işlem | ✅ | ✅ |
| DCA | ✅ | ✅ |
| Grid | ✅ | ✅ |
| Sinyal / TradingView webhook | ✅ | ✅ |
| Ortalamaya dönüş (RSI2, Bollinger) | ✅ | 🟡 |
| Trend takip (Donchian) | ✅ | ✅ |
| Piyasa yapıcılığı | 🟡 paper simülasyon | ✅ Hummingbot |
| Arbitraj | 🟡 tarama modülü | ✅ 3Commas |
| Futures / kaldıraç | 🚫 | ✅ |
| Opsiyonlar | 🚫 | 🟡 |
| Copy trading | ❌ | ✅ |
| Kısmi TP / trailing / başabaş | ✅ | ✅ |
| Post-only / reduce-only / chase | ✅ modül | ✅ |
| OCO / bracket emir | 🟡 koruyucu plan | ✅ |
| Portföy rotasyonu | ✅ | 🟡 |
| Çoklu varlık (BIST + kripto) | ✅ | 🟡 |
| Forex/emtia | 🟡 salt okunur global | ✅ |

## B. Veri ve analiz
| Yetenek | Bizde | Onlarda |
|---|---|---|
| Gerçek zamanlı fiyat | ✅ | ✅ |
| Çoklu zaman dilimi mum | ✅ | ✅ |
| Emir defteri | ✅ | ✅ |
| Ekonomik takvim | ✅ | 🟡 |
| KAP / haber | ✅ | 🟡 |
| On-chain veri | ❌ | 🟡 |
| Duyarlılık (sentiment) skoru | 🟡 haber sözlüğü | ✅ |
| AI asistanı | 🟡 sağlayıcılar hazır (Gemini/Ollama/OpenCode), anahtar gerek | ✅ |
| Grafik / görselleştirme | ✅ panel + mobil | ✅ |
| Gösterge seti | ✅ RSI/MACD/BB/Stoch/OBV/VWAP | ✅ |
| Tarayıcı (screener) | ✅ BIST | ✅ |
| Alarmlar | ✅ Telegram/ntfy/e-posta | ✅ |

## C. Yürütme ve hesaplar
| Yetenek | Bizde | Onlarda |
|---|---|---|
| API anahtar kasası | ✅ DPAPI | ✅ |
| Çok borsa CANLI yönlendirme | 🔒 tek borsa (Binance TR) | ✅ 10–400 |
| Paper trading | ✅ varsayılan | ✅ |
| Emir tipleri | ✅ | ✅ |
| Borsa mutabakatı | ✅ | 🟡 |
| Vergi/lot raporu | ✅ | ❌ |
| Para çekme | 🚫 (bilinçli) | 🚫 genelde |
| Alt hesaplar | ❌ | ✅ |

## D. Risk
| Yetenek | Bizde | Onlarda |
|---|---|---|
| Pozisyon boyutlandırma | ✅ | ✅ |
| Stop-loss / take-profit | ✅ | ✅ |
| Günlük zarar limiti | ✅ | ✅ |
| Drawdown freni | ✅ | 🟡 |
| Korelasyon sınırı | ✅ | 🟡 |
| Maruziyet tavanı / portföy ısısı | 🟡 | ✅ |
| Kill-switch / HALT | ✅ | 🟡 |
| VaR / CVaR | ✅ | ❌ |
| Stres testi | ✅ | 🟡 |
| Tasfiye fiyatı | 🚫 (futures yok) | ✅ |

## E. Kanıt ve istatistik (en güçlü olduğumuz eksen)
| Yetenek | Bizde | Onlarda |
|---|---|---|
| Backtest | ✅ | ✅ |
| Walk-forward | ✅ | 🟡 |
| Purged CV / CPCV | ✅ | ❌ |
| DSR / PBO | ✅ | ❌ |
| Monte Carlo | ✅ | 🟡 |
| HAC standart hata | ✅ | ❌ |
| Hyperopt + overfit koruması | ✅ | ✅ Freqtrade |
| Ön-kayıt / holdout kilitleme | ✅ | ❌ |
| Strateji karnesi + otomatik fren | ✅ | ❌ |
| Kâr atıf analizi | ✅ | ❌ |
| HODL benchmark | ✅ | 🟡 |
| Paper forward test | ✅ | 🟡 |

## F. Ürün ve deneyim
| Yetenek | Bizde | Onlarda |
|---|---|---|
| Web panel | ✅ 48 sayfa | ✅ |
| Android uygulaması | ✅ imzalı APK/AAB | ✅ |
| iOS uygulaması | ❌ (macOS derleyicisi gerekir) | ✅ |
| Masaüstü HUD | ✅ | ❌ |
| 4 dil + RTL | ✅ | ✅ |
| Karanlık/aydınlık tema | 🟡 | ✅ |
| Onboarding | 🟡 | ✅ |
| Yasal onay + sayfalar | ✅ | ✅ |
| Yardım / tooltip | ✅ | ✅ |
| Dokümantasyon | 🟡 TR ağırlıklı, EN hızlı başlangıç | ✅ |
| Misafir modu | ✅ | 🟡 |
| Yönetim paneli | ✅ | ✅ |
| Yedekleme/geri yükleme | ✅ | 🟡 |
| Uygulama içi güncelleme | ✅ APK | ✅ |

## G. Dağıtım ve işletim
| Yetenek | Bizde | Onlarda |
|---|---|---|
| İmzalı APK | ✅ | ✅ |
| AAB | ✅ | ✅ |
| GitHub Release | ✅ | 🟡 |
| Play Store | 🔒 hesap gerek | ✅ |
| iOS App Store | ❌ | ✅ |
| Windows EXE | ✅ | 🟡 |
| EXE kod imzası | 🔒 sertifika gerek | 🟡 |
| Otomatik güncelleme | ✅ APK içi | ✅ |
| 7/24 bulut | 🔒 (ertelendi) | ✅ |
| Tüneller/HTTPS | ✅ Cloudflare | ✅ |
| İzleme (monitoring) | 🟡 | ✅ |
| CI/CD | ✅ GitHub Actions | ✅ |
| Docker dağıtımı | ❌ | ✅ |

## H. Sosyal ve topluluk
| Yetenek | Bizde | Onlarda |
|---|---|---|
| Copy trading | ❌ | ✅ |
| Sinyal marketi | ❌ | ✅ |
| Liderlik tablosu | ❌ | ✅ |
| Topluluk / forum | ❌ | ✅ |
| Akademi / eğitim | ❌ | ✅ |
| Referans programı | ❌ | ✅ |

## I. Ticari
| Yetenek | Bizde | Onlarda |
|---|---|---|
| Abonelik / ödeme | ❌ | ✅ |
| Destek kanalı | 🟡 | ✅ |
| Telemetri/analitik | 🚫 (gizlilik) | ✅ |

---

# ÖNCELİKLİ OTONOM BOŞLUK LİSTESİ

Bir sonraki turlarda sırayla kapatılacak (dış hesap gerektirmeyenler):
1. Maruziyet tavanı + portföy ısısı modülü (risk).
2. OCO / bracket emir planı (yürütme).
3. Sentiment skoru (haber sözlüğü genişletme).
4. Copy trading (paper) ve sinyal feed'i (sosyal).
5. Karanlık/aydınlık tema + onboarding iyileştirmesi (UX).
6. Docker dağıtımı (ops).
7. Mobil ARB taşıması (G23, devam ediyor).
8. EN dokümantasyon genişletmesi.

Dış hesap/anahtar gerektirenler (senin yapman gerekenler):
- Play Store hesabı (APK/AAB hazır)
- 7/24 bulut (billing doğrulaması)
- Çok borsa canlı API anahtarları
- EXE kod imzası (SignPath başvurusu)
- iOS derlemesi (macOS + Apple hesabı)

---

# SON TARAMA (14.12.2026) — dosya sisteminden doğrulandı

| Yetenek | Kodda | Durum |
|---|---|---|
| Maruziyet tavanı / portföy ısısı | `ui/maruziyet.py` | ✅ motora bağlı |
| Hyperopt (overfit korumalı) | `ui/hyperopt.py` | ✅ Laboratuvar'da |
| Çok borsa fiyat adapteri | `ui/borsa_adapter.py` | ✅ OKX çapraz doğrulamada |
| Locale biçimlendirme | `ui/locale_format.py` | ✅ modül + testler |
| RTL panel | `ui/rtl.py` | ✅ Arapça |
| Ülke bazlı vergi + saat | `ui/ulke_vergi.py` | ✅ `/tax/lots?ulke=` |
| Yasal onay + HTML sayfalar | `ui/legal_consent.py`, `ui/yasal_sayfa.py` | ✅ |
| Kâr atfı | `ui/kar_atifi.py` | ✅ Kâr Merkezi'nde |
| Piyasa yapıcı | `ui/market_maker.py` | ✅ 6'lı karşılaştırmada |
| AI sağlayıcıları | `ui/inference_client.py` | ✅ Gemini/Ollama/OpenCode |
| Bollinger stratejisi | `ui/strategy_comparison.py` | ✅ |
| Onboarding (mobil) | `app/lib/core/onboarding.dart` | ✅ |
| Tema yönetimi | `ThemePrefs` + `.streamlit/config.toml` | ✅ |
| Docker | `backend/Dockerfile`, `Dockerfile.streamlit`, `docker-compose.yml` | ✅ |
| Copy trading | `ui/copy_trading.py` + `/copy/paper` | ✅ |
| Sinyal marketi | `ui/sinyal_market.py` + `/signal/*` uçları | ✅ |
| Sentiment skoru | `ui/duygu_analizi.py` (agent haber hattına bağlı) | ✅ |
| OCO / bracket emir | `ui/oco_emir.py` (`/orders/open` denetimi) | ✅ |
| Tetikleyiciler (koşul → eylem) | `ui/tetikleyici.py` + `/triggers` uçları; otonom döngüde duraklatma | ✅ |
| Akademi (eğitim) | `docs/AKADEMI.md` (8 ders) | ✅ (doküman) |
| Topluluk / sohbet | canlı topluluk platformu gerekir | 🔒 |
| iOS uygulaması | `app/ios` yok | 🔒 macOS gerekir |

Ölçüm: **48 panel sayfası · 427 test dosyası · tam paket 2352 passed, 0 failed.**

Karar: araştırma fazı bitti. Kalan ❌ satırları sıradaki otonom geliştirme turlarında,
her biri gerçek bir akışa bağlanarak eklenecek; dış hesap gerektirenler kullanıcıdadır.

> Not (son güncelleme): Copy trading, sinyal marketi, sentiment, OCO, tema ve Docker
> sonradan tamamlandı; yukarıdaki tablo güncel durumu yansıtır. Kalan tek ❌ iOS'tur
> (macOS derleyicisi gerekir).

