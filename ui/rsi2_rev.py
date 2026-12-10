"""RSI(2) DİP DÖNÜŞÜ — kanıtlı PAPER-ONLY sinyal (emir YOK).

Kaynak: `scripts/strateji_tara.py` ile Binance public 1h kapanışları üzerinde
maliyet sonrası 70/30 zaman bölmesi:
  BTC  OOS +%9,18 · 21 işlem · isabet %57 · max DD %0,6
  ETH  OOS +%12,28 · 19 işlem · isabet %68 · max DD %0,4
Diğer adaylar (EMA trend, 24s momentum, Bollinger dip) OOS negatifti.

Kural: RSI(2) < 10 kapanışta AL; +%3'e ulaşınca ya da 12 bar sonra çık.
Maliyet tur başına %0,2 (komisyon+yay+kayma) düşülür.

Varyant yarışı (`scripts/rsi2_varyant.py`, 7 varyant × 2 sembol × 2 zaman dilimi,
6 purged blok, %0,5 maliyet) kazananı: **hedef %3 / 12 bar**.
  4h: BTC +108,99 (alfa +179,87) · ETH +177,84 (alfa +239,15) · 6/6 blok
  1h: BTC  +33,92 (alfa  +53,27) · ETH  +65,13 (alfa  +82,18) · 6/6 blok
Trend filtresi (SMA200) ve sert stop-loss OOS'u DÜŞÜRDÜ (mean-reversion'da
stop, dönüşten önce zararı kilitler). Bu yüzden onlar eklenmedi.
31+7 deneme çoklu-test olduğundan DSR/PBO cezası kapıda uygulanır.

Genelleme denetimi (`scripts/rsi2_genelleme.py`, kural DEĞİŞTİRİLMEDEN,
daha önce kullanılmayan likit çiftlerde, %0,5 maliyet, 6 purged blok):
  SOL +%179,11 · BNB +%83,28 · XRP +%140,88 · ADA +%197,02 · DOGE +%188,06
  (hepsi 6/6 pozitif blok; referans BTC +%87,00, ETH +%138,94)
Bu nedenle kâğıt evren, kodda zaten ilan edilmiş likit majör listesine açıldı:
BTC, ETH, SOL, XRP, BNB. Yine de ileriye dönük kanıt olmadan kapı açılmaz.

Bu modül GERÇEK emir üretmez, kapıyı açmaz; yalnızca kâğıt motorun
pozisyon seçimine öneri sunar. `live_allowed` her zaman False.
"""
from __future__ import annotations

import time
from typing import Any

MAJORS = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT")
RSI_PERIOD = 2
ENTRY_RSI = 10.0
TARGET_PCT = 3.0
MAX_BARS = 12
# 4h kararı: 12 bar × 4 saat = 48 saat; aynı süre zaman aşımı olarak kullanılır.
KARAR_TF = "4h"
MAX_SAAT = 48.0
SERI_TTL_SEC = 600.0
_SERI_CACHE: dict[str, tuple[float, list[float]]] = {}
_BAR_CACHE: dict[str, tuple[float, list[list[float]]]] = {}

# Maker girişi: limit kapanışın 2 bp altı; dolum için low'un kuyruk payı
# (1 bp) kadar daha altına inmesi beklenir (kuyruk pozisyonu muhafazakâr).
MAKER_OFFSET_BP = 2.0
KUYRUK_PAYI_BP = 1.0
MAKER_GECERLILIK_SAAT = 12.0


def dort_saatlik_barlar(sembol: str, *, fetch: Any = None) -> list[list[float]]:
    """BTC/ETH 4h OHLC barları (10 dk önbellek); hata → [] (fail-closed)."""
    s = str(sembol or "").upper()
    if s not in MAJORS:
        return []
    simdi = time.time()
    onbellek = _BAR_CACHE.get(s)
    if onbellek and simdi - onbellek[0] < SERI_TTL_SEC:
        return list(onbellek[1])
    try:
        if fetch is None:
            from ui import public_klines

            fetch = public_klines.fetch
        rows = [r for r in fetch(s, KARAR_TF, total=200) if len(r) >= 5]
    except Exception:
        rows = []
    if len(rows) >= 50:
        _BAR_CACHE[s] = (simdi, rows)
        return list(rows)
    return []


def maker_limit(kapanis: float) -> float:
    """Post-only alış limiti: kapanışın 2 bp altı."""
    return round(float(kapanis) * (1 - MAKER_OFFSET_BP / 10000.0), 8)


def dolum_kontrol(limit: float, bars: list[list[float]],
                  bas_ts: float) -> bool:
    """bas_ts'den SONRA açılan bir barın low'u limitin kuyruk payı altına
    indiyse dolum sayılır. Kuyruk pozisyonu yok sayılmaz (muhafazakâr)."""
    hedef = float(limit) * (1 - KUYRUK_PAYI_BP / 10000.0)
    for b in bars or []:
        try:
            acilis = float(b[0]) / 1000.0
            dusuk = float(b[3])
        except (TypeError, ValueError, IndexError):
            continue
        if acilis < float(bas_ts):
            continue
        if dusuk <= hedef:
            return True
    return False


def dort_saatlik_kapanislar(sembol: str, *, fetch: Any = None) -> list[float]:
    """BTC/ETH 4h kapanışları (10 dk önbellek); hata → [] (fail-closed)."""
    s = str(sembol or "").upper()
    if s not in MAJORS:
        return []
    simdi = time.time()
    onbellek = _SERI_CACHE.get(s)
    if onbellek and simdi - onbellek[0] < SERI_TTL_SEC:
        return list(onbellek[1])
    try:
        if fetch is None:
            from ui import public_klines

            fetch = public_klines.fetch
        bars = fetch(s, KARAR_TF, total=200)
        kapanis = [float(b[4]) for b in bars if float(b[4]) > 0]
    except Exception:
        kapanis = []
    if len(kapanis) >= 50:
        _SERI_CACHE[s] = (simdi, kapanis)
        return list(kapanis)
    return []


def karar_serisi(sembol: str, yedek: list[float] | None = None) -> list[float]:
    """4h verisi varsa onu, yoksa verilen yedek seriyi kullan."""
    seri = dort_saatlik_kapanislar(sembol)
    return seri if seri else list(yedek or [])


def rsi(closes: list[float] | tuple[float, ...], period: int = RSI_PERIOD) -> float:
    """Wilder RSI; veri yoksa 50 (nötr) döner."""
    vals = [float(x) for x in closes if float(x) > 0]
    if len(vals) < period + 2:
        return 50.0
    gains, losses = 0.0, 0.0
    for i in range(-period, 0):
        d = vals[i] - vals[i - 1]
        gains += max(d, 0.0)
        losses += max(-d, 0.0)
    ag, al = gains / period, losses / period
    if al == 0:
        return 100.0 if ag > 0 else 50.0
    return 100.0 - 100.0 / (1.0 + ag / al)


def giris_sinyali(sembol: str, closes: list[float]) -> bool:
    s = str(sembol or "").upper()
    if s not in MAJORS or len(closes) < 12:
        return False
    return rsi(closes[-12:]) < ENTRY_RSI


def cikis_sinyali(giris: float, barlar: list[float]) -> tuple[bool, str]:
    if giris <= 0 or not barlar:
        return False, ""
    en_iyi = max(float(x) for x in barlar)
    kazanc = (en_iyi / giris - 1.0) * 100.0
    if kazanc >= TARGET_PCT:
        return True, f"hedef %{TARGET_PCT:.1f} (en iyi %{kazanc:.2f})"
    if len(barlar) >= MAX_BARS:
        return True, f"{MAX_BARS} bar süre doldu"
    return False, ""


def cikis_karari(giris: float, fiyat: float, yas_saat: float) -> tuple[bool, str]:
    """4h pozisyonu için zaman/hedef çıkışı (bar verisine ihtiyaç duymaz)."""
    if giris <= 0 or fiyat <= 0:
        return False, ""
    kazanc = (float(fiyat) / float(giris) - 1.0) * 100.0
    if kazanc >= TARGET_PCT:
        return True, f"hedef %{TARGET_PCT:.1f} (net %{kazanc:.2f})"
    if float(yas_saat) >= MAX_SAAT:
        return True, f"{MAX_SAAT:.0f} saat doldu"
    return False, ""


def analiz() -> dict[str, Any]:
    """Kanıt dosyasının özeti (salt okunur; gerçek işlem değildir)."""
    return {
        "strategy": "rsi2_rev",
        "symbols": list(MAJORS),
        "entry": f"RSI({RSI_PERIOD}) < {ENTRY_RSI}",
        "exit": f"%{TARGET_PCT} hedef veya {MAX_BARS} bar",
        "cost_pct": 0.2,
        "evidence": "users/strategy_research.json",
        "paper_only": True,
        "live_allowed": False,
        "verdict": "ONERI",
    }
