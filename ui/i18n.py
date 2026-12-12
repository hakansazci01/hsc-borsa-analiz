"""ÇOK DİLLİLİK ALTYAPISI (F0) — panel çeviri katmanı.

Kullanım:
    from ui import i18n
    i18n.dil_ayarla("en")
    i18n.cevir("panel.giris", kullanici="hakan")   # -> "Welcome, hakan"

Kurallar:
- Eksik çeviri önce Türkçeye, o da yoksa anahtarın kendisine düşer.
- Dil tercihi `users/dil.json` dosyasında saklanır (git dışı).
- `locales/<dil>.json` varsa yerleşik sözlüğün üzerine birleştirilir.
- Ağ yok, emir yok; salt metin.
"""
from __future__ import annotations

import json
import pathlib
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
USERS = ROOT / "users"
TERCIH = USERS / "dil.json"
LOCALES = ROOT / "locales"

VARSAYILAN = "tr"
DILLER = ("tr", "en")

#: Başlangıç sözlüğü (F1'de genişletilir). İngilizce anahtarlar Türkçeyle aynı.
_SOZLUK: dict[str, dict[str, str]] = {
    "tr": {
        "uygulama.ad": "HSC Borsa Analiz",
        "panel.giris": "Hoş geldin, {kullanici}",
        "panel.cikis": "Çıkış",
        "ortak.evet": "Evet",
        "ortak.hayir": "Hayır",
        "ortak.yukleniyor": "Yükleniyor…",
        "ortak.hata": "Hata",
        "para.bakiye": "Bakiye",
        "para.kar": "Kâr/Zarar",
        "emir.gercek_kapali": "Gerçek alım-satım emri gönderilmez (NO-GO)",
        "dil.secim": "Dil",
    },
    "en": {
        "uygulama.ad": "HSC Borsa Analiz",
        "panel.giris": "Welcome, {kullanici}",
        "panel.cikis": "Sign out",
        "ortak.evet": "Yes",
        "ortak.hayir": "No",
        "ortak.yukleniyor": "Loading…",
        "ortak.hata": "Error",
        "para.bakiye": "Balance",
        "para.kar": "Profit/Loss",
        "emir.gercek_kapali": "Real orders are never sent (NO-GO)",
        "dil.secim": "Language",
    },
}


def _ozel_sozluk(dil: str) -> dict[str, str]:
    try:
        veri = json.loads((LOCALES / f"{dil}.json").read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in veri.items()} if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def sozluk(dil: str) -> dict[str, str]:
    """Bir dilin birleşik sözlüğü (yerleşik + locales dosyası)."""
    return {**_SOZLUK.get(dil, {}), **_ozel_sozluk(dil)}


def dil() -> str:
    """Etkin dil (users/dil.json > varsayılan)."""
    try:
        v = str(json.loads(TERCIH.read_text(encoding="utf-8")).get("dil") or "")
    except (OSError, ValueError):
        v = ""
    return v if v in DILLER else VARSAYILAN


def dil_ayarla(dil_: str) -> str:
    """Dili seç ve kalıcı sakla; geçersizse varsayılana döner."""
    secili = dil_ if dil_ in DILLER else VARSAYILAN
    try:
        TERCIH.parent.mkdir(parents=True, exist_ok=True)
        TERCIH.write_text(json.dumps({"dil": secili}, ensure_ascii=False),
                          encoding="utf-8")
    except OSError:
        pass
    return secili


def cevir(anahtar: str, dil_: str | None = None, **kw: Any) -> str:
    """Anahtarı çevir: hedef dil → Türkçe → anahtar. {alanlar} biçimlenir."""
    hedef = dil_ if dil_ in DILLER else dil()
    metin = (sozluk(hedef).get(anahtar)
             or sozluk(VARSAYILAN).get(anahtar)
             or anahtar)
    if kw:
        try:
            metin = metin.format(**kw)
        except (KeyError, IndexError, ValueError):
            pass
    return metin


def kapsam() -> dict[str, Any]:
    """Diller arası eksik anahtarlar (F1 çeviri kapsamı testi için)."""
    tr = set(sozluk("tr"))
    sonuc: dict[str, Any] = {"diller": list(DILLER), "eksik": {}}
    for d in DILLER:
        if d == "tr":
            continue
        sonuc["eksik"][d] = sorted(tr - set(sozluk(d)))
    return sonuc
