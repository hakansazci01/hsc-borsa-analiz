"""RUNTIME KÂR DİSİPLİNİ — çevrim filtresi, bileşik boyut, durum raporu.

HARD RULES:
- EMİR YOK, trade ağ isteği YOK, secret YOK, config.yaml'a YAZMA YOK.
- Kaldıraç YOK: hiçbir hesaplanan boyut bakiyeyi aşamaz.
- Büyüme yalnızca ``evidence['edge_found'] is True`` VE haftalık insan
  denetimi imzalıysa mümkündür; aksi halde taban/minimal boyut döner.
- ``profit_status()`` bugün İÇİN ``growth_allowed=False`` döner — kanıt olsa
  bile canlı geçiş otomatikleştirilmez (paper-only kapılar sağlamdır).

Bu modül yalnızca karar/boyut üretir; emir göndermez, durum dosyasına yazmaz.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path
from typing import Any

from borsa_bot.config import Config

from ui import auth


# ``_FILE`` soneki test izolasyonu tarafından sandbox'a yönlendirilir.
SNAPSHOT_FILE = auth.USERS_DIR / "grid_research_snapshot.json"
FALLBACK_SNAPSHOT_FILE = auth.USERS_DIR / "research_snapshot.json"

DEFAULT_CYCLE_MULTIPLE = 3.0
DEFAULT_BASE_PCT = 0.10
DEFAULT_GROWTH_FACTOR = 1.25
MAX_GROWTH_FACTOR = 1.50
NO_LEVERAGE_CAP_PCT = 100.0


class _Decision(dict):
    """Sözlük API'si + doğrudan ``bool(sonuç)`` kullanımı için ince sarmalayıcı."""

    __slots__ = ()

    def __bool__(self) -> bool:
        return self.get("worth_it") is True or self.get("edge_found") is True


# --------------------------------------------------------------------- yardımcı

def _number(value: Any, default: float | None = None) -> float | None:
    if isinstance(value, bool) or value is None:
        return default
    try:
        out = float(value)
    except (TypeError, ValueError, OverflowError):
        return default
    return out if math.isfinite(out) else default


def _config_get(section: str, key: str, default: Any, settings: dict[str, Any] | None) -> Any:
    """Config değeri — ``settings`` verilirse ondan, yoksa config.yaml'dan."""
    if isinstance(settings, dict) and isinstance(settings.get(section), dict):
        return settings[section].get(key, default)
    try:
        return Config().get(section, key, default=default)
    except Exception:
        return default


def _load_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _growth_context(
    evidence: Any,
    *,
    audit_signed: bool | None = None,
    now: Any = None,
) -> dict[str, Any]:
    """Boyut büyütme kapısı — kanıt VE insan imzası zorunlu (fail-closed)."""
    reasons: list[str] = []
    data = evidence if isinstance(evidence, dict) else {}
    if data.get("edge_found") is not True:
        reasons.append("edge_found=True kanıtı yok")
    if data.get("costs_applied") is False:
        reasons.append("maliyetler uygulanmamış kanıt büyütmeye izin vermez")
    if audit_signed is None:
        try:
            from ui import weekly_audit

            signed, why = weekly_audit.go_gate(now=now)
        except Exception as exc:
            signed, why = False, f"haftalık denetim okunamadı: {type(exc).__name__}"
    else:
        signed = audit_signed is True
        why = "test enjeksiyonu" if signed else "imzalı haftalık denetim yok"
    if not signed:
        reasons.append(f"weekly_human_audit: {why}")
    return {"allowed": not reasons, "reasons": reasons, "audit_signed": signed}


# --------------------------------------------------------------------- ana API

def cycle_expectancy(
    net_entry_edge_pct: Any,
    round_trip_cost_pct: Any,
    *,
    multiple: Any = None,
    settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Grid çevrimi maliyete değer mi? — kenar > maliyet × çarpan (vars. 3).

    ``net_entry_edge_pct`` beklenen fiyat kenarı (yüzde puanı, maliyet
    ÖNCESİ), ``round_trip_cost_pct`` gidiş-dönüş toplam maliyettir. Eşitlik
    yeterli DEĞİLDİR: ``edge > cost * multiple`` zorunludur.
    """
    edge = _number(net_entry_edge_pct)
    cost = _number(round_trip_cost_pct)
    mult = _number(multiple) if multiple is not None else _number(
        _config_get("trading", "cycle_edge_multiple", DEFAULT_CYCLE_MULTIPLE, settings)
    )
    if mult is None or mult <= 0:
        return _Decision(worth_it=False, reason="geçersiz maliyet çarpanı",
                         net_edge_pct=edge, round_trip_cost_pct=cost, multiple=mult)
    if edge is None or cost is None or cost < 0:
        return _Decision(worth_it=False, reason="geçersiz kenar/maliyet değeri",
                         net_edge_pct=edge, round_trip_cost_pct=cost, multiple=mult)
    required = mult * cost
    # ::DEV183 — kayan nokta hassasiyeti tam eşikte fail-open yapmasın.
    # Eşik "kenar > maliyet × çarpan" olduğundan eşitlik HER ZAMAN RED.
    worth = round(edge - required, 10) > 0
    return _Decision(
        worth_it=worth,
        net_edge_pct=round(edge, 8),
        round_trip_cost_pct=round(cost, 8),
        multiple=round(mult, 8),
        required_pct=round(required, 8),
        headroom_pct=round(edge - required, 8),
        reason=("kenar maliyet × çarpanı aşıyor" if worth
                else f"kenar <= maliyet × {mult:g} — çevrim açılmaz"),
    )


def compound_size(
    balance: Any,
    base_pct: Any,
    evidence: Any,
    *,
    audit_signed: bool | None = None,
    now: Any = None,
    settings: dict[str, Any] | None = None,
) -> float:
    """Bileşik pozisyon boyutu — yalnızca kanıt + imza varsa büyür.

    Diğer tüm durumlarda taban boyut (``balance * base_pct``) döner. Kaldıraç
    yok: sonuç asla ``balance`` ve ``max_exposure_pct`` sınırını aşamaz.
    """
    bal = _number(balance)
    base = _number(base_pct)
    if bal is None or bal <= 0 or base is None or base < 0:
        return 0.0
    base_fraction = min(base, 1.0)
    size = bal * base_fraction
    min_ticket = max(0.0, _number(
        _config_get("trading", "min_order_try", 5.0, settings), 5.0) or 0.0)
    if size < min_ticket:
        return 0.0  # minimun emir altı — fail-closed
    ctx = _growth_context(evidence, audit_signed=audit_signed, now=now)
    if not ctx["allowed"]:
        return round(size, 8)
    factor = _number(_config_get("trading", "compound_growth_factor",
                                 DEFAULT_GROWTH_FACTOR, settings), DEFAULT_GROWTH_FACTOR)
    factor = min(MAX_GROWTH_FACTOR, max(1.0, factor or 1.0))
    exposure = max(0.0, min(NO_LEVERAGE_CAP_PCT, _number(
        _config_get("trading", "max_exposure_pct", NO_LEVERAGE_CAP_PCT, settings),
        NO_LEVERAGE_CAP_PCT) or 0.0))
    cap = bal * exposure / 100.0
    grown = min(size * factor, cap, bal)  # kaldıraç YOK
    return round(grown if grown >= min_ticket else size, 8)


def profit_status(
    *,
    snapshot: dict[str, Any] | None = None,
    paper: dict[str, Any] | None = None,
    edge: dict[str, Any] | None = None,
    now: Any = None,
    settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Son araştırma + paper raporu + edge kararından durumu özetler.

    ``growth_allowed`` BUGÜN için HER KOŞULDA False'dur — bu bir rapordur,
    canlı geçiş izni DEĞİLDİR.``mode`` asla ``live`` olamaz.
    """
    snap = snapshot if isinstance(snapshot, dict) else (
        _load_json(Path(SNAPSHOT_FILE)) or _load_json(Path(FALLBACK_SNAPSHOT_FILE)))

    if paper is not None:
        paper_data = paper
    else:
        try:
            from ui import paper_report

            paper_data = paper_report.report()
        except Exception as exc:
            paper_data = {"verdict": {"go": False}, "reason_codes": ["paper_report_error"],
                          "error": f"{type(exc).__name__}: {exc}"}

    if edge is not None:
        edge_data = edge
    else:
        try:
            from ui import trial_ledger

            edge_data = trial_ledger.read_edge_verdict()
        except Exception as exc:
            edge_data = {"go": False, "reason_codes": ["edge_verdict_error"],
                         "error": f"{type(exc).__name__}: {exc}"}

    nested = snap.get("edge") if isinstance(snap.get("edge"), dict) else {}
    research_edge = snap.get("edge_found") is True and nested.get("edge_found") is True
    paper_go = paper_data.get("verdict").get("go") is True if isinstance(
        paper_data.get("verdict"), dict) else False
    edge_codes = [str(c) for c in (edge_data.get("reason_codes") or [])]
    edge_go = edge_data.get("go") is True and not edge_codes
    audit = _growth_context({"edge_found": research_edge}, now=now)

    blocked: list[str] = []
    if not research_edge:
        blocked.append("kanıtlı edge yok (test NET beklenti/DSR/PBO/işlem eşikleri)")
    if not paper_go:
        codes = (paper_data.get("verdict") or {}).get("reason_codes") or []
        blocked.append("paper-forward kanıtı NO-GO: " + ", ".join(str(c) for c in codes[:4]))
    if not edge_go:
        blocked.append("edge verdict GO değil")
    if not audit["audit_signed"]:
        blocked.append("imzalı haftalık insan denetimi yok")
    blocked.append("bugün canlı geçiş/büyüme politikası kapalı (paper-only)")

    return {
        "mode": "paper_only",
        "reason": "; ".join(blocked),
        "growth_allowed": False,  # HARD: bugün her koşulda False
        "live_allowed": False,
        "research_edge_found": bool(research_edge),
        "paper_go": bool(paper_go),
        "edge_go": bool(edge_go),
        "audit_signed": bool(audit["audit_signed"]),
        "blocked_reasons": blocked,
        "snapshot_edge": {
            "edge_found": bool(research_edge),
            "test_net_expectancy_pct": snap.get("test_net_expectancy_pct"),
            "dsr": (nested.get("measured") or {}).get("dsr"),
            "pbo": (nested.get("measured") or {}).get("pbo"),
        },
        "as_of": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
