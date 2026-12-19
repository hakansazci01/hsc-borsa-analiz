"""TELEGRAM CANLI İŞLEM AKIŞI — salt okunur, izin listeli, NO-GO.

``ui.telegram_control`` thread'i tarafından每 REFRESH_SEC'de bir tazelenir
ve ``users/telegram_feed.json`` dosyasına yazılır. Komutlar bu önbelleği
okur: her mesajda borsaya ayrı istek atılmaz.

Kaynaklar (hepsi mevcut bileşenler; yeni emir yolu YOK):
- ``ui.gercek_varliklar.snapshot`` — Binance TR gerçek bakiye/dolum/komisyon
- ``ui.risk_brakes.status``       — günlük/haftalık fren ve bakiye
- ``ui.kar_tahmini.tahmin``       — maliyet sonrası Kar/Zarar projeksiyonu
- ``ui.decision_audit.recent``    — son karar izi
- ``ui.emir_defteri.ozet``        — niyet defteri durumları
- ``ui.btc_asistan.durum_oku``    — BTC/ETH arka plan gözlemleri
- ``ui.order_gate.status``        — merkezi kapı durumu (bilgi amaçlı)

Token/chat ID bu dosyaya YAZILMAZ; yalnızca izinli sohbetlerde gösterilir.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable

from ui import auth, state_store

def feed_file() -> Path:
    return Path(auth.USERS_DIR) / "telegram_feed.json"
_STOP = threading.Event()
_THREAD: threading.Thread | None = None
_CACHE: dict[str, Any] = {}


def refresh_sec() -> int:
    try:
        v = int(os.environ.get("HSC_TG_FEED_SEC", "15"))
    except ValueError:
        v = 15
    return max(5, min(600, v))


def _f(v: Any) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x and x not in (float("inf"), float("-inf")) else None


def _safe(fn: Callable[[], Any], ad: str) -> dict[str, Any]:
    try:
        out = fn()
        return out if isinstance(out, dict) else {"ham": out}
    except Exception as exc:
        return {"error": f"{ad}: {type(exc).__name__}"}


def olustur(
    *,
    varlik_provider: Callable[[], dict[str, Any]] | None = None,
    fren_provider: Callable[[], dict[str, Any]] | None = None,
    kar_provider: Callable[[], dict[str, Any]] | None = None,
    karar_provider: Callable[[], list[dict[str, Any]]] | None = None,
    defter_provider: Callable[[], dict[str, Any]] | None = None,
    btc_provider: Callable[[], dict[str, Any]] | None = None,
    eth_provider: Callable[[], dict[str, Any]] | None = None,
    kapi_provider: Callable[[], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Tüm kaynaklardan yeni bir anlık görüntü üretir (ağ hatası fail-soft)."""
    if varlik_provider is None:
        from ui import gercek_varliklar as _gv

        varlik_provider = _gv.snapshot
    if fren_provider is None:
        from ui import risk_brakes as _rb

        fren_provider = _rb.status
    if kar_provider is None:
        from ui import kar_tahmini as _kt

        kar_provider = _kt.tahmin
    if karar_provider is None:
        from ui import decision_audit as _da

        karar_provider = lambda: _da.recent(1)
    if defter_provider is None:
        from ui import emir_defteri as _ed

        defter_provider = _ed.ozet
    if btc_provider is None:
        from ui import btc_asistan as _ba

        btc_provider = lambda: _ba.durum_oku("BTC_TRY")
    if eth_provider is None:
        from ui import btc_asistan as _ba

        eth_provider = lambda: _ba.durum_oku("ETH_TRY")
    if kapi_provider is None:
        from ui import order_gate as _og

        kapi_provider = _og.status

    varlik = _safe(varlik_provider, "borsa")
    fren = _safe(fren_provider, "fren")
    kar = _safe(kar_provider, "kar")
    kararlar = _safe(karar_provider, "karar")
    defter = _safe(defter_provider, "defter")
    btc = _safe(btc_provider, "btc")
    eth = _safe(eth_provider, "eth")
    kapi = _safe(kapi_provider, "kapi")

    ozet = dict(varlik.get("ozet") or {}) if isinstance(varlik, dict) else {}
    karar = (kararlar.get("ham") or [{}]) if isinstance(kararlar, dict) else [{}]
    son_karar = karar[0] if isinstance(karar, list) and karar else {}
    return {
        "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "borsa_zamani": varlik.get("zaman"),
        "ozet": {
            "nakit_try": _f(ozet.get("nakit_try")),
            "varlik_degeri_try": _f(ozet.get("varlik_degeri_try")),
            "acik_kz_try": _f(ozet.get("acik_kz_try")),
            "gerceklesen_kz_try": _f(ozet.get("gerceklesen_kz_try")),
            "odenen_komisyon_try": _f(ozet.get("odenen_komisyon_try")),
        },
        "varlik_sayisi": len(varlik.get("varliklar") or []) if isinstance(varlik, dict) else 0,
        "ilk_varliklar": [
            {
                "sembol": str(x.get("sembol") or ""),
                "kz_try": _f(x.get("kz_try")),
                "anlik_degeri_try": _f(x.get("anlik_degeri_try")),
            }
            for x in (varlik.get("varliklar") or [])[:5]
            if isinstance(x, dict)
        ] if isinstance(varlik, dict) else [],
        "bakiye_try": _f(fren.get("balance")),
        "gun_net_try": _f(fren.get("day_net_pnl")),
        "hafta_net_try": _f(fren.get("week_net_pnl")),
        "fren_ihlal": any(bool(fren.get(k)) for k in (
            "daily_breached", "weekly_breached", "dd_breached")),
        "kar": {
            "gerceklesen_try": _f(kar.get("gerceklesen_try")),
            "acik_kz_try": _f(kar.get("acik_kz_try")),
            "toplam_try": _f(kar.get("toplam_try")),
            "medyan_net_pct": _f(kar.get("medyan_net_pct")),
            "beklenen_emir": kar.get("beklenen_emir"),
            "guven": kar.get("guven"),
        },
        "son_karar": {
            "reason_code": son_karar.get("reason_code") if isinstance(son_karar, dict) else None,
            "net": _f(son_karar.get("net")) if isinstance(son_karar, dict) else None,
        },
        "defter": {
            "acik": defter.get("acik") if isinstance(defter, dict) else None,
            "toplam": defter.get("toplam") if isinstance(defter, dict) else None,
        },
        "btc": {"decision": btc.get("decision"), "price": _f(btc.get("price")),
                "rsi": _f(btc.get("rsi")), "updated_at": btc.get("updated_at")},
        "eth": {"decision": eth.get("decision"), "price": _f(eth.get("price")),
                "rsi": _f(eth.get("rsi")), "updated_at": eth.get("updated_at")},
        "kapi": {
            "go": bool(kapi.get("go")), "kaynak": kapi.get("kaynak"),
            "paper_only": bool(kapi.get("paper_only", True)),
            "verdict": "NO-GO",
        },
        "errors": [
            d.get("error") for d in (varlik, fren, kar, kararlar, defter, btc, eth, kapi)
            if isinstance(d, dict) and d.get("error")
        ],
        "paper_only": True,
        "live_allowed": False,
        "verdict": "NO-GO",
    }


def refresh_and_cache(**providers: Any) -> dict[str, Any]:
    """Feed'i tazeler, önbelleğe + diske yazar (atomik)."""
    global _CACHE
    data = olustur(**providers)
    _CACHE = data
    try:
        state_store.atomic_write_json(feed_file(), data)
    except Exception:
        pass
    return data


def read_cached() -> dict[str, Any]:
    """Son tazelenmiş feed (yoksa diske bakar; orada da yoksa {})."""
    if _CACHE:
        return _CACHE
    try:
        data = json.loads(feed_file().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _fmt(v: Any, suf: str = "") -> str:
    return "—" if v is None else f"{v:,.2f}{suf}" if isinstance(v, (int, float)) else str(v)


def mesaj_islem(feed: dict[str, Any]) -> str:
    o = feed.get("ozet") or {}
    return (
        "Canlı işlem verileri (Binance TR, salt okunur):\n"
        f"Nakit TRY: {_fmt(o.get('nakit_try'), ' ₺')}\n"
        f"Varlık değeri: {_fmt(o.get('varlik_degeri_try'), ' ₺')}\n"
        f"Açık Kar/Zarar: {_fmt(o.get('acik_kz_try'), ' ₺')}\n"
        f"Gerçekleşen Kar/Zarar: {_fmt(o.get('gerceklesen_kz_try'), ' ₺')}\n"
        f"Ödenen komisyon: {_fmt(o.get('odenen_komisyon_try'), ' ₺')}\n"
        f"Güncelleme: {feed.get('updated_at')} · paper-only/NO-GO · emir yok"
    )


def mesaj_ozet(feed: dict[str, Any]) -> str:
    k = feed.get("kapi") or {}
    son = feed.get("son_karar") or {}
    return (
        "HSC özet (canlı akış):\n"
        f"Bakiye: {_fmt(feed.get('bakiye_try'), ' ₺')} · "
        f"Günlük net: {_fmt(feed.get('gun_net_try'), ' ₺')}\n"
        f"Kapı: {'AÇIK' if k.get('go') else 'KAPALI'} · "
        f"paper_only={k.get('paper_only')} · HALT/fren ihlali: "
        f"{'VAR' if feed.get('fren_ihlal') else 'yok'}\n"
        f"Son karar: {str(son.get('reason_code') or '—')[:90]} · "
        f"net {_fmt(son.get('net'), ' ₺')}\n"
        f"BTC: {(feed.get('btc') or {}).get('decision') or '—'} · "
        f"ETH: {(feed.get('eth') or {}).get('decision') or '—'}\n"
        f"Feed: {feed.get('updated_at')} · NO-GO · emir gönderilmez"
    )


def mesaj_kar(feed: dict[str, Any]) -> str:
    k = feed.get("kar") or {}
    return (
        "Kâr özeti (gerçek dolumlardan, tahmin):\n"
        f"Bugün gerçekleşen: {_fmt(k.get('gerceklesen_try'), ' ₺')} · "
        f"Açık Kar/Zarar: {_fmt(k.get('acik_kz_try'), ' ₺')}\n"
        f"Toplam: {_fmt(k.get('toplam_try'), ' ₺')} · "
        f"Medyan tur neti: {_fmt(k.get('medyan_net_pct'), '%')}\n"
        f"Beklenen emir: {int(k.get('beklenen_emir') or 0)} "
        f"(kapı kapalıysa 0) · güven: {k.get('guven') or '—'}\n"
        "Garanti değildir; paper-only/NO-GO."
    )


def mesaj_pozisyon(feed: dict[str, Any]) -> str:
    rows = feed.get("ilk_varliklar") or []
    if not rows:
        return "Açık varlık kaydı yok veya okunamadı (fail-closed)."
    satirlar = [
        f"- {r.get('sembol')}: {_fmt(r.get('anlik_degeri_try'), ' ₺')} "
        f"Kar/Zarar {_fmt(r.get('kz_try'), ' ₺')}"
        for r in rows
    ]
    return (
        "Açık varlıklar (ilk 5, canlı):\n" + "\n".join(satirlar)
        + f"\nToplam {feed.get('varlik_sayisi')} varlık · "
        f"{feed.get('updated_at')} · paper-only/NO-GO"
    )


def _loop() -> None:
    refresh_and_cache()
    while not _STOP.is_set():
        _STOP.wait(refresh_sec())
        if not _STOP.is_set():
            refresh_and_cache()


def start() -> dict[str, Any]:
    """Feed thread'ini başlatır (zaten varsa dokunmaz)."""
    global _THREAD
    if _THREAD is not None and _THREAD.is_alive():
        return {"running": True, "refresh_sec": refresh_sec()}
    _STOP.clear()
    _THREAD = threading.Thread(target=_loop, name="telegram-feed", daemon=True)
    _THREAD.start()
    return {"running": True, "refresh_sec": refresh_sec()}


def stop() -> None:
    _STOP.set()
    if _THREAD is not None:
        _THREAD.join(timeout=5.0)
