"""BTC Akıllı Asistanı — sürekli arka plan izleyicisi (tr_runner thread'i).

Her turda ``btc_asistan.calistir_ve_kaydet`` koşar; son durum
``users/btc_asistan_state.json`` dosyasına, kompakt geçmiş
``users/btc_asistan_history.jsonl`` dosyasına yazılır. Gözlem kararı
değiştiğinde izinli Telegram sohbetlerine tek bildirim gider.
Bu thread emir GÖNDERMEZ; yalnızca danışmanlık kaydı tutar (NO-GO).
"""

from __future__ import annotations

import os
import threading
import time
from typing import Any

_STOP = threading.Event()
_THREAD: threading.Thread | None = None

# Sürekli izlenen semboller (BTC ana sembol; ETH ikinci sürekli izleme).
WATCHLIST = ["BTC_TRY", "ETH_TRY"]


def _poll_sec() -> int:
    try:
        v = int(os.environ.get("HSC_BTC_POLL_SEC", "60"))
    except ValueError:
        v = 60
    return max(15, min(3600, v))


def _log(msg: str) -> None:
    try:
        from ui import btc_asistan as _ba

        path = _ba.STATE_FILE.parent / "btc_asistan.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except Exception:
        pass


def _bildir(eski: dict[str, Any], yeni: dict[str, Any]) -> None:
    """Karar değişimini izinli Telegram sohbetlerine bildirir (fail-soft)."""
    try:
        from ui import telegram_control as _tgc

        if not _tgc.configured():
            return
        token = _tgc._token()
        fiyat = yeni.get("price")
        sembol = yeni.get("symbol") or "BTC_TRY"
        metin = (
            f"{sembol} Akıllı Asistan (danışmanlık, paper-only/NO-GO): "
            f"gözlem {eski.get('decision')} -> {yeni.get('decision')} · "
            f"fiyat ₺{fiyat:,.0f} · RSI {yeni.get('rsi')} · "
            "emir gönderilmez, yatırım tavsiyesi değildir."
            if isinstance(fiyat, (int, float))
            else (
                f"{sembol} Akıllı Asistan (danışmanlık, paper-only/NO-GO): "
                f"gözlem {eski.get('decision')} -> {yeni.get('decision')} · "
                "emir gönderilmez, yatırım tavsiyesi değildir."
            )
        )
        for chat_id in _tgc._allowed_chat_ids():
            try:
                _tgc._api_send(token, chat_id, metin)
            except Exception:
                pass
    except Exception:
        pass


def bir_tur(symbol: str = "BTC_TRY") -> dict[str, Any]:
    """Tek izleme turu: kaydet + karar değiştiyse bildir. (Test edilebilir.)"""
    from ui import btc_asistan as _ba

    onceki = _ba.durum_oku(symbol)
    sonuc = _ba.calistir_ve_kaydet(symbol)
    if onceki.get("decision") and sonuc.get("decision") != onceki.get("decision"):
        _log(
            f"GÖZLEM DEĞİŞTİ ({symbol}): {onceki.get('decision')} -> {sonuc.get('decision')} "
            f"(fiyat={sonuc.get('price')} rsi={sonuc.get('rsi')})"
        )
        _bildir(onceki, sonuc)
    return sonuc


def _run() -> None:
    while not _STOP.is_set():
        for symbol in WATCHLIST:
            try:
                bir_tur(symbol)
            except Exception as exc:  # thread ölmez; sonraki turda devam eder
                _log(f"tur hatası ({symbol}): {type(exc).__name__}: {exc}")
        _STOP.wait(_poll_sec())


def status() -> dict[str, Any]:
    from ui import btc_asistan as _ba

    durum = _ba.durum_oku()
    semboller = {}
    for sym in WATCHLIST:
        d = _ba.durum_oku(sym)
        semboller[sym] = {
            "karar": d.get("decision"),
            "fiyat": d.get("price"),
            "guncelleme": d.get("updated_at"),
        }
    return {
        "running": bool(_THREAD is not None and _THREAD.is_alive()),
        "poll_sec": _poll_sec(),
        "watchlist": list(WATCHLIST),
        "semboller": semboller,
        "son_karar": durum.get("decision"),
        "son_fiyat": durum.get("price"),
        "son_guncelleme": durum.get("updated_at"),
        "paper_only": True,
        "live_allowed": False,
        "verdict": "NO-GO",
    }


def start() -> dict[str, Any]:
    """İzleme thread'ini başlatır (zaten çalışıyorsa dokunmaz)."""
    global _THREAD
    if _THREAD is not None and _THREAD.is_alive():
        return status()
    _STOP.clear()
    _THREAD = threading.Thread(target=_run, name="btc-asistan", daemon=True)
    _THREAD.start()
    return status()


def stop() -> None:
    _STOP.set()
    if _THREAD is not None:
        _THREAD.join(timeout=5.0)
