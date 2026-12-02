"""
MERKEZİ EMİR KAPISI — GERÇEK PARA EMİRLERİNİ VARSAYILAN OLARAK ENGELLER.

Bu modül projenin TEK emir kapısıdır. Tüm aracı kurum/borsa yazma istekleri
(ALIM, SATIM, İPTAL, değiştirme) buradan geçmek zorundadır. Aşağıdaki
kaynaklardan BİRİ açık değilse hiçbir emir ağa çıkmaz:

    1) config.yaml -> security.allow_real_orders: true
       VE ortam değişkeni HSC_ALLOW_REAL_ORDERS=YES (insan yolu)
    2) users/otonom_yetki.json -> makine tarafından kanıta bağlı arme edilmiş
       otonom yetki (ui/otonom_yetki.py; insan tıklaması YOK)

Üçüncü ve her zaman üstün otorite: kill-switch / HALT. Bunlar varsa hiçbir
yol emir geçirmez. Yalnızca okuma istekleri (bakiye, fiyat, mum, emir
sorgulama) serbesttir; sistem analiz/fiyat takibi yapmaya devam eder.

ÖNEMLİ: Bu dosya hiçbir ui.* modülünü import etmez — döngüsel import yoktur.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import time
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = ROOT / "config.yaml"
# Edge kanıtı dosyası — ui/trial_ledger.py + Strateji laboratuvarı tarafından
# üretilir. YOKSA veya bozuksa FAIL-CLOSED (NO-GO) sayılır.
EDGE_FILE = ROOT / "users" / "edge_verdict.json"
# ::DEV — OTONOM YETKİ: kanıta bağlı öz-yetkilendirme dosyaları.
# ui/otonom_yetki.py yazar; burada yalnızca okunur (döngüsel import yok).
OTONOM_FILE = ROOT / "users" / "otonom_yetki.json"
OTONOM_DENETIM_FILE = ROOT / "users" / "otonom_denetim.json"
# ::DEV86 — kill-switch / HALT dosyaları (ui.kill_switch import EDİLMEZ; döngü yok).
KILL_FILE = ROOT / "users" / "KILL_SWITCH"
LEGACY_KILL_FILES = (ROOT / "users" / "STOP", ROOT / "users" / "TR_SCALPER_STOP")
HALT_FILE = ROOT / "users" / "HALT_STATE"
EDGE_THRESHOLDS = {
    "dsr_min": 0.95,
    "pbo_max": 0.10,
    "oos_expectancy_min": 0.0,
    "min_trades": 30,
    "max_drawdown_pct": 20.0,
}

# ::DEV233 — KULLANICI ONAYLI TEK EMIR.
# Varsayılan DEĞİŞMEZ: paper-only, edge şart, çift kilit. Yalnızca kullanıcının
# açık eylemi (ifade + risk onayları) bu tek kullanımlık izni armar.
# Kill-switch/HALT her zaman üstünlük sağlar; onay süresi dolmazsa geçersizdir.
_USER_ORDER: dict[str, Any] | None = None
USER_ORDER_MAX_TRY = 10000.0   # üst teknik tavan; kullanıcı limiti ayrıca uygulanır
USER_ORDER_TTL_SEC = 900.0


def arm_user_order(*, symbol: str, side: str, qty: float,
                   notional_try: float, phrase_ok: bool,
                   ack_ok: bool) -> tuple[bool, str]:
    """Kullanıcı onayıyla TEK emirlik izin. Kalıcı kilitleri değiştirmez."""
    global _USER_ORDER
    if not phrase_ok or not ack_ok:
        return False, "Onay ifadesi veya risk onayları eksik"
    if side not in ("BUY", "SELL"):
        return False, "Yön yalnızca AL veya SAT olabilir"
    if qty <= 0 or notional_try <= 0:
        return False, "Miktar geçersiz"
    # Satışta üst tavan UYGULANMAZ: büyüyen pozisyonun satışı engellenmesin.
    if side == "BUY" and notional_try > USER_ORDER_MAX_TRY:
        return False, f"Kullanıcı emir limiti aşıldı (≤ {USER_ORDER_MAX_TRY:.0f} ₺)"
    if trip_reason():
        return False, "Kill-switch / HALT aktif"
    _USER_ORDER = {
        "symbol": str(symbol), "side": str(side), "qty": float(qty),
        "notional_try": float(notional_try),
        "expires": time.time() + USER_ORDER_TTL_SEC,
    }
    return True, "Tek emir onaylandı (15 dk, tek kullanımlık)"


def user_order_context() -> dict[str, Any] | None:
    return dict(_USER_ORDER) if _USER_ORDER else None


def clear_user_order() -> None:
    global _USER_ORDER
    _USER_ORDER = None

# Yazma/emir yolları. Bunlardan biri bir POST/PUT/DELETE/PATCH isteğinde
# görülürse emir sayılır ve kapı kontrolü uygulanır.
_ORDER_MARKERS = (
    "/orders", "/order", "/order/", "/orders/",
    "/open/v1/order", "/api/v3/order", "/v2/order",
)
# Para hareketi doğurabilecek DİĞER yollar — bunlar da çift kilit + edge ister.
_FUND_MARKERS = (
    "/withdraw", "/withdrawal", "/transfer", "/payout",
    "/payment", "/redeem", "/trade",
)
# Yazma yöntemiyle çağrılan ama SALT OKUMA/ABONELİK olan_endpoint'ler.
# Bunlar dışındaki tüm write istekleri DEFAULT-DENY.
_READONLY_WRITE_PATHS = (
    "/open/v1/user-listen-token", "/open/v1/stream", "/open/v1/user-stream",
)
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

BLOCK_MESSAGE = (
    "GERÇEK PARA EMİRİ ENGELLENDİ (paper-only): "
    "config.yaml -> security.allow_real_orders=false veya "
    "HSC_ALLOW_REAL_ORDERS=YES ortam değişkeni ayarlı değil."
)


def _config_flag() -> bool:
    """config.yaml içindeki güvenli anahtarı okur; hata varsa KAPALı kabul eder."""
    try:
        data: Any = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8")) or {}
        return bool((data.get("security") or {}).get("allow_real_orders", False))
    except Exception:
        return False


def _dosya_sha(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _otonom_state() -> dict[str, Any]:
    """Otonom yetki dosyasını oku (bozuk/eksik → boş = kapalı)."""
    try:
        value = json.loads(OTONOM_FILE.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _edge_data() -> dict[str, Any]:
    """edge_verdict.json içeriğini okur (bozuk/yok → boş = fail-closed)."""
    try:
        loaded = json.loads(EDGE_FILE.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, ValueError):
        return {}


def otonom_armed() -> bool:
    """Otonom yetki ŞU AN geçerli mi? Kanıt dosyasına SHA256 ile bağlıdır.

    ::DEV — fail-closed: yetki yalnızca MAKİNE DENETİMİ'ni (taze, aynı kod
    sürümü, hash-ilişkilendirilmiş) geçtiğinde kabul edilir. Dosyadaki `armed`
    tek başına yetmez — kanıt düşmüşse/çatışmalıysa kapı KAPALI kalır.
    """
    st = _otonom_state()
    if st.get("armed") is not True or str(st.get("verdict")) != "GO":
        return False
    try:
        if float(st.get("expires") or 0) <= time.time():
            return False
    except (TypeError, ValueError):
        return False
    kanit = str(st.get("edge_sha256") or "")
    if not (kanit and kanit == _dosya_sha(EDGE_FILE)):
        return False
    # Kademe C (kâr merkezli keşif) portföy denetimine BAĞLI DEĞİL; kendi
    # sembol kanıtı + kod sürümü + hash + TTL zinciriyle yetkilidir.
    if str(st.get("kademe") or "") == "C":
        try:
            from ui import trial_ledger

            return str(st.get("code_version") or "") == str(
                trial_ledger.code_version())
        except Exception:
            return False
    # A/B için makine denetimi zorunlu: edge dosyası + 24 saat tazelik + kod.
    data = _edge_data()
    return bool(data) and _makine_denetim_gecti(data)


def _makine_denetim_gecti(data: dict[str, Any]) -> bool:
    """İnsan imzası yerine geçen MAKİNE denetimi — kanıta hash ile bağlı.

    Yetki yalnızca `users/otonom_denetim.json` bu edge dosyasının tam
    SHA256'sı için `ok:true` ürettiyse ve 24 saatten taze ise kabul edilir.
    """
    try:
        st = json.loads(OTONOM_DENETIM_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(st, dict) or st.get("ok") is not True:
        return False
    try:
        if float(st.get("ts") or 0) <= 0:
            return False
        if abs(time.time() - float(st["ts"])) > 24 * 3600:
            return False
    except (TypeError, ValueError):
        return False
    if str(st.get("edge_sha256") or "") != _dosya_sha(EDGE_FILE):
        return False
    if not data.get("code_version"):
        return False
    return str(st.get("code_version") or "") == str(data.get("code_version"))


def allow_real_orders() -> bool:
    """Gerçek emire izin verilip verilmediği — insan çift kilidi VEYA otonom yetki."""
    if _config_flag() and os.environ.get("HSC_ALLOW_REAL_ORDERS", "") == "YES":
        return True
    return otonom_armed()


def insan_kilidi() -> bool:
    """Yalnızca insan yolu (config + ortam) açık mı?"""
    return _config_flag() and os.environ.get("HSC_ALLOW_REAL_ORDERS", "") == "YES"


def is_order_request(method: str, path: str) -> bool:
    """Bu istek para hareketi doğurabilir mi? (writes + fund/order marker)"""
    if str(method or "").upper() not in _WRITE_METHODS:
        return False
    value = str(path or "")
    return any(m in value for m in (_ORDER_MARKERS + _FUND_MARKERS))


def trip_reason() -> str:
    """Kill-switch veya aktif HALT varsa neden döner; yoksa ''.

    Bozuk/okunamayan HALT_STATE fail-closed sayılır (yazma emirleri bloklu).
    """
    for p in (KILL_FILE,) + LEGACY_KILL_FILES:
        try:
            if p.exists():
                return "kill_switch"
        except OSError:
            return "kill_switch"
    try:
        if not HALT_FILE.exists():
            return ""
        data = json.loads(HALT_FILE.read_text(encoding="utf-8"))
        if float(data.get("until", 0)) > time.time():
            return "halt:" + str(data.get("reason") or "")
    except Exception:
        return "halt_state_okunamadı"
    return ""


def guard(method: str, path: str) -> tuple[bool, str]:
    """Tek kontrol noktası. (izin_verildi, engel_nedeni) döndürür.

    - GET/HEAD okuma istekleri serbesttir.
    - Bilinen salt-okuma POST'ları (WS abonelik token'ı) serbesttir.
    - EmIR/PARA yazma istekleri iki anahtar + edge kanıtı ister.
    - Diğer TÜM yazma istekleri DEFAULT-DENY (fail-closed).
    """
    if str(method or "").upper() not in _WRITE_METHODS:
        return True, ""
    value = str(path or "")
    if not is_order_request(method, path):
        if any(p in value for p in _READONLY_WRITE_PATHS):
            return True, ""
        return False, "BİLİNMEYEN YAZMA ENDPOINT'İ ENGELLENDİ (default-deny): " + value[:120]
    # İki kilit + edge'den ÖNCE tek otorite: insan açmış kill-switch / HALT.
    trip = trip_reason()
    if trip:
        return False, f"GERÇEK PARA EMİRİ ENGELLENDİ ({trip}) — elle kaldırılmalı"
    # KULLANICI ONAYLI TEK EMIR: yalnızca kullanıcı armışsa, süresi
    # dolmamışsa ve henüz kullanılmamışsa tek bir emir geçer. Kill-switch
    # yukarıda zaten engellendi. ONEM: varsayılan davranış değişmez.
    if _USER_ORDER is not None:
        if float(_USER_ORDER.get("expires", 0)) > time.time() and not _USER_ORDER.get("used"):
            _USER_ORDER["used"] = True
            return True, "KULLANICI ONAYLI TEK EMIR"
        clear_user_order()
    if not allow_real_orders():
        return False, BLOCK_MESSAGE
    # İki kilit açık olsa BİLE maliyet sonrası edge kanıtı şart.
    edge_ok, edge_why = edge_gate()
    if not edge_ok:
        return False, "GERÇEK PARA EMİRİ ENGELLENDİ (edge kanıtı yok): " + edge_why
    return True, ""


def status() -> dict[str, Any]:
    """Panel/denetim için görünür durum."""
    edge = edge_status()
    trip = trip_reason()
    human = insan_kilidi()
    otonom_st = _otonom_state()
    otonom = otonom_armed()
    # İnsan yolunda edge kanıtı şart. Otonom yolda yetki kendi kanıt/maliyet
    # kapılarını taşır (ui/otonom_yetki.py); burada yalnızca kill/HALT üstündür.
    real = not trip and (otonom or (human and edge["go"]))
    kaynak = ("otonom" if otonom else "insan" if human else "kapalı")
    return {
        "paper_only": not allow_real_orders(),
        "config_flag": _config_flag(),
        "env_flag": os.environ.get("HSC_ALLOW_REAL_ORDERS", "") == "YES",
        "edge_go": edge["go"],
        "kill_switch": trip or False,
        "message": BLOCK_MESSAGE,
        # ::DEV170 REVİZYON — sabit değil, GERÇEK kapı durumundan türetilir.
        "live_allowed": real,
        "go": real,
        "verdict": "GO" if real else "NO-GO",
        "kaynak": kaynak,
        "otonom": {
            "armed": otonom,
            "verdict": otonom_st.get("verdict") if otonom else "NO-GO",
            "kademe": otonom_st.get("kademe") if otonom else "KAPALI",
            "sembol": otonom_st.get("sembol") if otonom else None,
            "expires": otonom_st.get("expires"),
            "son_kontrol": otonom_st.get("last_check_iso"),
        },
    }


def edge_status() -> dict[str, Any]:
    """Edge kanıtı durumunu okur. Eksik/bozuk/herhangi eşik failing = NO-GO."""
    reasons: list[str] = []
    data: dict[str, Any] = {}
    try:
        loaded = json.loads(EDGE_FILE.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            data = loaded
        else:
            reasons.append("edge_verdict.json geçersiz format")
    except Exception:
        reasons.append("edge_verdict.json YOK — maliyet sonrası kanıt üretilmedi")

    if data and data.get("go") is not True:
        reasons.append("edge verdict GO değil")
    # ::DEV180 — edge_verdict.json düz bir dosya; `go` alanı tek başına
    # değiştirilebilir. Kendi kanıt alanlarıyla tutarlı OLMAK ZORUNDA.
    if data:
        failed = data.get("failed_criteria")
        if isinstance(failed, list) and failed:
            reasons.append("verdict kendi failed_criteria listesiyle çelişiyor")
        if data.get("paper_go") is not True:
            reasons.append("paper-forward kanıtı GO değil")
        # ::DEV — OTONOM: insan imzası yerine, aynı kanıt dosyasının SHA256'sına
        # bağlı MAKİNE denetimi kabul edilir (ui/otonom_yetki.makine_denetimi).
        if not (data.get("human_audit_ok") is True
                or _makine_denetim_gecti(data)):
            reasons.append("insan denetimi yok — makine denetimi de onaylamadı")
    measured_keys = {
        "dsr_min": "dsr", "pbo_max": "pbo",
        "oos_expectancy_min": "oos_expectancy",
        "min_trades": "trades", "max_drawdown_pct": "max_drawdown_pct",
    }
    for key, limit in EDGE_THRESHOLDS.items():
        label = {
            "dsr_min": "DSR", "pbo_max": "PBO",
            "oos_expectancy_min": "OOS net expectancy",
            "min_trades": "işlem sayısı", "max_drawdown_pct": "maks drawdown",
        }[key]
        value = data.get(measured_keys[key])
        try:
            v = float(value)
        except (TypeError, ValueError):
            reasons.append(f"{label} eksik/geçersiz")
            continue
        # NaN/Inf json.loads ile gelebilir; TÜM karşılaştırmalar True/False döndürür.
        if not math.isfinite(v):
            reasons.append(f"{label} sonlu değil (NaN/Inf) — fail-closed")
            continue
        if key.endswith("_min"):
            if v < limit:
                reasons.append(f"{label} {v:.3f} < {limit} eşiği")
        elif key.endswith("_max"):
            # compute_verdict ile aynı sınır davranışı: >= limit RED.
            if v >= limit:
                reasons.append(f"{label} {v:.3f} ≥ {limit} eşiği")
        elif key == "min_trades":
            if v < limit:
                reasons.append(f"{label} {int(v)} < {int(limit)} eşiği")
        elif key == "max_drawdown_pct":
            if abs(v) > limit:
                reasons.append(f"{label} %{abs(v):.1f} > %{limit:.0f} eşiği")

    # Kanıt tazeliği ve izlenebilirlik — eski verdict asla kalıcı GO vermez.
    try:
        import datetime as _dt

        ts = _dt.datetime.fromisoformat(str(data.get("measured_at", "")))
        # ::DEV179 — saat dilimi bilgisiyle gelen damgalar da doğru okunur;
        # karşılaştırma aynı tz bilgisiyle yapılmazsa TypeError → yanlış RED.
        now = _dt.datetime.now(ts.tzinfo) if ts.tzinfo is not None \
            else _dt.datetime.now()
        age_h = (now - ts).total_seconds() / 3600
        if age_h < -1.0:  # ::DEV179 gelecek tarihli kanıt asla taze sayılmaz
            reasons.append("edge kanıtı gelecek tarihli — fail-closed")
        elif age_h > 168:  # 7 gün
            reasons.append(f"edge kanıtı {age_h:.0f} saat önce — bayat")
    except Exception:
        reasons.append("measured_at eksik/geçersiz")
    if not data.get("code_version"):
        reasons.append("code_version eksik — hangi kodla üretildiği belirsiz")

    return {
        "go": not reasons,
        "reasons": reasons,
        "thresholds": dict(EDGE_THRESHOLDS),
        "data": data,
    }


def edge_gate() -> tuple[bool, str]:
    """Emir öncesi EDGE kontrolü: kanıt yoksa NO-GO (fail-closed)."""
    st = edge_status()
    if st["go"]:
        return True, "edge kanıtı var ✅"
    return False, "EDGE YOK: " + "; ".join(st["reasons"][:4])
