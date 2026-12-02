# -*- coding: utf-8 -*-
"""İZLEME LİSTESİ + FİYAT ALARMI — kullanıcıya özel, iki cihazda aynı.

IBKR/TradingView karşılaştırmasından gelen eksik: izleme listesi ve eşik
alarmları cihazlar arasında senkron olmalı. Burada durum KULLANICI adı altında
diskte tutulur; aynı hesapla giriş yapan PC ve telefon aynı listeyi görür.
Harici bildirim/API anahtarı YOK; alarm yalnızca uygulama içinde gösterilir.
Gerçek emir YOK, NO-GO korunur.
"""
from __future__ import annotations

import json
import math
import os
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from threading import RLock
from typing import Any

from ui import auth

STATE_FILE = Path(auth.USERS_DIR) / "watch_alerts.json"
MAX_ITEMS = 100
_LOCK = RLock()  # ::DEV132 aynı süreçteki oturumlar
_LOCK_PATH = Path(auth.USERS_DIR) / "watch_alerts.lock"  # ::DEV144 süreçler arası


@contextmanager
def _cross_lock():
    """Süreçler arası yazma kilidi (backend + Streamlit aynı dosyaya yazıyor)."""
    with _LOCK:
        fd = None
        deadline = time.time() + 8.0
        while fd is None:
            try:
                fd = os.open(_LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except OSError:
                # Windows O_EXCL çakışması PermissionError olarak da gelir.
                try:
                    # Bayat eşik (5 sn) bekleme süresinden (8 sn) kısa olmalı.
                    if time.time() - _LOCK_PATH.stat().st_mtime > 5:
                        _LOCK_PATH.unlink()  # çöken süreçten kalan kilit
                except OSError:
                    pass
                if time.time() > deadline:
                    # ::DEV144 REVİZYON — kilit alınamazsa yazma reddedilir.
                    raise RuntimeError("watch_alerts: yazma kilidi alınamadı")
                time.sleep(0.01)
        try:
            yield
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    _LOCK_PATH.unlink()
                except OSError:
                    pass


def _locked(fn):
    def wrapper(*args, **kwargs):
        with _cross_lock():
            return fn(*args, **kwargs)

    wrapper.__name__ = fn.__name__
    return wrapper


def _all() -> dict[str, Any]:
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(data: dict[str, Any]) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                          encoding="utf-8")


def _key(user: Any) -> str:
    return str(user or "anon").strip().lower() or "anon"


def _record(data: dict[str, Any], user: Any) -> dict[str, Any]:
    row = data.get(_key(user))
    if not isinstance(row, dict):
        row = {"symbols": [], "alerts": []}
    row.setdefault("symbols", [])
    row.setdefault("alerts", [])
    return row


def snapshot(user: Any) -> dict[str, Any]:
    row = _record(_all(), user)
    return {"ok": True, "symbols": list(row["symbols"]),
            "alerts": list(row["alerts"]), "user": _key(user),
            "go": False, "verdict": "NO-GO", "live_allowed": False}


@_locked
def add_symbol(user: Any, symbol: str) -> dict[str, Any]:
    sym = str(symbol or "").strip().upper()
    if not sym or len(sym) > 24:
        return snapshot(user)
    data = _all()
    row = _record(data, user)
    if sym not in row["symbols"]:
        row["symbols"].append(sym)
        row["symbols"] = row["symbols"][-MAX_ITEMS:]
        data[_key(user)] = row
        _save(data)
    return snapshot(user)


def validate(symbol: Any, direction: Any, threshold: Any) -> tuple[bool, str]:
    """::DEV118 — alarm girişini kullanıcıya sade Türkçe doğrular."""
    sym = str(symbol or "").strip().upper()
    direc = str(direction or "").strip().lower()
    try:
        value = float(threshold)
    except (TypeError, ValueError):
        return False, "Lütfen geçerli bir eşik fiyatı yazın."
    if not sym:
        return False, "Lütfen bir varlık seçin."
    if direc not in ("above", "below"):
        return False, "Lütfen bir koşul seçin."
    if not math.isfinite(value) or value <= 0:
        return False, "Eşik fiyatı sıfırdan büyük olmalı."
    return True, ""


@_locked
def add_alert(user: Any, symbol: str, direction: str,
              threshold: Any) -> dict[str, Any]:
    sym = str(symbol or "").strip().upper()
    direc = str(direction or "").strip().lower()
    try:
        value = float(threshold)
    except (TypeError, ValueError):
        return snapshot(user)
    if not sym or direc not in ("above", "below") or not math.isfinite(value) or value <= 0:
        return snapshot(user)
    data = _all()
    row = _record(data, user)
    row["alerts"].append({
        # ::DEV128 — aynı saniyede eklenen alarmların ID'si çakışmasın.
        "id": f"{int(time.time())}-{sym}-{uuid.uuid4().hex[:6]}",
        "symbol": sym, "direction": direc, "threshold": value,
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"), "triggered": False,
    })
    row["alerts"] = row["alerts"][-MAX_ITEMS:]
    data[_key(user)] = row
    _save(data)
    return snapshot(user)


def history(user: Any, limit: int = 50) -> list[dict[str, Any]]:
    """Tetiklenmiş alarmların geçmişi (yeni → eski)."""
    rows = [a for a in _record(_all(), user)["alerts"] if a.get("triggered")]
    rows.sort(key=lambda a: str(a.get("fired_at") or ""), reverse=True)
    return rows[:max(1, min(int(limit), 200))]


def to_csv(user: Any) -> str:
    """Geçmişi CSV olarak verir; para/hassas veri YOK."""
    import csv
    import io

    buf = io.StringIO()
    writer = csv.writer(buf)
    # ::DEV130 — kullanıcıya inen CSV Türkçe başlıklı (teknik adlar denetimde).
    writer.writerow(["Varlık", "Koşul", "Eşik", "Oluşturulma", "Tetiklenme",
                     "Gerçekleşen fiyat"])
    for a in history(user, 200):
        writer.writerow([a.get("symbol", ""), a.get("direction", ""),
                         a.get("threshold", ""), a.get("created", ""),
                         a.get("fired_at", ""), a.get("fired_price", "")])
    # ::DEV131 — BOM olmadan Windows Excel Türkçe karakterleri yanlış gösterir.
    return "\ufeff" + buf.getvalue()


@_locked
def remove_symbol(user: Any, symbol: str) -> dict[str, Any]:
    data = _all()
    row = _record(data, user)
    sym = str(symbol or "").strip().upper()
    row["symbols"] = [s for s in row["symbols"] if s != sym]
    row["alerts"] = [a for a in row["alerts"]
                     if str(a.get("symbol") or "").upper() != sym]
    data[_key(user)] = row
    _save(data)
    return snapshot(user)


@_locked
def remove_alert(user: Any, alert_id: str) -> dict[str, Any]:
    data = _all()
    row = _record(data, user)
    row["alerts"] = [a for a in row["alerts"]
                     if str(a.get("id") or "") != str(alert_id or "")]
    data[_key(user)] = row
    _save(data)
    return snapshot(user)


@_locked
def update_alert(user: Any, alert_id: str, threshold: Any) -> dict[str, Any]:
    """::DEV125 — eşiği günceller ve alarmı yeniden silahlandırır.

    Kullanıcı yalnızca KENDİ kaydındaki id'yi değiştirebilir (IDOR koruması).
    """
    data = _all()
    row = _record(data, user)
    try:
        value = float(threshold)
    except (TypeError, ValueError):
        return snapshot(user)
    if not math.isfinite(value) or value <= 0:
        return snapshot(user)
    changed = False
    for alert in row["alerts"]:
        if str(alert.get("id") or "") == str(alert_id or ""):
            alert["threshold"] = value
            alert["triggered"] = False
            alert.pop("fired_at", None)
            alert.pop("fired_price", None)
            changed = True
    if changed:
        data[_key(user)] = row
        _save(data)
    return snapshot(user)


@_locked
def clear_triggered(user: Any) -> dict[str, Any]:
    """Tetiklenmiş alarmları temizler; bekleyenler korunur (fail-closed)."""
    data = _all()
    row = _record(data, user)
    row["alerts"] = [a for a in row["alerts"] if not a.get("triggered")]
    data[_key(user)] = row
    _save(data)
    return snapshot(user)


def evaluate(user: Any, prices: dict[str, Any]) -> list[dict[str, Any]]:
    """Fiyatları alarm eşikleriyle karşılaştır; tetiklenenleri işaretler.

    ::DEV132 — read-modify-write atomik; çok oturumlu tetiklemede kayıp yok.
    """
    with _cross_lock():
        data = _all()
        row = _record(data, user)
        fired: list[dict[str, Any]] = []
        changed = False
        for alert in row["alerts"]:
            raw = prices.get(str(alert.get("symbol") or ""))
            try:
                price = float(raw)
            except (TypeError, ValueError):
                continue
            if not math.isfinite(price) or price <= 0 or alert.get("triggered"):
                continue
            threshold = float(alert.get("threshold", 0))
            hit = (price >= threshold if alert.get("direction") == "above"
                   else price <= threshold)
            if hit:
                alert["triggered"] = True
                alert["fired_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                alert["fired_price"] = price  # ::DEV126 tetikleyen fiyat
                fired.append(dict(alert))
                changed = True
        if changed:
            data[_key(user)] = row
            _save(data)
        return fired
