"""MUTABAKAT — karar defteri ile paper ledger arasında tutarlılık.

Meta ::ONAY3 ile onaylandı. Kaynak: QuantMatrix go-live checklist
("startup reconciliation, end-of-day reconciliation").

Bu modül YALNIZCA okur; deftere yazmaz, emir göndermez. tutarsızlık varsa
NO-GO güçlenir; tutarlılık GO kanıtı DEĞİLDİR.
"""

from __future__ import annotations

import itertools
import json
import time
from pathlib import Path
from typing import Any

from ui import auth

USERS = Path(auth.USERS_DIR)
DECISIONS = USERS / "decision_ledger.jsonl"
PAPER = USERS / "paper_forward.jsonl"
OBSERVATIONS = USERS / "paper_observations.jsonl"
STATE = USERS / "reconciliation_gate_state.json"
STRIKE_LIMIT = 2
NOTIFY_KEY = "reconciliation_drift"


def _read(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict):
            out.append(obj)
    return out


def _ids(rows: list[dict[str, Any]]) -> set[str]:
    return {str(r.get("id", "")) for r in rows if r.get("id")}


def reconcile(*, decisions: Any = None, paper: Any = None,
              observations: Any = None) -> dict[str, Any]:
    d = list(decisions if decisions is not None else _read(DECISIONS))
    p = list(paper if paper is not None else _read(PAPER))
    o = list(observations if observations is not None else _read(OBSERVATIONS))

    problems: list[str] = []
    d_ids, p_ids = _ids(d), _ids(p)
    if len(d_ids) != len(d):
        problems.append("karar_defteri:duplicate_id")
    if len(p_ids) != len(p):
        problems.append("paper_ledger:duplicate_id")

    # paper işlemi varsa karar kanıtı olmalı (eşleşen id veya zaman penceresi)
    orphan_trades = [x for x in p if str(x.get("id", "")) not in d_ids]
    if orphan_trades:
        problems.append(f"paper_islemi_kararsiz:{len(orphan_trades)}")

    # gözlem sayısı paper işlem sayısından az olamaz (akış mantığı)
    if len(o) < len(p):
        problems.append(f"gozlem_paper_dan_az:{len(o)}<{len(p)}")

    # zaman sırası
    for name, rows in (("karar", d), ("paper", p)):
        ts = [float(r.get("ts", 0) or 0) for r in rows]
        if any(b < a for a, b in itertools.pairwise(ts)):
            problems.append(f"{name}:zaman_sirasi_bozuk")

    clean = not problems
    return {"ok": True, "clean": clean,
            "decisions": len(d), "paper_trades": len(p), "observations": len(o),
            "orphan_trades": len(orphan_trades), "problems": problems,
            "verdict": "NO-GO",
            "reason": ("mutabakat tutarlılık denetimidir; temiz sonuç GO kanıtı değil, "
                       "NO-GO korunur"),
            "live_allowed": False}


def startup_check(**kw: Any) -> dict[str, Any]:
    return reconcile(**kw)


def eod_check(**kw: Any) -> dict[str, Any]:
    return reconcile(**kw)


def _durum_oku() -> dict[str, Any]:
    """Kalıcı iki-vuruş durumu; bozuk/eksik dosya fail-closed işaretlenir."""
    try:
        ham = json.loads(STATE.read_text(encoding="utf-8"))
        if isinstance(ham, dict):
            return ham
        return {"bozuk": True, "blocked": True}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError, TypeError):
        return {"bozuk": True, "blocked": True}


def _durum_yaz(d: dict[str, Any]) -> None:
    from ui import state_store

    state_store.atomic_write_json(STATE, d)


def _bildir(mesaj: str, onem: str = "kritik", anahtar: str = NOTIFY_KEY) -> dict[str, Any]:
    try:
        from ui import bildirimler

        return bildirimler.gonder("mutabakat", mesaj, onem=onem, anahtar=anahtar)
    except Exception:
        return {}


def check_and_record(**kw: Any) -> dict[str, Any]:
    """Periyodik/açılış mutabakatı: iki ardışık farkta yeni giriş kilidi.

    Tek kontrolde fark geçici sayılır; kilit yoktur. İkinci ardışık farkta
    kilit kapanır ve bildirim üretilir. Temiz kontrol sayacı sıfırlar ve
    kilidi açar. Durum okunamazsa fail-closed kilitli kalır.
    """
    onceki = _durum_oku()
    try:
        r = reconcile(**kw)
        drift = not bool(r.get("clean"))
        problems = list(r.get("problems") or [])
    except Exception as exc:
        r = {"clean": False, "problems": [f"reconcile_error:{type(exc).__name__}"],
             "decisions": 0, "paper_trades": 0, "observations": 0,
             "orphan_trades": 0}
        drift, problems = True, list(r["problems"])
    if drift:
        strikes = min(int(onceki.get("strikes") or 0) + 1, STRIKE_LIMIT)
        blocked = bool(onceki.get("blocked")) or strikes >= STRIKE_LIMIT
        bildirim: dict[str, Any] = {}
        if blocked:
            bildirim = _bildir(
                f"Mutabakat {strikes} ardışık kontrolde farklı: "
                f"{', '.join(problems[:3]) or 'bilinmeyen'} — yeni giriş durdu.")
        durum = {"ok": True, "clean": False, "drift": True,
                 "strikes": strikes, "strike_limit": STRIKE_LIMIT,
                 "blocked": blocked, "problems": problems,
                 "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "live_allowed": False, "verdict": "NO-GO"}
    else:
        was_blocked = bool(onceki.get("blocked"))
        durum = {"ok": True, "clean": True, "drift": False,
                 "strikes": 0, "strike_limit": STRIKE_LIMIT,
                 "blocked": False, "problems": [],
                 "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "live_allowed": False, "verdict": "NO-GO"}
        bildirim = {}
        if was_blocked:
            bildirim = _bildir("Mutabakat farkı geçti — yeni giriş kilidi açıldı.",
                               onem="bilgi", anahtar="reconciliation_recovered")
    _durum_yaz(durum)
    sonuc = dict(r)
    sonuc.update({k: durum[k] for k in ("clean", "drift", "strikes", "blocked",
                                        "strike_limit", "problems", "at")})
    sonuc["bildirim"] = bool(bildirim)
    return sonuc


def entry_gate() -> tuple[bool, str]:
    """Yeni giriş için kilit durumu. Eksik dosya: henüz kontrol yok (serbest).

    Bozuk/okunamayan durum fail-closed kilitlidir.
    """
    if not STATE.exists():
        return True, "no_check_yet"
    durum = _durum_oku()
    if durum.get("bozuk"):
        return False, "reconciliation_state_unreadable"
    if durum.get("blocked") is True:
        return False, "reconciliation_drift"
    return True, "ok"


def audit(**kw: Any) -> dict[str, Any]:
    r = reconcile(**kw)
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "clean": r["clean"], "problems": r["problems"],
            "decisions": r["decisions"], "paper_trades": r["paper_trades"],
            "orphan_trades": r["orphan_trades"], "observations": r["observations"],
            "reason": r["reason"], "live_allowed": False}
