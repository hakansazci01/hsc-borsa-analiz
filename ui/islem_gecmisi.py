"""Kapanış defteri özeti ve işlem listesini CSV olarak dışa aktarma.

Kaynak: ``users/olasilik_motor_ledger.jsonl`` SAT satırları. Alanlar:
Tarih, Sembol, Giriş, Çıkış, Net Puan, Neden. Eksik alan boş bırakılır
(uydurulmaz). CSV UTF-8 (Excel için BOM'lu) ve Türkçe başlıklıdır.
"""
from __future__ import annotations

import csv
import io
import json
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "olasilik_motor_ledger.jsonl"
BASLIKLAR = ("Tarih", "Sembol", "Giriş", "Çıkış", "Net Puan", "Neden")


def _oku(kaynak: Any) -> list[dict[str, Any]]:
    if kaynak is None:
        kaynak = LEDGER
    if isinstance(kaynak, (list, tuple)):
        return [r for r in kaynak if isinstance(r, dict)]
    try:
        satirlar = Path(kaynak).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for x in satirlar:
        if not x.strip():
            continue
        try:
            r = json.loads(x)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _tarih(ts: Any) -> str:
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(ts)))
    except (TypeError, ValueError, OSError, OverflowError):
        return ""


def _f(x: Any) -> str:
    if x is None or x == "":
        return ""
    try:
        return f"{float(x):.6f}".rstrip("0").rstrip(".")
    except (TypeError, ValueError):
        return str(x)


def satirlar(kaynak: Any = None) -> list[dict[str, Any]]:
    """Yalnız SAT (kapanış) satırlarını tablo kaydına çevir."""
    out = []
    for r in _oku(kaynak):
        if str(r.get("side") or "").upper() != "SAT":
            continue
        out.append({"tarih": _tarih(r.get("ts")),
                    "sembol": str(r.get("symbol") or ""),
                    "giris": r.get("entry_price"), "cikis": r.get("price"),
                    "net_puan": r.get("net_pct"),
                    "neden": str(r.get("reason") or "")})
    return out


def ozet(rows: list[dict[str, Any]]) -> dict[str, Any]:
    netler = [float(r["net_puan"]) for r in rows
              if isinstance(r.get("net_puan"), (int, float))]
    kaz = [x for x in netler if x > 0]
    kay = [x for x in netler if x <= 0]
    return {"islem": len(rows),
            "net_toplam": round(sum(netler), 4) if netler else 0.0,
            "kazanan": len(kaz), "kaybeden": len(kay),
            "kazanma_orani": (round(len(kaz) / len(netler), 4) if netler else None),
            "en_iyi": max(netler) if netler else None,
            "en_kotu": min(netler) if netler else None}


def csv_metni(rows: list[dict[str, Any]]) -> str:
    """UTF-8 (BOM'lu) CSV; başlıklar Türkçe, alanlar csv kurallarıyla kaçışlı."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(BASLIKLAR)
    for r in rows:
        w.writerow([r.get("tarih", ""), r.get("sembol", ""), _f(r.get("giris")),
                    _f(r.get("cikis")), _f(r.get("net_puan")), r.get("neden", "")])
    return "\ufeff" + buf.getvalue()
