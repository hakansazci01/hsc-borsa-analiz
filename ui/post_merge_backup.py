# -*- coding: utf-8 -*-
"""BİRLEŞTİRME SONRASI YEDEKLEME — manifest ve geri yükleme hâlâ geçerli mi?

Meta ::HATIRLAT79: birleştirme erişilebilirlikte tuttu; yedeklemede de tutmalı.
Yeni görünür kontrol yok, sadece ölçüm.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from ui import backup_recovery as br


def measure() -> dict[str, Any]:
    state = br.audit()
    # İzole geri yükleme testi (üretim defterine dokunmaz)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "backups"
        src = Path(td) / "src"
        src.mkdir()
        (src / "decision_ledger.jsonl").write_text('{"k":1}\n', encoding="utf-8")
        (src / "session_commands.json").write_text('{"commands":[]}', encoding="utf-8")
        made = br.create_backup(user_dir=src, root=root)
        restored = br.restore_test(root, Path(td) / "out") if made["ok"] else {"ok": False}
    return {"ok": True, "backup_exists": state["backup_exists"],
            "restore_ok_in_production": state["restore_ok"],
            "isolated_restore_ok": bool(restored.get("ok")),
            "critical_files": len(br.CRITICAL_FILES),
            "live_allowed": False}


def audit() -> dict[str, Any]:
    m = measure()
    healthy = m["backup_exists"] and m["isolated_restore_ok"]
    return {"ok": True, "go": False, "verdict": "NO-GO" if healthy else "İNCELENECEK",
            "backup_exists": m["backup_exists"],
            "isolated_restore_ok": m["isolated_restore_ok"],
            "reason": ("yedekleme ölçümü kanıt sürekliliğini doğrular; "
                       "NO-GO kararını değiştirmez"),
            "live_allowed": False}
