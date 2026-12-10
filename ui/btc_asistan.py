"""BTC AKILLI ASİSTAN — BTC_TRY için yalnızca DANIŞMANLIK (emir YOK).

Kaynaklar (mevcut bileşenler, yeni veri yolu icat edilmez):
- Sinyal: ``ui.binance_tr_bot.quick_signal`` (15 dk mumlar, EMA9/20 + RSI7)
- Maliyet: ``ui.pazar_korumasi.maliyet_pct`` (gidiş-dönüş %)
- Çapraz fiyat: ``ui.price_crosscheck.crosscheck`` (Bybit/Binance TR sapması)
- Kapı durumu: ``ui.order_gate.status`` (bilgi amaçlı; asistan kapıyı açmaz)

Çıktı deterministiktir: karar (AL/BEKLE/SAT bir GÖZLEMDİR), lehte /
aleyhte / geçersizleştiren kanıtlar, maliyet ve kapı durumu.
``live_allowed`` her zaman False; ``verdict`` her zaman "NO-GO" —
asistan gerçek emir yetkisini ne açar ne de genişletir.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

SYMBOL = "BTC_TRY"

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "users" / "btc_asistan_state.json"
HISTORY_FILE = ROOT / "users" / "btc_asistan_history.jsonl"


def _f(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and x not in (float("inf"), float("-inf")) else None


def degerlendir(
    signal: dict[str, Any] | None,
    *,
    maliyet: dict[str, Any] | None = None,
    kapi: dict[str, Any] | None = None,
    capraz: dict[str, Any] | None = None,
    symbol: str = SYMBOL,
) -> dict[str, Any]:
    """Saf karar çekirdeği — ağa çıkmaz, test edilebilir.

    signal: {"decision": "AL"|"SAT"|"BEKLE", "price": float, "rsi": float,
             "reason": str} biçiminde (binance_tr_bot.quick_signal çıktısı).
    """
    sig = signal if isinstance(signal, dict) else {}
    raw_decision = str(sig.get("decision") or "").upper().strip()
    mapping = {
        "AL": "AL", "BUY": "AL", "STRONG_BUY": "AL",
        "SAT": "SAT", "SELL": "SELL", "STRONG_SELL": "SAT",
        "BEKLE": "BEKLE", "HOLD": "BEKLE", "NEUTRAL": "BEKLE",
    }
    decision = mapping.get(raw_decision, "BEKLE")
    veri_yok = raw_decision not in mapping
    price = _f(sig.get("price"))
    rsi = _f(sig.get("rsi"))
    reason = str(sig.get("reason") or "").strip()

    lehte: list[str] = []
    aleyhte: list[str] = []
    gecersiz: list[str] = [
        "15 dk kapanışında EMA/RSI yönü tersine dönerse",
        "hacimde ani düşüş veya sinyal yönünün tersine dönmesi",
        "yeni KAP/borsa duyurusu veya olağandışı fiyat hareketi",
    ]
    if veri_yok:
        aleyhte.append("yeterli mum verisi yok — gözlem üretilemedi")
        score = 0.0
    else:
        if decision == "AL":
            lehte.append("EMA9 > EMA20 ve RSI > 50 (15 dk kapanış)")
            score = 1.0
        elif decision == "SAT":
            aleyhte.append("EMA9 < EMA20 ve RSI < 50 (15 dk kapanış)")
            score = -1.0
        else:
            gecersiz.append("EMA9/EMA20 ile RSI aynı yönü göstermiyor (yatay)")
            score = 0.0
        if rsi is not None:
            if rsi < 35:
                lehte.append(f"RSI {rsi:.1f} aşırı satım bölgesinde")
                score += 0.5
            elif rsi > 70:
                aleyhte.append(f"RSI {rsi:.1f} aşırı alım bölgesinde")
                score -= 0.5
            elif 50 <= rsi <= 70 and decision == "AL":
                lehte.append(f"RSI {rsi:.1f} momentum bölgesinde")
        if reason:
            (lehte if decision == "AL" else aleyhte).append(reason)

    maliyet_pct = _f((maliyet or {}).get("toplam_pct"))
    if maliyet_pct is not None:
        gecersiz.append(
            f"gidiş-dönüş maliyet ~%{maliyet_pct:.2f}; sinyalin beklenen "
            "hareketi maliyeti aşmazsa gözlem geçersizdir"
        )

    sapma = _f((capraz or {}).get("deviation_pct"))
    if sapma is not None and sapma > 0.5:
        aleyhte.append(f"çapraz borsa fiyat sapması yüksek (%{sapma:.2f})")

    mag = abs(score)
    confidence = 65 if mag >= 1.5 else 55 if mag >= 1.0 else 45 if mag > 0 else 30

    kapi_out = {
        "paper_only": True,
        "acik": bool((kapi or {}).get("go")),
        "kaynak": (kapi or {}).get("kaynak"),
    }

    metin = ""
    try:
        from ui import assistant as _asistan

        metin = _asistan.two_sided_rationale(
            {"action": decision, "confidence": confidence},
            {
                "signal": (
                    "BUY" if decision == "AL"
                    else "SELL" if decision == "SAT" else "NEUTRAL"
                ),
                "rsi": rsi,
            },
            None,
            None,
        )
    except Exception:
        metin = ""

    return {
        "ok": not veri_yok,
        "symbol": str(symbol).upper(),
        "price": price,
        "decision": decision,
        "rsi": rsi,
        "score": score,
        "confidence": confidence,
        "lehte": lehte,
        "aleyhte": aleyhte,
        "gecersizlestiren": gecersiz,
        "maliyet_pct": maliyet_pct,
        "capraz_sapma_pct": sapma,
        "kapi": kapi_out,
        "metin": metin,
        "veri_yok": veri_yok,
        "paper_only": True,
        "live_allowed": False,
        "verdict": "NO-GO",
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "not": "yalnızca danışmanlık — emir gönderilmez, yatırım tavsiyesi değildir",
    }


def analiz(symbol: str = SYMBOL) -> dict[str, Any]:
    """Canlı kaynaklardan BTC asistan çıktısı (ağ hatasında fail-soft BEKLE)."""
    symbol = str(symbol or SYMBOL).upper()
    signal: dict[str, Any] | None = None
    maliyet: dict[str, Any] | None = None
    kapi: dict[str, Any] | None = None
    capraz: dict[str, Any] | None = None
    try:
        from ui import binance_tr_bot

        signal = binance_tr_bot.quick_signal(symbol)
    except Exception:
        signal = None
    try:
        from ui import pazar_korumasi

        maliyet = pazar_korumasi.maliyet_pct(symbol)
    except Exception:
        maliyet = None
    try:
        from ui import order_gate

        st = order_gate.status()
        kapi = {
            "go": bool(st.get("go")),
            "kaynak": st.get("kaynak"),
            "paper_only": bool(st.get("paper_only", True)),
        }
    except Exception:
        kapi = None
    try:
        from ui import price_crosscheck

        capraz = price_crosscheck.crosscheck(symbol)
    except Exception:
        capraz = None
    try:
        return degerlendir(
            signal, maliyet=maliyet, kapi=kapi, capraz=capraz, symbol=symbol
        )
    except Exception as exc:  # fail-soft: asistan çökse bile BEKLE döner
        return {
            "ok": False,
            "symbol": symbol,
            "price": None,
            "decision": "BEKLE",
            "rsi": None,
            "score": 0.0,
            "confidence": 0,
            "lehte": [],
            "aleyhte": [f"asistan hatası: {type(exc).__name__}"],
            "gecersizlestiren": [],
            "maliyet_pct": None,
            "capraz_sapma_pct": None,
            "kapi": {"paper_only": True, "acik": False, "kaynak": None},
            "metin": "",
            "veri_yok": True,
            "paper_only": True,
            "live_allowed": False,
            "verdict": "NO-GO",
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "not": "yalnızca danışmanlık — emir gönderilmez, yatırım tavsiyesi değildir",
        }


# ------------------------------------------------------------------ arka plan durumu
def state_yolu(symbol: str = SYMBOL) -> Path:
    s = str(symbol or SYMBOL).upper()
    if s == SYMBOL:
        return STATE_FILE
    return STATE_FILE.parent / f"btc_asistan_state_{s}.json"


def history_yolu(symbol: str = SYMBOL) -> Path:
    s = str(symbol or SYMBOL).upper()
    if s == SYMBOL:
        return HISTORY_FILE
    return HISTORY_FILE.parent / f"btc_asistan_history_{s}.jsonl"


def _yaz_atomik(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(path)


def calistir_ve_kaydet(symbol: str = SYMBOL) -> dict[str, Any]:
    """Analizi koşar; son durumu + kompakt geçmişi diske yazar (sürekli çalışan yol)."""
    sonuc = analiz(symbol)
    kayit = {
        "symbol": sonuc.get("symbol"),
        "decision": sonuc.get("decision"),
        "price": sonuc.get("price"),
        "rsi": sonuc.get("rsi"),
        "score": sonuc.get("score"),
        "confidence": sonuc.get("confidence"),
        "lehte": sonuc.get("lehte"),
        "aleyhte": sonuc.get("aleyhte"),
        "gecersizlestiren": sonuc.get("gecersizlestiren"),
        "maliyet_pct": sonuc.get("maliyet_pct"),
        "capraz_sapma_pct": sonuc.get("capraz_sapma_pct"),
        "kapi": sonuc.get("kapi"),
        "veri_yok": sonuc.get("veri_yok"),
        "paper_only": True,
        "live_allowed": False,
        "verdict": "NO-GO",
        "updated_at": sonuc.get("updated_at"),
    }
    _yaz_atomik(state_yolu(symbol), json.dumps(kayit, ensure_ascii=False, indent=2))
    try:
        hpath = history_yolu(symbol)
        hpath.parent.mkdir(parents=True, exist_ok=True)
        with hpath.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(
                {
                    "ts": kayit["updated_at"],
                    "decision": kayit["decision"],
                    "price": kayit["price"],
                    "rsi": kayit["rsi"],
                    "score": kayit["score"],
                },
                ensure_ascii=False,
            ) + "\n")
    except OSError:
        pass
    return sonuc


def durum_oku(symbol: str = SYMBOL) -> dict[str, Any]:
    """Arka plan thread'inin yazdığı son durumu okur (yoksa {})."""
    try:
        data = json.loads(state_yolu(symbol).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}

