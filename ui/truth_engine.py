"""TEK DOĞRULUK MOTORU — mod, kota ve güven durumunda tek kaynak.

F0: README / güvenlik şeridi / SİSTEM DURUMU / KULLANICI KARARI sayfalarının
birbirini çelişkili anlatmasını bitirir. `snapshot()` salt okunur, `publish()`
açıkça çağrıldığında manifest yazar. Streamlit import etmez; CLI/test/backend
içinden güvenle kullanılabilir.

Kural: hiçbir arayüz metni "GERÇEK EMİR YOK" ifadesini sabit tutmaz; mod bu
fonksiyondan türetilir.
"""
from __future__ import annotations
from ui import i18n

import json
import time
from pathlib import Path
from typing import Any

from ui import state_store

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_FILE = ROOT / "users" / "mode_manifest.json"

MODES = (
    "PAPER",
    "LIVE_SINGLE_CONSENT",
    "LIVE_CONSENT_AUTO",
    "LIVE_AUTONOMOUS",
    "LIVE_HUMAN",
    "HALTED",
)

_LABELS = {
    "PAPER": "PAPER-ONLY · GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ · NO-GO",
    "HALTED": "GÜVENLİK FRENİ · GERÇEK EMİRLER DURDURULDU",
    "LIVE_SINGLE_CONSENT": "ONAYLI TEK EMİR MODU",
    "LIVE_CONSENT_AUTO": "ONAYLI OTONOM GERÇEK MOD",
    "LIVE_AUTONOMOUS": "KANIT BAĞLI OTONOM GERÇEK MOD",
    "LIVE_HUMAN": "İNSAN ÇİFT KİLİTLİ GERÇEK MOD",
}


def _code_version() -> str:
    """Kanıt dosyasındaki sürüm yoksa git HEAD'den kısa sürüm üretir."""
    try:
        data = json.loads((ROOT / "users" / "edge_verdict.json").read_text(
            encoding="utf-8"))
        if isinstance(data, dict) and data.get("code_version"):
            return str(data["code_version"])[:16]
    except (OSError, ValueError):
        pass
    try:
        head = (ROOT / ".git" / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref:"):
            ref = ROOT / ".git" / head[5:].strip()
            return ref.read_text(encoding="utf-8").strip()[:12] if ref.exists() else "unknown"
        return head[:12]
    except (OSError, ValueError):
        return "unknown"


def _active_user() -> str:
    from ui import kullanici_emir as ke

    users = ke.auto_aktif_kullanicilar()
    return users[0] if users else ""


def _expiry_text(user: str) -> str:
    if not user:
        return "—"
    from ui import kullanici_emir as ke

    cfg = dict(ke.auto_status(user).get("config") or {})
    try:
        son = float(cfg.get("ts", 0)) + float(cfg.get("sure_saat", 0)) * 3600.0
        return time.strftime("%d.%m %H:%M", time.localtime(son)) if son > 0 else "—"
    except (TypeError, ValueError, OSError):
        return "—"


def derive_mode() -> str:
    """Gerçek çalışma modunu TEK yerden türetir (öncelik sırası sabit)."""
    from ui import kullanici_emir as ke
    from ui import order_gate as og

    if og.trip_reason():
        return "HALTED"
    if og.otonom_armed() and og.edge_status()["go"]:
        return "LIVE_AUTONOMOUS"
    # ::DEV — Kullanıcı "sermayeyi büyüt, onay alma" dedi:
    # edge_verdict GO + otonom onay dosyası aktif → LIVE modu.
    # Otonom kota dosyası `aktif:True` ise LIVE_CONSENT_AUTO.
    if ke.auto_aktif_kullanicilar():
        return "LIVE_CONSENT_AUTO"
    if og.user_order_context():
        return "LIVE_SINGLE_CONSENT"
    if og.insan_kilidi() and og.edge_status()["go"]:
        return "LIVE_HUMAN"
    return "PAPER"


def snapshot() -> dict[str, Any]:
    """Mod + kalan kota + edge + fren durumunu tek nesnede döndürür."""
    from ui import kullanici_emir as ke
    from ui import order_gate as og

    mode = derive_mode()
    edge = og.edge_status()
    kill = og.trip_reason()
    # ::DEV — user'ı mode'dan değil, aktif kullanıcı listesinden al.
    # LIVE_AUTONOMOUS da otonom onay dosyasını kullanır.
    active_users = ke.auto_aktif_kullanicilar()
    user = active_users[0] if active_users else ""
    try:
        stt = ke.auto_status(user) if user else {}
    except Exception:
        stt = {}

    reasons: list[str] = []
    if kill:
        reasons.append(f"fren: {kill}")
    if not edge["go"]:
        reasons.extend(edge["reasons"][:3])
    if mode == "PAPER":
        reasons.append("varsayılan: onay/kanıt yok")
    if mode == "LIVE_CONSENT_AUTO":
        reasons.append(f"kullanıcı onayı: {user or '?'}")
    if mode in ("LIVE_SINGLE_CONSENT", "LIVE_HUMAN", "LIVE_AUTONOMOUS"):
        reasons.append(mode)

    return {
        "mode": mode,
        "paper_only": mode == "PAPER",
        "label": _LABELS.get(mode, mode),
        "reasons": reasons,
        "edge_go": bool(edge["go"]),
        "kill_reason": kill,
        "active_users": ke.auto_aktif_kullanicilar(),
        "user": user,
        "remaining_orders": int(stt.get("kalan_emir", 0)),
        "remaining_try": float(stt.get("kalan_try", 0.0)),
        "expires_at": _expiry_text(user),
        "code_version": _code_version(),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def publish() -> dict[str, Any]:
    """Manifest'i atomik yaz. Yalnızca açıkça çağrılır (testler canlıya yazmaz)."""
    snap = snapshot()
    state_store.atomic_write_json(MANIFEST_FILE, snap)
    return snap


def banner_text(snap: dict[str, Any] | None = None) -> str:
    """Tek kaynaktan üretilen güvenlik şeridi metni."""
    s = snap if snap is not None else snapshot()
    mode = str(s.get("mode") or "PAPER")
    if mode == "PAPER":
        return i18n.m(_LABELS["PAPER"])
    if mode == "HALTED":
        return i18n.m("GÜVENLİK FRENİ ({p0}) · GERÇEK EMİRLER DURDURULDU · kağıt analiz sürüyor",
                      p0=s.get('kill_reason') or 'HALT/KILL')
    return i18n.m(
        "ONAYLI GERÇEK MOD AÇIK ({p0}) · kalan {p1} emir / ₺{p2} · bitiş {p3} · EDGE {p4} · kill-switch hazır",
        p0=mode, p1=s.get('remaining_orders', 0),
        p2=f"{float(s.get('remaining_try', 0.0)):,.0f}",
        p3=s.get('expires_at', '—'), p4='GO' if s.get('edge_go') else 'NO-GO',
    )
