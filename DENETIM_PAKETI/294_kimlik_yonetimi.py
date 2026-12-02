# -*- coding: utf-8 -*-
"""KİMLİK VE ERİŞİM GÖRÜNÜMÜ — Windows + Android ortak, salt okunur rapor.

Kullanıcı talebi: girilen kullanıcı adı/şifreleri görebilmek ve mobil
yetkilerini netleştirmek. Şifreler PBKDF2 + tuz ile saklanır; DÜZ METİN
YOKTUR ve geri kurtarılamaz — bu bir güvenlik özelliğidir, eksik değil.
Bu modül emir göndermez, secret/API anahtarı açığa çıkarmaz, NO-GO korur.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ui import auth, mirror_sequence as ms, setup_code

ALGO = f"PBKDF2-HMAC-SHA256 · {auth.ITERATIONS:,} tur · 16 byte tuz"


def hesaplar() -> dict[str, Any]:
    """Kayıtlı kullanıcıların gösterilebilir özeti (şifre YOK)."""
    try:
        data = json.loads(auth.ACCOUNTS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    rows = []
    for name, rec in (data.items() if isinstance(data, dict) else []):
        if not isinstance(rec, dict):
            continue
        rows.append({
            "kullanici": str(name),
            "olusturulma": str(rec.get("created") or "—"),
            "sifre_degisikligi": str(rec.get("password_changed") or "—"),
            "sifre": "saklanmıyor (tuzlu hash) — geri kurtarılamaz",
            "hash_uzunlugu": len(str(rec.get("hash") or "")),
            "algoritma": ALGO,
        })
    rows.sort(key=lambda r: str(r["kullanici"]))
    return {"ok": True, "algoritma": ALGO, "hesap_sayisi": len(rows),
            "hesaplar": rows, "go": False, "verdict": "NO-GO",
            "live_allowed": False}


def sifre_sifirla(kullanici: str, yeni_sifre: str) -> dict[str, Any]:
    """Şifreyi güvenli sıfırlar (düz metin kaydedilmez)."""
    try:
        name = auth.set_password(kullanici, yeni_sifre)
    except (ValueError, OSError) as exc:
        return {"ok": False, "reason": str(exc)[:120], "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "kullanici": name, "algoritma": ALGO,
            "go": False, "verdict": "NO-GO", "live_allowed": False,
            "reason": "şifre tuzlu hash olarak güncellendi; oturum anahtarı değişmedi"}


def mobil_yetkiler() -> dict[str, Any]:
    """Telefondan PC'ye gönderilebilecek komutlar — emir YOK."""
    etiketler = {
        "navigate": "Sayfaya yönlendir",
        "status_request": "Durum iste",
        "focus_page": "Odakla",
        "pause_monitor": "İzlemeyi duraklat",
        "alert_notify": "Uyarı bildirimi (salt bildirim)",
    }
    return {"ok": True,
            "izinli": [{"komut": a, "aciklama": etiketler.get(a, a)}
                       for a in ms.ALLOWED_ACTIONS],
            "emir_yetkisi": False, "para_cekme": False,
            "gercek_emir_baslatma": False,
            "not": ("Mobil yalnızca görüntüleme ve izinli komutlar; "
                    "gerçek emir düğmesi kullanıcı onayına bağlı, "
                    "YESİL ışık otomatik verilmez · NO-GO"),
            "go": False, "verdict": "NO-GO", "live_allowed": False}


def dis_erisim_rehberi(port_api: int = 8010, port_web: int = 8501) -> dict[str, Any]:
    """Dışarıdan (ev dışı) erişim için gereken adımlar ve mevcut durum."""
    ip = setup_code.lan_ip() or "—"
    return {
        "ok": True, "lan_ip": ip, "port_api": port_api, "port_web": port_web,
        "apk_link": f"http://{ip}:{port_api}/apk",
        "adimlar": [
            "Ev router'ında 8010 ve 8501 portlarını bu PC'nin LAN IP'sine yönlendir (port forwarding).",
            "Dinamik DNS (ör. No-IP/Cloudflare) kurup evdeki genel (WAN) IP'ye bir hostname bağla.",
            "Android uygulamasında 'Sunucu adresi' alanına hostname:8010 gir (http:// yazmana gerek yok).",
            "Telefon Wi-Fi yerine mobil veriyle bağlanırken bu hostname kullanılır; aynı Wi-Fi'deyken LAN IP yeterli.",
            "Router'da UPnP açıksa port forwarding otomatik olabilir; elle de yapılabilir.",
        ],
        "uyari": ("Dışarı açmadan önce güçlü kullanıcı şifresi şart. "
                  "Uygulama guest modunda salt okunur; gerçek emir düğmesi "
                  "kullanıcı onayı ister. Mümkünse VPN/tunnel tercih et."),
        "go": False, "verdict": "NO-GO", "live_allowed": False,
    }
