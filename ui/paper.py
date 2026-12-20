"""
Kurgusal (paper) pozisyon takibi.

Gerçek emir gönderilmez. Kullanıcı bir sinyale dayanarak "kurgusal alım" açar;
sistem pozisyonu izler ve stop / hedef / sinyal değişimi durumunda SAT önerisi
ve gerekçeler üretir. Tüm veriler kullanıcıya özel JSON dosyasında tutulur.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import streamlit as st

from ui import auth, i18n
from ui.live_data import get_live_snapshot
from ui.stream import live_quote
from ui.trade_engine import build_decision


def _motor():
    """P0-23 — paper motoru `backend/app/services/paper_engine.py`.

    Panel süreci backend'i `sys.path`te görmeyebilir; bu yüzden çağrı anında
    yol eklenir (panel davranışı değişmez, tek durum kaynağı motordur).
    """
    try:
        from app.services import paper_engine

        return paper_engine
    except ImportError:
        import sys
        from pathlib import Path

        kok = Path(__file__).resolve().parent.parent
        if str(kok / "backend") not in sys.path:
            sys.path.insert(0, str(kok / "backend"))
        # Kök repo'daki Flutter `app/` (namespace paket) backend'in
        # `app.services` paketini gölgeliyor olabilir: backend/app yolu eklenir.
        app_mod = sys.modules.get("app")
        if app_mod is not None and hasattr(app_mod, "__path__"):
            try:
                _paths = list(getattr(app_mod, "__path__", []) or [])
                _backend_app = str(kok / "backend" / "app")
                if _backend_app not in _paths:
                    app_mod.__path__.append(_backend_app)  # type: ignore[attr-defined]
            except Exception:
                pass
        from app.services import paper_engine

        return paper_engine


def load_positions(username: str) -> list[dict[str, Any]]:
    """P0-23 — pozisyonlar TEK kaynaktan: paper motoru."""
    return _motor().portfoy(username)


def save_positions(username: str, positions: list[dict[str, Any]]) -> None:
    """P0-23 — yazma da motora gider (kilitli, atomik)."""
    _motor().portfoy_kaydet(username, positions)


def open_position(
    username: str,
    symbol: str,
    qty: float,
    price: float,
    stop: float | None,
    target: float | None,
    confidence: int,
    reason: str,
    allow_closed: bool = False,
) -> dict[str, Any]:
    from ui.market_session import status as session_status

    import math

    if not allow_closed and not session_status()["in_session"]:
        raise ValueError("Kurgusal pozisyon yalnızca BIST seansı içinde açılabilir.")
    # L13 — kurgusal pozisyon açma kısıtları; `disabled` sadece UI,
    # backend numeric + orientation + session + permission invariantları.
    try:
        qty_f = float(qty)
        price_f = float(price)
    except (TypeError, ValueError) as exc:
        raise ValueError("Kurgusal pozisyon miktarı/fiyatı sayısal olmalı") from exc
    if not math.isfinite(qty_f) or qty_f <= 0:
        raise ValueError("Kurgusal pozisyon miktarı sonlu + pozitif olmalı")
    if not math.isfinite(price_f) or price_f <= 0:
        raise ValueError("Kurgusal pozisyon fiyatı sonlu + pozitif olmalı")
    if stop is not None:
        try:
            stop_f = float(stop)
        except (TypeError, ValueError) as exc:
            raise ValueError("stop sayısal olmalı") from exc
        if not math.isfinite(stop_f) or stop_f <= 0:
            raise ValueError("stop sonlu + pozitif olmalı")
    if target is not None:
        try:
            target_f = float(target)
        except (TypeError, ValueError) as exc:
            raise ValueError("target sayısal olmalı") from exc
        if not math.isfinite(target_f) or target_f <= 0:
            raise ValueError("target sonlu + pozitif olmalı")
    # Kurgusal pozisyon **long**; SAT short orientation restricted.
    if stop is not None and target is not None:
        if not (float(stop) < price_f < float(target)):
            raise ValueError(
                "stop < entry < target olmalı (kurgusal long; SAT short kapalı)")
    try:
        _kill = None
        from ui import kill_switch as _ks

        if _ks.is_active() or _ks.is_halted()[0]:
            _kill = "kill-switch/HALT aktif"
        from ui import order_gate as _og

        trip = _og.trip_reason()
        if trip:
            _kill = trip
    except Exception:
        pass
    # L20 — `misafir`, `guest_read_only`, `admin`, `session`, `kill`,
    # permission checks; UI `disabled` tek başına yetmez, backend de zorlar.
    _perm_denied = ""
    try:
        if str(username).strip().lower() == "misafir":
            _perm_denied = "misafir read-only"
        if bool(st.session_state.get("guest_read_only", False)):
            _perm_denied = _perm_denied or "guest_read_only"
        if bool(st.session_state.get("misafir", False)):
            _perm_denied = _perm_denied or "misafir read-only"
    except Exception:
        pass
    if _perm_denied:
        raise ValueError(f"Kurgusal pozisyon engellendi (permission): {_perm_denied}")
    if _kill:
        raise ValueError(f"Kurgusal pozisyon engellendi (kill switch): {_kill}")
    # P0-23 — dolum ARTIK motorda: bakiye/guard/eşleşme/pozisyon tek yerde.
    sonuc = _motor().calistir(
        username, symbol=symbol, side="BUY", qty=qty_f, price=price_f,
        strategy="paper_panel", stop=stop, target=target,
        confidence=confidence, reason=reason,
        niyet=(f"paper:{str(username).lower()}:{symbol.upper()}:"
               f"{auth._now()}:{qty_f}:{price_f}"),
    )
    if not sonuc.get("ok"):
        raise ValueError(str(sonuc.get("mesaj") or sonuc.get("reason_code")))
    position = dict(sonuc.get("pozisyon") or {})
    auth.append_history(username, {
        "time": auth._now(), "type": "PAPER_AL", "symbol": symbol.upper(),
        "price": price, "qty": qty, "confidence": confidence,
    })
    return position


def close_position(
    username: str, position_id: str, exit_price: float, reason: str,
    settings: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    positions = load_positions(username)
    target = next((p for p in positions if p.get("id") == position_id), None)
    if not target:
        return None
    # P0-23 — satış da motorda: kasa + pozisyon güncellemesi + dolum kaydı.
    motor_sonuc = _motor().kapat(username, position_id, exit_price, reason)
    if motor_sonuc is None:
        return None
    record = {
        "time": auth._now(), "type": "PAPER_SAT", "symbol": motor_sonuc["symbol"],
        "entry": motor_sonuc["entry"], "exit": motor_sonuc["exit"],
        "pnl_pct": motor_sonuc["pnl_pct"], "pnl_amount": motor_sonuc["pnl_amount"],
        "reason": reason,
        "confidence": target.get("confidence", 0),
        "entry_signal": target.get("reason", ""),
    }
    auth.append_history(username, record)

    # Şeffaf performans defteri: kapanan her sinyal R çarpanıyla kaydedilir.
    # Kayıt hatası işlem kapatmayı engellemez.
    try:
        from ui.performance import record_close

        effective = settings or (st.session_state.get("settings", {}) if st.session_state else {})
        record_close(username, target, exit_price, reason, settings=effective)
    except Exception:
        pass
    return record


def evaluate(username: str, settings: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Açık pozisyonları güncel fiyatla değerler ve SAT/TUT önerisi üretir."""
    positions = load_positions(username)
    if not positions:
        return []
    settings = settings or (st.session_state.get("settings", {}) if st.session_state else {})
    risk = settings.get("risk", {})
    results: list[dict[str, Any]] = []
    peak_updated = False

    for p in positions:
        quote = live_quote(p["symbol"])
        price = float(quote.get("price") or p["entry_price"]) if quote else float(p["entry_price"])
        pnl_pct = (price / p["entry_price"] - 1) * 100
        pnl_amount = (price - p["entry_price"]) * p["qty"]
        action = "TUT"
        reasons: list[str] = []

        stop = p.get("stop")
        target = p.get("target")
        # Takip stop: girişten bu yana görülen tepe fiyat üzerinden hesaplanır.
        peak = max(float(p.get("peak_price") or p["entry_price"]), price)
        if peak > float(p.get("peak_price") or p["entry_price"]) + 1e-6:
            p["peak_price"] = round(peak, 4)
            peak_updated = True
        entry_price = float(p["entry_price"])
        execution = str(p.get("execution") or "taker").strip().lower()
        breakeven_price = 0.0
        try:
            from ui import fee_model as _fee_model
            breakeven_price = float(_fee_model.basabas_fiyat(
                entry_price, execution=execution, settings=settings) or 0.0)
        except Exception:
            breakeven_price = 0.0
        breakeven_active = bool(breakeven_price > 0 and peak >= breakeven_price)
        trailing_pct = float(risk.get("trailing_stop_pct", 0.03) or 0)
        trailing_stop = round(peak * (1 - trailing_pct), 4) if trailing_pct > 0 else None
        if trailing_stop is not None and breakeven_active:
            # İzleyen stop, maliyet dahil başabaş seviyesinin altına inmez.
            trailing_stop = max(trailing_stop, round(breakeven_price, 4))

        if stop and price <= float(stop):
            action = "SAT"
            reasons.append(i18n.m("Stop-loss seviyesi ({p0}) tetiklendi.", p0=f"{float(stop):,.2f}"))
        elif breakeven_active and price <= breakeven_price:
            action = "SAT"
            reasons.append(i18n.m("Başabaş stop tetiklendi (maliyet dahil {p0} ₺).", p0=f"{breakeven_price:,.2f}"))
        elif target and price >= float(target):
            action = "SAT"
            reasons.append(i18n.m("Hedef fiyata ({p0}) ulaşıldı.", p0=f"{float(target):,.2f}"))
        elif trailing_stop and price <= trailing_stop:
            action = "SAT"
            reasons.append(i18n.m("Takip stop tetiklendi ({p0} ₺ · tepe {p1} ₺).", p0=f"{trailing_stop:,.2f}", p1=f"{peak:,.2f}"))

        # Kısmi kâr: hedefin yarısı (hedef yoksa %5) kısmi kâr bölgesidir.
        partial_price = None
        if target and float(target) > entry_price:
            partial_price = round(entry_price + (float(target) - entry_price) * 0.5, 4)
        else:
            pp = float(risk.get("partial_profit_pct", 0.05) or 0)
            if pp > 0:
                partial_price = round(entry_price * (1 + pp), 4)
        partial_take = bool(
            partial_price is not None and not p.get("partial_taken")
            and price >= partial_price)
        if partial_take and action == "TUT":
            reasons.append(i18n.m("Kısmi kâr bölgesi ({p0} ₺) aşıldı; yarısını ({p1} adet) kapatmayı değerlendirin.", p0=f"{partial_price:,.2f}", p1=f"{float(p['qty']) / 2:g}"))

        if action == "TUT":
            try:
                from ui.risk_engine import adjust_decision_for_regime, detect_regime

                snap = get_live_snapshot(p["symbol"])
                decision = build_decision(snap, "Dengeli", risk, 0.25)
                decision = adjust_decision_for_regime(decision, detect_regime(p["symbol"]))
                if decision["decision"] == "SAT":
                    action = "SAT"
                    reasons.append(i18n.m("Teknik sinyal SAT yönüne döndü."))
                elif decision["decision"] == "BEKLE":
                    reasons.append(i18n.m("Sinyal zayıfladı (BEKLE); pozisyonu yakından izleyin."))
                if decision.get("regime") in ("Düşüş", "Yüksek oynaklık"):
                    reasons.append(i18n.m("Rejim riski: {p0}.", p0=decision['regime']))
            except Exception:
                reasons.append(i18n.m("Canlı sinyale ulaşılamadı; fiyat ve KAP'ı manuel kontrol edin."))

        if pnl_pct > 0 and action == "TUT":
            reasons.append(i18n.m("Kâr %{p0}; hedefe ulaşıldığında satışı değerlendirin.", p0=f"{pnl_pct:+.2f}"))
        elif pnl_pct < 0 and action == "TUT":
            reasons.append(i18n.m("Zarar %{p0}; stop disiplinini koruyun.", p0=f"{pnl_pct:+.2f}"))

        results.append({
            **p,
            "current_price": round(price, 4),
            "pnl_pct": round(pnl_pct, 2),
            "pnl_amount": round(pnl_amount, 2),
            "action": action,
            "reasons": reasons,
            "peak_price": round(peak, 4),
            "trailing_stop": trailing_stop,
            "breakeven_price": round(breakeven_price, 4),
            "breakeven_stop": (round(max(float(stop or 0), breakeven_price), 4)
                               if breakeven_active else None),
            "partial_price": partial_price,
            "partial_take": partial_take,
            "partial_qty": (round(float(p["qty"]) / 2, 8) if partial_take
                            else float(p.get("partial_qty") or 0.0)),
            "source": quote.get("source", "—") if quote else "—",
            "session": quote.get("session", "—") if quote else "—",
        })
    if peak_updated:
        save_positions(username, positions)
    return results


def partial_close_position(
    username: str, position_id: str, exit_price: float, reason: str,
    qty: float | None = None, settings: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Pozisyonun bir kısmını kurgusal olarak sat (kâr realizasyonu).

    Varsayılan miktar kalan pozisyonun yarısıdır. Motor kalan adedi, kısmi
    kâr birikimini ve tekrar korumasını tek kaynakta günceller.
    """
    positions = load_positions(username)
    target = next((p for p in positions if p.get("id") == position_id), None)
    if not target:
        return None
    try:
        price_f = float(exit_price)
        remaining = float(target.get("qty") or 0)
        qty_f = round(remaining / 2, 8) if qty is None else float(qty)
    except (TypeError, ValueError) as exc:
        raise ValueError("Kısmi satış miktarı/fiyatı sayısal olmalı") from exc
    if not (price_f > 0) or not (0 < qty_f < remaining):
        raise ValueError("Kısmi satış miktarı kalan pozisyondan küçük ve pozitif olmalı")
    motor = _motor()
    if not hasattr(motor, "kismi_kapat"):
        raise ValueError("Paper motoru kısmi satışı desteklemiyor")
    sonuc = motor.kismi_kapat(username, position_id, qty_f, price_f, reason)
    if sonuc is None:
        return None
    if not sonuc.get("ok"):
        raise ValueError(str(sonuc.get("mesaj") or sonuc.get("reason_code")))
    record = {
        "time": auth._now(), "type": "PAPER_KISMI_SAT", "partial": True,
        "symbol": sonuc.get("symbol") or target.get("symbol"),
        "entry": sonuc.get("entry", target.get("entry_price")),
        "exit": sonuc.get("exit", round(price_f, 4)),
        "qty": sonuc.get("qty", qty_f),
        "remaining_qty": sonuc.get("remaining_qty"),
        "pnl_pct": sonuc.get("pnl_pct", 0.0),
        "pnl_amount": sonuc.get("pnl_amount", 0.0),
        "partial_profit": sonuc.get("partial_profit", 0.0),
        "reason": reason,
        "confidence": target.get("confidence", 0),
        "entry_signal": target.get("reason", ""),
    }
    auth.append_history(username, record)
    return record


def auto_partial_takes(
    username: str, settings: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Kısmi kâr bölgesine ulaşan TUT pozisyonlarının yarısını otomatik sat.

    Yalnız `action == "TUT"` ve `partial_take` olan pozisyonlar işlenir; stop,
    hedef veya başabaş gibi tam SAT sinyali varsa tam kapanış yolu kullanılır.
    Hata tek pozisyonu etkiler, diğer pozisyonlar değerlendirilmeye devam eder.
    """
    taken: list[dict[str, Any]] = []
    for row in evaluate(username, settings):
        if row.get("action") != "TUT" or not row.get("partial_take"):
            continue
        price = float(row.get("current_price") or 0)
        qty = float(row.get("partial_qty") or 0)
        if price <= 0 or qty <= 0:
            continue
        try:
            rec = partial_close_position(
                username, str(row.get("id")), price,
                "Kısmi kâr otomatik (%50)", qty=qty, settings=settings,
            )
        except Exception as exc:
            reasons = row.setdefault("reasons", [])
            if isinstance(reasons, list):
                reasons.append(f"Otomatik kısmi kâr alınamadı: {type(exc).__name__}")
            continue
        if rec:
            taken.append(rec)
    return taken
