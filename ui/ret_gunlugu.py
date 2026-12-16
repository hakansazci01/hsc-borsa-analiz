"""Giriş ret günlüğü — "bot bugün neden işlem açmadı?" sorusunun gerçek kaydı.

Her ret: zaman, neden (sabit liste), sembol, kısa mesaj, adet. Aynı neden+sembol
5 dk içinde tekrar gelirse yeni satır açılmaz, ``adet`` artar. Dosya 5 MB'ı
aşınca tek eski kopyaya (``.1``) döndürülür. Bozuk satır çökme yapmaz.
Sır yazılmaz.
"""
from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "users" / "ret_gunlugu.jsonl"
MAX_BAYT = 5 * 1024 * 1024
TEKRAR_SN = 300.0
NEDENLER = ("sinyal_yok", "maliyet", "boyut_kapisi", "portfoy_riski",
            "gunluk_kayip", "islem_kotasi", "bakim", "veri_yok",
            "borsa_baglantisi", "diger")


def _oku(yol: Path | str) -> list[dict[str, Any]]:
    try:
        ham = Path(yol).read_bytes()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for x in ham.splitlines():
        if not x.strip():
            continue
        try:
            r = json.loads(x.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _yaz(yol: Path | str, rows: list[dict[str, Any]]) -> None:
    p = Path(yol)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
        os.replace(tmp, p)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _dondur(yol: Path | str) -> bool:
    p = Path(yol)
    try:
        if p.exists() and p.stat().st_size >= MAX_BAYT:
            os.replace(p, p.with_suffix(p.suffix + ".1"))
            return True
    except OSError:
        pass
    return False


def kaydet(neden: str, sembol: str = "", mesaj: str = "",
           simdi: float | None = None, yol: Path | str | None = None) -> dict[str, Any]:
    an = time.time() if simdi is None else float(simdi)
    y = Path(yol) if yol is not None else FILE
    n = str(neden) if str(neden) in NEDENLER else "diger"
    sym = str(sembol)[:40]
    rows = _oku(y)
    if rows:
        son = rows[-1]
        if (son.get("neden") == n and son.get("sembol") == sym
                and an - float(son.get("ts") or 0) < TEKRAR_SN):
            son["adet"] = int(son.get("adet") or 1) + 1
            son["son"] = an
            _yaz(y, rows)
            return son
    row = {"ts": an,
           "at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(an)),
           "neden": n, "sembol": sym, "mesaj": str(mesaj)[:160], "adet": 1}
    rows.append(row)
    _dondur(y)
    _yaz(y, rows[-1000:])
    return row


def ozet(son_24_saat: bool = True, simdi: float | None = None,
         yol: Path | str | None = None) -> dict[str, Any]:
    an = time.time() if simdi is None else float(simdi)
    rows = _oku(Path(yol) if yol is not None else FILE)
    if son_24_saat:
        rows = [r for r in rows if an - float(r.get("ts") or 0) <= 86400]
    say: dict[str, int] = {}
    for r in rows:
        k = str(r.get("neden") or "diger")
        say[k] = say.get(k, 0) + int(r.get("adet") or 1)
    return {"kayit": len(rows), "nedenler": say, "kayit_var": bool(rows),
            "son_ts": max((float(r.get("ts") or 0) for r in rows), default=None)}
