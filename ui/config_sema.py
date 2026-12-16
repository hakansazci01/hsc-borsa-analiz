"""Config şema doğrulama + ayar değişiklik izi.

- Kritik alanlar tip/aralık olarak denetlenir; eksik/bozuk alan HATA, tanınmayan
  alan UYARI (hata değil).
- Her config değişikliğinde ``users/ayar_gecmisi.jsonl``: zaman, önceki/yeni
  SHA-256 ve DEĞİŞEN ALAN ADLARI. Değer yazılmaz; sır benzeri alan adları hiç
  yazılmaz.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config.yaml"
GECMIS = ROOT / "users" / "ayar_gecmisi.jsonl"
GIZLI = re.compile(r"(key|token|secret|password|parola|passwd|api|cookie)", re.I)

#: (yol, tip, min, max) — yalnız kritik alanlar.
SEME: tuple[tuple[str, type, float | None, float | None], ...] = (
    ("risk.initial_capital", float, 1.0, None),
    ("risk.position_size_pct", float, 0.0, 1.0),
    ("risk.commission_pct", float, 0.0, 0.1),
    ("risk.stop_loss_pct", float, 0.0, 1.0),
    ("risk.max_positions", int, 1, 100),
    ("security.allow_real_orders", bool, None, None),
    ("guards.daily_loss_cap_pct", float, 0.0, 100.0),
    ("guards.weekly_loss_cap_pct", float, 0.0, 100.0),
)
#: Bilinen üst düzey bölümler; dışındakiler uyarı.
BOLUMLER = ("risk", "security", "guards", "trading", "backtest", "alerts",
            "binance_tr", "mobile_actions", "visualize", "server", "database",
            "data_sources", "paper", "logging", "strategy", "portfolio")


def _duz(v: Any, p: str = "") -> dict[str, Any]:
    if isinstance(v, dict):
        out: dict[str, Any] = {}
        for k, x in v.items():
            out.update(_duz(x, f"{p}.{k}" if p else str(k)))
        return out
    return {p: v}


def oku(yol: Path | str | None = None) -> tuple[dict[str, Any], str | None]:
    """(veri, hata). YAML bozuksa veri boş ve Türkçe hata döner."""
    p = Path(yol) if yol is not None else CONFIG
    try:
        import yaml

        veri = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        return {}, f"config bulunamadı: {p}"
    except Exception as exc:  # noqa: BLE001
        return {}, f"YAML okunamadı: {type(exc).__name__}"
    if not isinstance(veri, dict):
        return {}, "config kökü sözlük değil"
    return veri, None


def dogrula(veri: Any) -> dict[str, Any]:
    """{'ok','hatalar','uyarilar'}. Bozuk/eksik kritik alan → ok False."""
    hatalar: list[str] = []
    uyarilar: list[str] = []
    if not isinstance(veri, dict):
        return {"ok": False, "hatalar": ["config sözlük değil"], "uyarilar": []}
    duz = _duz(veri)
    for yol, tip, mn, mx in SEME:
        if yol not in duz:
            hatalar.append(f"eksik: {yol}")
            continue
        x = duz[yol]
        if tip is bool:
            if not isinstance(x, bool):
                hatalar.append(f"{yol}: bool olmalı ({type(x).__name__})")
            continue
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            hatalar.append(f"{yol}: sayı olmalı ({type(x).__name__})")
            continue
        if mn is not None and float(x) < float(mn):
            hatalar.append(f"{yol}: {x} < alt sınır {mn}")
        if mx is not None and float(x) > float(mx):
            hatalar.append(f"{yol}: {x} > üst sınır {mx}")
        if tip is int and int(x) != x:
            hatalar.append(f"{yol}: tam sayı olmalı")
    for bolum in veri:
        if str(bolum) not in BOLUMLER:
            uyarilar.append(f"bilinmeyen bölüm: {bolum} (yok sayılır)")
    return {"ok": not hatalar, "hatalar": hatalar, "uyarilar": uyarilar}


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else ""


def _son_kayit(yol: Path) -> dict[str, Any]:
    try:
        satirlar = [x for x in yol.read_text(encoding="utf-8").splitlines() if x.strip()]
        for x in reversed(satirlar):
            try:
                r = json.loads(x)
            except ValueError:
                continue
            if isinstance(r, dict):
                return r
    except OSError:
        pass
    return {}


def _yaz(yol: Path, row: dict[str, Any]) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(yol), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _git_onceki(p: Path) -> dict[str, Any]:
    """Önceki config'i git HEAD'den oku (değerler diske yazılmaz, yalnız karşılaştırma)."""
    import subprocess

    try:
        rel = p.resolve().relative_to(ROOT).as_posix()
        r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=str(ROOT),
                           capture_output=True, text=True, timeout=5)
        if r.returncode != 0 or not r.stdout.strip():
            return {}
        import yaml

        veri = yaml.safe_load(r.stdout) or {}
        return veri if isinstance(veri, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def gecmis_kaydet(config: Path | str | None = None,
                  gecmis: Path | str | None = None,
                  onceki_veri: dict[str, Any] | None = None,
                  ) -> dict[str, Any]:
    """Config değiştiyse alan ADLARINI (değer ve sır adı olmadan) kaydet.

    Önceki değerler yalnız bellekte karşılaştırılır (git HEAD veya testin
    verdiği ``onceki_veri``); dosyaya yalnız alan adları yazılır.
    """
    p = Path(config) if config is not None else CONFIG
    g = Path(gecmis) if gecmis is not None else GECMIS
    yeni_sha = _sha(p)
    son = _son_kayit(g)
    if not son:
        row = {"ts": time.time(), "at": time.strftime("%Y-%m-%d %H:%M:%S"),
               "tur": "baslangic", "onceki_sha": "", "yeni_sha": yeni_sha,
               "degisen_alanlar": []}
        _yaz(g, row)
        return row
    if son.get("yeni_sha") == yeni_sha:
        return {"ts": time.time(), "tur": "degisiklik_yok",
                "degisen_alanlar": [], "yeni_sha": yeni_sha}
    yeni, _hata = oku(p)
    eski = onceki_veri if isinstance(onceki_veri, dict) else _git_onceki(p)
    a, b = _duz(eski), _duz(yeni)
    degisen = [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]
    guvenli = [k for k in degisen if not GIZLI.search(k)]
    row = {"ts": time.time(), "at": time.strftime("%Y-%m-%d %H:%M:%S"),
           "tur": "degisiklik", "onceki_sha": str(son.get("yeni_sha") or ""),
           "yeni_sha": yeni_sha, "degisen_alanlar": guvenli}
    _yaz(g, row)
    return row


def son_degisiklikler(limit: int = 10, gecmis: Path | str | None = None
                      ) -> list[dict[str, Any]]:
    g = Path(gecmis) if gecmis is not None else GECMIS
    try:
        satirlar = g.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for x in satirlar:
        try:
            r = json.loads(x)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append({k: r.get(k) for k in
                        ("at", "tur", "degisen_alanlar", "yeni_sha")})
    return out[-int(limit):][::-1]
