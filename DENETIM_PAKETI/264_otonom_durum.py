# -*- coding: utf-8 -*-
"""Otonom gerçek emir durumunu TEK yerde ölçer (tahmin/simülasyon yok).

Kullanıcı "OTONOM MODU BAŞLAT" düğmesine bastıktan sonra bu modül:
- otonom onayın açık/kapalı olduğunu ve kalan sınırları,
- kill-switch / yerel arm durumunu,
- motorun son nabzını,
- gönderilen gerçek emirlerin kaydını,
- Binance TR'den anlık bakiye ve açık emirleri okur.

Hiçbir emir GÖNDERMEZ; yalnızca okur ve gösterir.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import binance_tr_bot as _tr
from ui import kill_switch as _ks
from ui import kullanici_emir as _ke
from ui import order_gate as _og
from ui import order_gateway as _gw

ROOT = Path(__file__).resolve().parent.parent
HEARTBEAT = ROOT / "users" / "motor_heartbeat.json"
MOTOR_LOG = ROOT / "users" / "olasilik_motor.log"

_CACHE: dict[str, Any] = {"at": 0.0, "live": None}
_TTL = 15.0


def _json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def live_account() -> dict[str, Any]:
    """İmzalı OKUMA: bakiye + açık emirler. 15 sn önbellek (rate limit koruması)."""
    now = time.time()
    cached = _CACHE.get("live")
    if cached is not None and now - float(_CACHE.get("at", 0)) < _TTL:
        return cached
    out: dict[str, Any] = {"ok": False, "reason": "canlı okuma yapılmadı"}
    try:
        acc = _tr.account_status()
        if acc.get("ok"):
            balances = {}
            for row in acc.get("balances", []):
                asset = str(row.get("asset") or "")
                try:
                    balances[asset] = (float(row.get("free") or 0)
                                       + float(row.get("locked") or 0))
                except (TypeError, ValueError):
                    pass
            # Yol literali yalnızca tek emir kapısında tutulur (P0 kuralı).
            ok, data = _tr._request(_gw.OPEN_ORDERS_PATH, signed=True)
            orders: list[Any] = []
            if ok and isinstance(data, dict) and data.get("code") in (0, None):
                orders = list(((data.get("data") or {}).get("list") or []))
            out = {"ok": True, "balances": balances,
                   "try": float(balances.get("TRY", 0)),
                   "open_orders": orders, "open_count": len(orders),
                   "at": time.strftime("%H:%M:%S")}
        else:
            out = {"ok": False, "reason": str(acc.get("reason", ""))[:160]}
    except Exception as exc:  # ağ hatası paneli bozmasın
        out = {"ok": False, "reason": f"{type(exc).__name__}: {str(exc)[:120]}"}
    _CACHE["at"] = now
    _CACHE["live"] = out
    return out


def _order_id(value: Any) -> str:
    """Binance yanıtı iç içe gelir: orderId'yi her seviyede ara."""
    if isinstance(value, dict):
        for key in ("orderId", "order_id", "id"):
            if value.get(key) not in (None, "", 0):
                return str(value[key])[:24]
        for inner in value.values():
            found = _order_id(inner)
            if found != "—":
                return found
    elif isinstance(value, list):
        for inner in value:
            found = _order_id(inner)
            if found != "—":
                return found
    return "—"


def real_orders(user: str | None = None, limit: int = 6) -> list[dict[str, Any]]:
    """Yerel imzalı emir defterinden GERÇEK emir kayıtları (son sonuçlar)."""
    rows: list[dict[str, Any]] = []
    for row in _ke._rows():
        if str(row.get("kind")) != "ORDER":
            continue
        if user and str(row.get("user")) != str(user):
            continue
        result = row.get("result") if isinstance(row.get("result"), dict) else {}
        order_id = _order_id(result)
        ts = float(row.get("ts") or 0)
        rows.append({
            "zaman": time.strftime("%d.%m %H:%M:%S", time.localtime(ts)) if ts else "—",
            "sembol": str(row.get("symbol") or "—"),
            "yön": str(row.get("side") or "—"),
            "miktar": float(row.get("qty") or 0),
            "fiyat": float(row.get("price") or 0),
            "sonuç": "BAŞARILI" if result.get("ok") else "RED",
            "emir_no": str(order_id)[:24],
            "not": str(result.get("reason") or "")[:100],
        })
    return rows[-limit:][::-1]


def snapshot(user: str | None = None) -> dict[str, Any]:
    """Tek bakışta tüm durum. `user` verilmezse açık otonom onarları arar."""
    if not user:
        active = _ke.auto_aktif_kullanicilar()
        user = active[0] if active else "misafir"
    auto = _ke.auto_status(user)
    kill = bool(_ks.is_active())
    arm = bool(_tr.is_local_armed())
    gate = _og.status()
    try:
        from ui import otonom_yetki as _oy

        yetki = _oy.durum()
    except Exception:
        yetki = {}
    hb = _json(HEARTBEAT)
    ts = float(hb.get("ts") or 0)
    try:
        motor_age = max(0, int(time.time() - ts)) if ts else None
    except (TypeError, ValueError):
        motor_age = None
    try:
        log_age = max(0, int(time.time() - MOTOR_LOG.stat().st_mtime))
    except OSError:
        log_age = None
    orders = real_orders(user)
    successful = [o for o in orders if o["sonuç"] == "BAŞARILI"]
    return {
        "user": user,
        "otonom_aktif": bool(auto.get("aktif")) and arm and not kill,
        "onay_var": bool(auto.get("aktif")),
        "arm": arm,
        "kill": kill,
        "kalan_emir": int(auto.get("kalan_emir") or 0),
        "kalan_try": float(auto.get("kalan_try") or 0),
        "kullanilan": int((auto.get("config") or {}).get("kullanilan") or 0),
        "sure_saat": float((auto.get("config") or {}).get("sure_saat") or 0),
        "motor_cycle": int(hb.get("cycles") or 0),
        "motor_age_sn": motor_age,
        "log_age_sn": log_age,
        "canli_motor": motor_age is not None and motor_age <= 600,
        "gate": str(gate.get("verdict") or "NO-GO"),
        "gate_kaynak": str(gate.get("kaynak") or "kapalı"),
        "otonom_yetki": yetki,
        "emirler": orders,
        "basarili_emir": len(successful),
        "son_emir": orders[0] if orders else None,
        "live": live_account(),
    }


def badge(user: str | None = None) -> str:
    """Her sayfanın kenar çubuğunda duran tek satırlık durum."""
    s = snapshot(user)
    yetki = s.get("otonom_yetki") or {}
    if bool(yetki.get("armed")):
        son = s["son_emir"]
        ek = (f" · son emir {son['sembol']} {son['yön']} {son['sonuç']} {son['zaman'][-8:]}"
              if son else " · henüz emir yok")
        return (f"OTONOM: **KÂRA AÇIK** 🟢 ({yetki.get('kademe')} kademe, "
                f"{(yetki.get('kalan_sn') or 0) // 60} dk) · {s['kalan_emir']} emir / "
                f"₺{s['kalan_try']:,.0f}" + ek)
    if s["otonom_aktif"]:
        return "OTONOM: **KULLANICI ONAYLI** 🟡 · gerçek emir hazır"
    return "OTONOM: **KAPALI** · kanıt geçince gerçek alım otomatik açılır"


def render(user: str | None = None) -> dict[str, Any]:
    """BOT DURUMU / CANLI İŞLEM sayfalarının en üstündeki tek bakış paneli."""
    import streamlit as st

    s = snapshot(user)
    yetki = s.get("otonom_yetki") or {}
    aktif = s["otonom_aktif"]
    yetki_acik = bool(yetki.get("armed"))
    color = "#22c55e" if yetki_acik or aktif else "#ef4444"
    if yetki_acik:
        baslik = (f"OTONOM GERÇEK ALIM AKTİF — KANIT GEÇTİ ({yetki.get('kademe')} "
                  f"kademe)")
    elif aktif:
        baslik = "KULLANICI ONAYLI MOD AÇIK — KANIT HENÜZ GEÇMEDİ"
    else:
        baslik = ("OTONOM KANIT BEKLİYOR — GERÇEK ALIM YOK "
                  "(insan onayı GEREKMEZ) · satış açık")
    st.markdown(
        f'<div style="padding:12px 16px;border:2px solid {color};border-radius:14px;'
        f'background:rgba(0,0,0,.25);margin-bottom:10px;">'
        f'<span style="font-size:24px;font-weight:800;color:{color};letter-spacing:1px;">'
        f'{baslik}</span></div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "Bu kapıyı sen açıp kapatmıyorsun. Sistem kendi ölçtüğü kanıt geçince "
        " GERÇEK ALIM'ı kendisi açar, kanıt düşünce kendisi kapatır. "
        "Şu an ölçülmüş kanıt NO-GO olduğu için kapalı — "
        "açık pozisyonların stop/kâr satışları bu karara bağlı değil, çalışmaya devam eder."
    )
    st.markdown(
        f"**Gerçek emir kapısı: {s['gate']}** (kaynak: **{s['gate_kaynak']}**) "
        f"· kanıt yetkisi: **"
        f"{'AÇIK' if yetki_acik else 'KAPALI'}** "
        f"({(yetki.get('kalan_sn') or 0) // 60} dk kaldı · "
        f"son kontrol {yetki.get('son_kontrol_iso') or '—'})"
    )
    if yetki.get("nedenler"):
        st.caption("Kanıt henüz geçmediği için: " + "; ".join(
            str(x) for x in yetki.get("nedenler") or [])[:240])
    elif yetki.get("kapama_nedeni"):
        st.caption("Son kapanma: " + str(yetki.get("kapama_nedeni"))[:240])
    a, b, c, d, e = st.columns(5)
    a.metric("Kalan emir", str(s["kalan_emir"]))
    b.metric("Kalan limit", f"₺{s['kalan_try']:,.0f}")
    c.metric("Kill-switch", "AKTİF 🛑" if s["kill"] else "PASİF ✅")
    d.metric("Yerel arm", "AÇIK ✅" if s["arm"] else "KAPALI ❌")
    age = s["motor_age_sn"]
    e.metric("Motor nabzı", f"{age} sn önce" if age is not None else "—",
             help=f"tur {s['motor_cycle']} · son kayıt {s['log_age_sn']} sn önce")
    live = s["live"]
    f, g, h = st.columns(3)
    f.metric("Binance TR TRY", f"₺{live['try']:,.2f}" if live.get("ok") else "okunamadı",
             help=live.get("reason", "imzalı /open/v1/account/spot"))
    g.metric("Açık emir (borsa)", str(live.get("open_count", "—")) if live.get("ok") else "—")
    h.metric("Başarılı gerçek emir", str(s["basarili_emir"]))
    if s["emirler"]:
        import pandas as pd

        st.dataframe(pd.DataFrame(s["emirler"]), width="stretch", hide_index=True)
    else:
        st.caption("Henüz gerçek emir kaydı yok. Kanıt geçtiğinde alım otomatik "
                   "yapılır; açık pozisyonların stop/kâr satışları her zaman serbesttir.")
    st.caption(f"Kapı: **{s['gate']}** · kaynak **{s['gate_kaynak']}**. "
               "Gerçek alım yalnızca sistem KENDİ ölçtüğü kanıt (edge + maliyet + "
               "veri + fren) geçince açılır; kapanınca anında kilitlenir. "
               "Acil çıkış (kill-switch/HALT) her zaman üstünlük sağlar.")
    return s
