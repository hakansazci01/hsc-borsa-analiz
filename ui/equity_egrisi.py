"""P0-34 — equity (bakiye) egrisi ve islem isaretleri."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from ui import net_hesabi as _nh
from typing import Any

import altair as alt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

_ZAMAN_ALANLARI = ("ts", "zaman", "time", "timestamp", "closed_at", "tarih", "date")
_NET_ALANLARI = ("net_try", "net", "pnl", "net_pct", "profit", "kazanc", "net_tl")
_TL_ALANLARI = ("net_tl", "pnl_tl", "kar_zarar", "tl_net", "net_tl_deger", "tutar", "amount", "kar_zarar_tl")

_atlanan_son = 0


def _zaman(row: dict[str, Any]) -> Any:
    for k in _ZAMAN_ALANLARI:
        if k in row and row.get(k) not in (None, ""):
            v = row.get(k)
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)):
                return v
            try:
                # tamsayi gibi gorunen string'leri int olarak koru
                f = float(v)
                if f == int(f) and "." not in str(v):
                    return int(f)
                return f
            except (TypeError, ValueError):
                try:
                    return datetime.fromisoformat(str(v)).timestamp()
                except (ValueError, TypeError):
                    continue
    return None


def _net(row: dict[str, Any]) -> float:
    for k in _NET_ALANLARI:
        if k in row and row.get(k) not in (None, ""):
            try:
                return float(row.get(k))
            except (TypeError, ValueError):
                continue
    return 0.0


def _tl(row: dict[str, Any]) -> float | None:
    for k in _TL_ALANLARI:
        if k in row and row.get(k) not in (None, ""):
            try:
                return float(row.get(k))
            except (TypeError, ValueError):
                continue
    return None


def tl_var_mi(islemler) -> bool:
    for row in (islemler or []):
        if isinstance(row, dict) and _tl(row) is not None:
            return True
    return False


def seri(islemler: list[dict[str, Any]], baslangic: Any = 0) -> list[tuple[Any, float]]:
    """Kapanmis islemlerden zaman sirali bakiye serisi uret.

    Donus: [(zaman, bakiye)]. Zaman damgasi olmayan islemler atlanir;
    atlanan sayisi `atlanan_sayisi()` ile raporlanir.
    """
    global _atlanan_son
    atlanan = 0
    gecerli = []
    for row in (islemler or []):
        if not isinstance(row, dict):
            atlanan += 1
            continue
        z = _zaman(row)
        if z is None:
            atlanan += 1
            continue
        gecerli.append((z, row))
    gecerli.sort(key=lambda x: x[0])
    nets = [_net(row) for _, row in gecerli]
    kum = _nh.kumulatif_net(nets)
    b0 = float(baslangic or 0.0)
    out: list[tuple[Any, float]] = []
    for (z, _row), k in zip(gecerli, kum):
        out.append((z, b0 + k))
    _atlanan_son = atlanan
    return out


def tl_seri(islemler: list[dict[str, Any]], baslangic: Any) -> list[tuple[Any, float]] | None:
    """TL cinsinden bakiye serisi; TL alani yoksa None."""
    if not tl_var_mi(islemler):
        return None
    atlanan = 0
    gecerli = []
    for row in (islemler or []):
        if not isinstance(row, dict):
            atlanan += 1
            continue
        z = _zaman(row)
        if z is None:
            atlanan += 1
            continue
        v = _tl(row)
        if v is None:
            atlanan += 1
            continue
        gecerli.append((z, v))
    gecerli.sort(key=lambda x: x[0])
    from ui import net_hesabi as _nh
    kum = _nh.kumulatif_net([v for _, v in gecerli])
    b0 = float(baslangic or 0.0)
    out: list[tuple[Any, float]] = []
    for (z, _), k in zip(gecerli, kum):
        out.append((z, b0 + k))
    global _atlanan_son
    _atlanan_son = atlanan
    return out


def atlanan_sayisi() -> int:
    return int(_atlanan_son)


# alias'lar
skipped_count = atlanan_sayisi
atlanan = atlanan_sayisi


def sat_islemleri(kok: Path | None = None) -> list[dict[str, Any]]:
    root = Path(kok) if kok is not None else ROOT
    u = root / "users"
    ledger = u / "olasilik_motor_ledger.jsonl"
    out: list[dict[str, Any]] = []
    try:
        for satir in ledger.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(satir)
            except (ValueError, json.JSONDecodeError):
                continue
            if isinstance(r, dict) and r.get("side") == "SAT":
                out.append(r)
    except OSError:
        pass
    return out



def grup_adi(row: dict[str, Any]) -> str:
    """Strateji adi yoksa reason'dan turet; None kalmasin."""
    st = row.get("strategy")
    if st not in (None, "", "bilinmiyor"):
        return str(st)
    r = str(row.get("reason") or "").strip()
    if not r:
        return "bilinmiyor"
    # rsi2_rev:hedef ... -> rsi2_rev
    return r.split(":")[0].strip() or "bilinmiyor"


def reason_gruplari(kok: Path | None = None) -> list[dict[str, Any]]:
    """SAT satirlarini grup adina gore say ve ortalama net hesapla."""
    from collections import defaultdict
    rows = sat_islemleri(kok)
    g: dict[str, list[float]] = defaultdict(list)
    for r in rows:
        g[grup_adi(r)].append(float(r.get("net_pct") or 0))
    out = []
    for k, vals in g.items():
        out.append({"grup": k, "sayi": len(vals),
                    "ort_net": (sum(vals) / len(vals)) if vals else 0.0,
                    "toplam_net": sum(vals)})
    out.sort(key=lambda x: -x["sayi"])
    return out


def strateji_turet(row: dict[str, Any]) -> str:
    """Bos strateji alanini reason'dan turet; yoksa bilinmiyor."""
    st = row.get("strategy")
    if st not in (None, ""):
        return str(st)
    r = str(row.get("reason") or "").strip()
    if r:
        return r.split(":")[0].strip() or "bilinmiyor"
    return "bilinmiyor"

def grafik_olustur(baslangic: Any, kok: Path | None = None) -> Any:
    """Equity grafigini (altair Chart) uret; veri yoksa None."""
    rows = sat_islemleri(kok)
    if not rows:
        return None
    s = seri(rows, baslangic)
    if not s:
        return None
    df = pd.DataFrame(s, columns=["zaman", "bakiye"])
    # zaman epoch ise datetime'a cevir
    try:
        df["zaman"] = pd.to_datetime(df["zaman"], unit="s")
    except (ValueError, TypeError, OverflowError):
        pass
    line = alt.Chart(df).mark_line(point=True).encode(
        x=alt.X("zaman:T", title="Zaman"),
        y=alt.Y("bakiye:Q", title="Kümülatif net (%)"),
        tooltip=["zaman:T", "bakiye:Q"],
    ).properties(title="Equity (bakiye) egrisi")
    return line
