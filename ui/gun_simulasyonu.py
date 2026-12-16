"""3.2 — Tam işlem günü simülasyonu: deterministik, sentetik veri, gerçek kapı/izleme kodları,
geçici klasör, adım adım hata. Ağ yok, gerçek emir yok."""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

from ui import izleme_modu, price_crosscheck


class AdimHatasi(RuntimeError):
    def __init__(self, adim: str, mesaj: str):
        super().__init__(f"[{adim}] {mesaj}")
        self.adim = adim
        self.mesaj = mesaj


def sentetik_gun(tohum: int = 42, adet: int = 60, bas: float = 100.0) -> list[float]:
    r = random.Random(tohum)
    f = bas
    fiyatlar = []
    for _ in range(adet):
        f = max(1.0, f * (1 + r.uniform(-0.008, 0.008)))
        fiyatlar.append(round(f, 4))
    return fiyatlar


def _adim(ad: str, fn):
    try:
        return fn()
    except AdimHatasi:
        raise
    except Exception as exc:
        raise AdimHatasi(ad, f"{type(exc).__name__}: {exc}") from exc


def calistir(klasor: str | Path, *, tohum: int = 42, sembol: str = "TEST_TRY",
             esik_pct: float = 2.0, dakika: int = 0) -> dict[str, Any]:
    kok = Path(klasor)
    kok.mkdir(parents=True, exist_ok=True)
    fiyatlar = sentetik_gun(tohum)
    defter = kok / "kagit_defter.jsonl"

    def sinyal_fn():
        # basit SMA(3) > SMA(8) kesişimi giriş sinyali
        sinyaller = []
        for i in range(8, len(fiyatlar)):
            kisa = sum(fiyatlar[i - 3:i]) / 3
            uzun = sum(fiyatlar[i - 8:i]) / 8
            if kisa > uzun:
                sinyaller.append(i)
        return sinyaller

    sinyaller = _adim("sinyal", sinyal_fn)
    if not sinyaller:
        return {"sembol": sembol, "islem": 0, "sonuc": "sinyal yok", "gunluk": {"islem": 0}}

    i = sinyaller[0]
    fiyat = fiyatlar[i]

    def kapi_fn():
        k = price_crosscheck.giris_kapisi(sembol, primary=fiyat, secondary=fiyat, esik_pct=esik_pct)
        if not k.get("giris_ok"):
            raise AdimHatasi("giris_kapisi", k.get("uyari") or "giriş kapısı reddetti")
        if not izleme_modu.giris_izinli(1000.0, 1001.0, dakika=dakika):
            raise AdimHatasi("giris_kapisi", "izleme modu: yeni giriş yok")
        return k

    kapi = _adim("giris_kapisi", kapi_fn)

    def giris_fn():
        kayit = {"ts": 1700000000 + i, "sembol": sembol, "taraf": "AL", "fiyat": fiyat,
                 "kapi": kapi.get("durum")}
        with defter.open("a", encoding="utf-8") as f:
            f.write(json.dumps(kayit) + "\n")
        return kayit

    giris = _adim("kagit_giris", giris_fn)

    def cikis_fn():
        for j in range(i + 1, len(fiyatlar)):
            p = fiyatlar[j]
            getiri = (p - fiyat) / fiyat * 100.0
            if getiri <= -2.0 or getiri >= 3.0 or j == len(fiyatlar) - 1:
                return {"ts": 1700000000 + j, "sembol": sembol, "taraf": "SAT",
                        "fiyat": p, "net_pct": round(getiri, 4)}
        raise AdimHatasi("cikis", "çıkış fiyatı yok")

    cikis = _adim("cikis", cikis_fn)
    _adim("kayit", lambda: defter.open("a", encoding="utf-8").write(json.dumps(cikis) + "\n"))

    def ozet_fn():
        satirlar = [json.loads(x) for x in defter.read_text(encoding="utf-8").splitlines() if x.strip()]
        kapanan = [s for s in satirlar if s.get("taraf") == "SAT"]
        return {"islem": len(kapanan), "net_puan": round(sum(s["net_pct"] for s in kapanan), 4),
                "kazanan": sum(1 for s in kapanan if s["net_pct"] > 0),
                "defter_satir": len(satirlar)}

    return {"sembol": sembol, "tohum": tohum, "giris": giris, "cikis": cikis,
            "gunluk": _adim("gunluk_ozet", ozet_fn)}
