"""QUOTE PARA BİRİMİ SOYUTLAMASI (F2) — sembol ayrıştırma ve kur çevrimi.

Amaç: TRY bağımlılığını kaldırmak. Tek model: **taban + quote**.

    BTC_TRY  -> BTC / TRY     BTCUSDT -> BTC / USDT
    btc/usdt -> BTC / USDT    ETH-FDUSD -> ETH / FDUSD

Kur çevrimi DIŞARIDAN verilen oranla yapılır (ağ yok, fail-soft).
Emir üretmez, kapıyı açmaz.
"""
from __future__ import annotations

from typing import Any

#: Bilinen quote para birimleri (sonek eşleşmesinde EN UZUN önce denenir).
QUOTES = ("FDUSD", "USDT", "USDC", "TRY", "BTC", "ETH")

#: Quote -> gerçek emir borsası (yönlendirme iskeleti; canlı emir kapalı).
BORSA = {"TRY": "binance_tr", "USDT": "binance_global",
         "USDC": "binance_global", "FDUSD": "binance_global"}


def ayristir(sembol: Any) -> dict[str, Any]:
    """'BTC_TRY' / 'btc/usdt' / 'ETHFDUSD' -> {base, quote, kanonik, borsa}."""
    s = str(sembol or "").upper().strip()
    for ayirici in ("/", "-", "_", " "):
        s = s.replace(ayirici, "")
    if not s:
        return {"base": "", "quote": "", "kanonik": "", "borsa": ""}
    quote = ""
    for q in sorted(QUOTES, key=len, reverse=True):
        if s.endswith(q) and len(s) > len(q):
            quote = q
            break
    base = s[:len(s) - len(quote)] if quote else s
    return {
        "base": base,
        "quote": quote,
        "kanonik": f"{base}/{quote}" if quote else base,
        "borsa": BORSA.get(quote, ""),
    }


def cevir(miktar: float, kaynak: str, hedef: str, *,
          usdtry: float | None = None) -> dict[str, Any]:
    """Quote para birimleri arasında çevir (yalnızca TRY <-> USDT için kur)."""
    try:
        m = float(miktar)
    except (TypeError, ValueError):
        return {"ok": False, "reason": "miktar_gecersiz"}
    k, h = str(kaynak or "").upper(), str(hedef or "").upper()
    if k == h:
        return {"ok": True, "miktar": m, "oran": 1.0, "reason": "ayni_quote"}
    if {k, h} == {"TRY", "USDT"}:
        try:
            kur = float(usdtry or 0)
        except (TypeError, ValueError):
            kur = 0.0
        if kur <= 0:
            return {"ok": False, "reason": "kur_yok"}
        if k == "USDT":  # USDT -> TRY
            return {"ok": True, "miktar": round(m * kur, 8), "oran": kur,
                    "reason": "usdtry"}
        return {"ok": True, "miktar": round(m / kur, 8), "oran": 1.0 / kur,
                "reason": "usdtry"}
    return {"ok": False, "reason": f"cevrim_desteklenmiyor:{k}->{h}"}


def goster(sembol: Any) -> str:
    """Kullanıcıya gösterilecek kısa biçim: 'BTC/TRY'."""
    return str(ayristir(sembol).get("kanonik") or "?")


def borsa_sembolu(sembol: Any, borsa: str) -> str:
    """Kanonik sembolü borsanın biçimine çevir.

    Binance TR yalnız TRY çiftleri kullanır (`BTC_TRY`); global borsalar
    stablecoin quote'ları (`BTCUSDT`). Uyumsuz çift için boş döner
    (yanlış sembolle emir denenmez).
    """
    a = ayristir(sembol)
    base, quote = a["base"], a["quote"]
    if not base or not quote:
        return ""
    b = str(borsa or "").lower()
    if b == "binance_tr":
        return f"{base}_{quote}" if quote == "TRY" else ""
    if quote == "TRY":
        return ""
    return f"{base}{quote}"


def usdtry_kaynaktan() -> float | None:
    """Gerçek USD/TRY kurunu tek kaynaktan oku (halka açık Binance Global).

    Ağ yoksa/okunamazsa ``None`` döner (uydurma kur YOK). Salt okunur.
    """
    try:
        from ui import bnb_public_data

        kur = float(bnb_public_data.usdtry() or 0)
        return kur if kur > 0 else None
    except Exception:
        return None


def analiz() -> dict[str, Any]:
    return {"quotes": list(QUOTES), "borsa": dict(BORSA),
            "canli_emir": False, "verdict": "NO-GO", "live_allowed": False}
