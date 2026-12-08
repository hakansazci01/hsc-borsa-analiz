"""ÜST DÜZEY YÖNETİCİ GÖZLEMİ — tüm kullanıcı, yetki ve aktivite kayıtları.

Salt okunur; emir/GO/para çekme YOK. Kullanıcı adları, şifre KASA durumu,
emirler, cihaz komutları, oturumlar, kararlar ve yapılandırma değişiklikleri
tek ekranda toplanır. Şifreler yalnızca yönetici onayıyla kasa üzerinden
gösterilir (sifre_kasasi.py).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ui import auth, sifre_kasasi
from ui import kimlik_yonetimi as ky
from ui import mirror_sequence as ms

ROOT = Path(__file__).resolve().parent.parent
U = ROOT / "users"


def _jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            d = json.loads(line)
            if isinstance(d, dict):
                out.append(d)
        except (ValueError, TypeError):
            continue
    return out


def _json(path: Path) -> dict[str, Any]:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _say(rows: list[dict[str, Any]], user: str, key: str = "user") -> list[dict[str, Any]]:
    return [r for r in rows if str(r.get(key, "")).lower() == user.lower()]


def kullanicilar() -> dict[str, Any]:
    """Tüm hesaplar + kasa durumu + aktivite sayıları."""
    emirler = _jsonl(U / "kullanici_emirler.jsonl")
    komutlar = (_json(U / "session_commands.json").get("commands") or [])
    oturumlar = _json(U / "browser_sessions.json")
    kasadurum = sifre_kasasi.durum()
    rows = []
    for item in ky.hesaplar()["hesaplar"]:
        name = item["kullanici"]
        rows.append({
            **item,
            "kasa": "şifreli kayıt var" if item["kullanici"] in {
                str(a.get("kullanici", "")).lower()
                for a in _kasa_kayitlari()
            } else "eski hash — kurtarılamaz",
            "emir_sayisi": len(_say(emirler, name)),
            "cihaz_komutu": len(_say([c for c in komutlar if isinstance(c, dict)], name)),
            "oturum_sayisi": sum(1 for v in oturumlar.values()
                                 if isinstance(v, dict)
                                 and str(v.get("user", "")).lower() == name.lower()),
        })
    return {"ok": True, "kullanicilar": rows, "kasa": kasadurum,
            "go": False, "verdict": "NO-GO", "live_allowed": False}


def _kasa_kayitlari() -> list[dict[str, Any]]:
    accounts = auth._load_accounts()
    return [{"kullanici": k.lower()} for k, v in accounts.items()
            if isinstance(v, dict) and v.get("vault")]


def aktivite(kullanici: str) -> dict[str, Any]:
    """Bir kullanıcının tüm izlenebilir hareketleri."""
    u = str(kullanici or "").lower()
    emirler = _say(_jsonl(U / "kullanici_emirler.jsonl"), u)
    komutlar = _say([c for c in (_json(U / "session_commands.json").get("commands") or [])
                     if isinstance(c, dict)], u)
    oturumlar = [v for v in _json(U / "browser_sessions.json").values()
                 if isinstance(v, dict) and str(v.get("user", "")).lower() == u]
    kararlar = _say(_jsonl(U / "decision_audit.jsonl"), u)
    degisiklikler = [r for r in _jsonl(U / "config_changelog.jsonl")
                     if u in json.dumps(r, ensure_ascii=False).lower()]
    return {"ok": True, "kullanici": u,
            "emirler": emirler[-40:], "emir_sayisi": len(emirler),
            "cihaz_komutlari": komutlar[-40:], "komut_sayisi": len(komutlar),
            "oturumlar": oturumlar[-20:], "oturum_sayisi": len(oturumlar),
            "karar_sayisi": len(kararlar),
            "ayar_degisiklikleri": degisiklikler[-20:],
            "go": False, "verdict": "NO-GO", "live_allowed": False}


def yetki_matrisi() -> dict[str, Any]:
    """Kimin ne yapabildiği — net, denetlenebilir."""
    return {
        "ok": True,
        "roller": [
            {"rol": "yönetici (siz)", "kullanici_gorur": True,
             "sifre_kasasi": True, "emir_onayi": "kullanıcıda",
             "para_cekme": False, "kill_switch": True},
            {"rol": "kayıtlı kullanıcı", "kullanici_gorur": False,
             "sifre_kasasi": False, "emir_onayi": "kullanıcıda",
             "para_cekme": False, "kill_switch": False},
            {"rol": "mobil cihaz", "kullanici_gorur": False,
             "sifre_kasasi": False, "emir_onayi": "YOK",
             "para_cekme": False, "kill_switch": False,
             "izinli_komutlar": list(ms.ALLOWED_ACTIONS)},
            {"rol": "misafir", "kullanici_gorur": False,
             "sifre_kasasi": False, "emir_onayi": "YOK",
             "para_cekme": False, "kill_switch": False, "salt_okunur": True},
        ],
        "go": False, "verdict": "NO-GO", "live_allowed": False}
