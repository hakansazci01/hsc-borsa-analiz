"""Bildirim merkezi — kritik olaylar tek yerde (users/bildirimler.jsonl).

Olay: zaman, önem (bilgi/uyari/kritik), kaynak, kısa Türkçe mesaj, tekrar
anahtarı, okundu, sayaç. Aynı anahtar 5 dk içinde gelirse yeni kayıt açılmaz,
sayaç artar. En fazla son 200 kayıt. Sır/ham hata metni yazılmaz (maskelenir).
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "users" / "bildirimler.jsonl"
CONFIG = ROOT / "config.yaml"
MAX_KAYIT = 200
TEKRAR_SN = 300.0
DRY_RUN = True  # güvenli varsayılan: dış kanala gerçek gönderim YOK
ONEMLER = ("bilgi", "uyari", "kritik")
_GIZLI = re.compile(
    r"(?i)(password|parola|secret|token|api[_-]?key|cookie)\s*[:=]\s*[^\s,;]+")
_IZINLI = set("çğıöşüÇĞİÖŞÜâîûÂÎÛ")


def _temiz(x: Any, n: int = 200) -> str:
    s = _GIZLI.sub(lambda m: m.group(1) + "=[MASKELENDİ]", str(x))
    s = "".join(ch if 32 <= ord(ch) < 127 or ch in _IZINLI else " " for ch in s)
    return " ".join(s.split())[:n]


def _oku() -> list[dict[str, Any]]:
    try:
        satirlar = FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for x in satirlar:
        try:
            r = json.loads(x)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def _yaz(rows: list[dict[str, Any]]) -> None:
    FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=FILE.name + ".", dir=str(FILE.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
        os.replace(tmp, FILE)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def ekle(kaynak: Any, mesaj: Any, onem: str = "bilgi",
         anahtar: Any = None, simdi: float | None = None) -> dict[str, Any]:
    an = time.time() if simdi is None else float(simdi)
    onem = onem if onem in ONEMLER else "bilgi"
    anahtar = _temiz(anahtar or f"{kaynak}:{mesaj}", 120)
    rows = _oku()
    for r in reversed(rows):
        if r.get("anahtar") == anahtar and an - float(r.get("ts") or 0) < TEKRAR_SN:
            r["sayi"] = int(r.get("sayi") or 1) + 1
            r["son"] = an
            _yaz(rows)
            return r
    row = {"id": f"{int(an * 1000)}-{len(rows) % 1000}", "ts": an,
           "at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(an)),
           "onem": onem, "kaynak": _temiz(kaynak, 60), "mesaj": _temiz(mesaj),
           "anahtar": anahtar, "okundu": False, "sayi": 1}
    rows.append(row)
    _yaz(rows[-MAX_KAYIT:])
    return row


def dry_run(kuru: bool | None = None) -> bool:
    """Kuru çalışma modu. Açıkken hiçbir dış kanala gönderim yapılmaz.

    Öncelik: açık argüman -> HSC_NOTIFY_DRY_RUN=0/1 -> config alerts.dry_run
    -> varsayılan True (fail-safe: bilinmeyen değer kuru sayılır).
    """
    if kuru is not None:
        return bool(kuru)
    env = os.environ.get("HSC_NOTIFY_DRY_RUN")
    if env in ("0", "1"):
        return env != "0"
    try:
        import yaml

        veri = yaml.safe_load(Path(CONFIG).read_text(encoding="utf-8")) or {}
        deger = ((veri.get("alerts") or {}).get("dry_run") if isinstance(veri, dict) else None)
        return deger if isinstance(deger, bool) else True
    except Exception:
        return True


def gonder(kaynak: Any, mesaj: Any, onem: str = "bilgi",
           anahtar: Any = None, simdi: float | None = None,
           kuru: bool | None = None) -> dict[str, Any]:
    """TEK bildirim noktası: yerel kayıt + (yalnız kuru değilse) mevcut kanal.

    Kuru modda `ui.notify` HİÇ çağrılmaz; kayıt yerel jsonl'e yazılır ve
    `gonderildi=False, dry_run=True` döner. Yeni kanal uydurulmaz.
    """
    dr = dry_run(kuru)
    kayit = ekle(kaynak, mesaj, onem=onem, anahtar=anahtar, simdi=simdi)
    sonuc = dict(kayit)
    sonuc["dry_run"] = bool(dr)
    sonuc["gonderildi"] = False
    if not dr:
        try:
            from ui import notify

            parts = notify.send_notification(
                f"{_temiz(kaynak, 60)}: {_temiz(mesaj)}")
            sonuc["gonderildi"] = any(bool(x[1]) for x in parts)
            sonuc["kanal"] = [str(x[0]) for x in parts]
        except Exception as exc:
            sonuc["hata"] = type(exc).__name__
    return sonuc


def hata_bildir(mesaj: Any, *, anahtar: Any = "hata", kuru: bool | None = None) -> dict[str, Any]:
    """Hata bildirimi — tek nokta, kritik önem, kuru mod destekli."""
    return gonder("hata", mesaj, onem="kritik", anahtar=anahtar, kuru=kuru)


def durdurma_bildir(neden: Any, *, anahtar: Any = "durdurma",
                    kuru: bool | None = None) -> dict[str, Any]:
    """Durdurma (KILL/HALT/risk freni) bildirimi — tek nokta."""
    return gonder("durdurma", neden, onem="kritik", anahtar=anahtar, kuru=kuru)


def gunluk_ozet_bildir(gun: str | None = None, *, net: float = 0.0,
                       islem: int = 0, simdi: float | None = None,
                       kuru: bool | None = None) -> dict[str, Any]:
    """Günlük Kar/Zarar özeti — günde BİR KEZ (anahtar=gün).

    Aynı gün tekrar çağrılırsa yeni kayıt açılmaz; mevcut kayıt `tekrar=True`
    ile döner. Kuru modda dış kanala gönderim yapılmaz.
    """
    g = str(gun or time.strftime("%Y-%m-%d"))
    anahtar = f"gunluk_ozet:{g}"
    for r in reversed(_oku()):
        if r.get("anahtar") == anahtar:
            return {**r, "dry_run": dry_run(kuru), "gonderildi": False,
                    "tekrar": True}
    mesaj = (f"Günlük özet {g} — işlem: {int(islem)} · "
             f"net Kar/Zarar: {float(net):+.2f} TL")
    sonuc = gonder("gunluk_ozet", mesaj, onem="bilgi", anahtar=anahtar,
                   simdi=simdi, kuru=kuru)
    sonuc["tekrar"] = False
    return sonuc


def liste(limit: int = 20, sadece_okunmamis: bool = False) -> list[dict[str, Any]]:
    rows = _oku()
    if sadece_okunmamis:
        rows = [r for r in rows if not r.get("okundu")]
    return rows[-int(limit):][::-1]


def okunmamis_sayi() -> int:
    return sum(1 for r in _oku() if not r.get("okundu"))


def kritik_okunmamis() -> list[dict[str, Any]]:
    return [r for r in _oku() if not r.get("okundu") and r.get("onem") == "kritik"]


def okundu(idler: list[str] | None = None) -> int:
    rows = _oku()
    hedef = set(idler) if idler else None
    n = 0
    for r in rows:
        if (hedef is None or r.get("id") in hedef) and not r.get("okundu"):
            r["okundu"] = True
            n += 1
    if n:
        _yaz(rows)
    return n
