"""TEK SAYFA SAĞLIK / KOMİT PANELİ — Meta ::DEV11 + Gemini.

Tüm kanıtlar bir arada: gerçek emir kilitleri, senkron durumu, bütçe,
NO-GO neden sıralaması (Gemini), config hash, replay fingerprint.
Salt okunur; GO kanıtı DEĞİLDİR, NO-GO korunur.
"""
from __future__ import annotations

from typing import Any

from ui import (
    config_changelog as ccl,
)
from ui import (
    decision_audit as da,
)
from ui import (
    mirror_sequence as ms,
)
from ui import (
    order_gate,
)
from ui import (
    performance_budget as pb,
)
from ui import (
    replay_fingerprint as rfp,
)


def aggregate() -> dict[str, Any]:
    gate = order_gate.status()
    dec = da.audit()
    ranked = sorted(dec.get("by_reason", {}).items(),
                    key=lambda kv: (-int(kv[1]), str(kv[0])))
    perf = pb.audit()
    fp = rfp.audit()
    cfg = ccl.audit()
    sync = {dev: ms.state_of(dev) for dev in ("masaustu", "mobil")}
    return {
        "ok": True, "go": False, "verdict": "NO-GO",
        "paper_only": bool(gate.get("paper_only")),
        "config_flag": bool(gate.get("config_flag")),
        "env_flag": bool(gate.get("env_flag")),
        "edge_go": bool(gate.get("edge_go")),
        "sync": {k: {"active": v.get("active"), "done": v.get("done"),
                     "next_seq": v.get("next_seq")} for k, v in sync.items()},
        "budget": {"last_status": perf.get("last_status"),
                   "last_kind": perf.get("last_kind"),
                   "last_seconds": perf.get("last_seconds"),
                   "breaches": perf.get("breaches")},
        "decisions": {"count": dec.get("records", 0),
                      "top_reasons": [{"reason": r, "count": n}
                                      for r, n in ranked[:5]],
                      "ranked_all": ranked},
        "config": {"hash": cfg.get("hash"), "snapshots": cfg.get("snapshots")},
        "replay": {"fingerprint": fp.get("fingerprint"),
                   "matches": fp.get("matches")},
        "reason": ("sağlık paneli kanıtları bir arada gösterir; "
                   "GO kanıtı değildir, NO-GO korunur"),
        "live_allowed": False,
    }


def audit() -> dict[str, Any]:
    a = aggregate()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "paper_only": a["paper_only"], "decisions": a["decisions"]["count"],
            "top_reason": (a["decisions"]["top_reasons"][0]["reason"]
                           if a["decisions"]["top_reasons"] else "—"),
            "live_allowed": False}
