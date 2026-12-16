"""2.4 — API giriş doğrulama sıkılaştırma: NaN/sonsuz/aralık, uzun metin, fazladan alan."""
from __future__ import annotations

import math
from typing import Any

MAKS_METIN = 1000


class DogrulamaHatasi(ValueError):
    def __init__(self, kod: str, mesaj: str, http: int = 400):
        super().__init__(mesaj)
        self.kod = kod
        self.mesaj = mesaj
        self.http = http

    def yanit(self) -> dict[str, Any]:
        return {"ok": False, "kod": self.kod, "mesaj": self.mesaj, "hata": self.mesaj}


def dogrula_sayi(deger: Any, alan: str, *, min_: float | None = None,
                 max_: float | None = None, negatif_yasak: bool = False) -> float:
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        raise DogrulamaHatasi("gecersiz_sayi", f"{alan} sayı olmalı.")
    x = float(deger)
    if math.isnan(x) or math.isinf(x):
        raise DogrulamaHatasi("sinir_disi_sayi", f"{alan} sonlu bir sayı olmalı.")
    if negatif_yasak and x < 0:
        raise DogrulamaHatasi("negatif_sayi", f"{alan} negatif olamaz.")
    if min_ is not None and x < min_:
        raise DogrulamaHatasi("aralik_disi", f"{alan} en az {min_} olmalı.")
    if max_ is not None and x > max_:
        raise DogrulamaHatasi("aralik_disi", f"{alan} en çok {max_} olmalı.")
    return x


def dogrula_metin(deger: Any, alan: str, *, maks_uzunluk: int = MAKS_METIN,
                  bos_ok: bool = False) -> str:
    if not isinstance(deger, str):
        raise DogrulamaHatasi("gecersiz_metin", f"{alan} metin olmalı.")
    if "\x00" in deger:
        raise DogrulamaHatasi("gecersiz_metin", f"{alan} geçersiz karakter içeriyor.")
    s = deger.strip()
    if not s and not bos_ok:
        raise DogrulamaHatasi("bos_alan", f"{alan} boş olamaz.")
    if len(s) > maks_uzunluk:
        raise DogrulamaHatasi("cok_uzun_metin", f"{alan} en çok {maks_uzunluk} karakter olabilir.")
    return s


def dogrula_alanlar(govde: Any, izinli: set[str] | tuple[str, ...]) -> dict[str, Any]:
    if not isinstance(govde, dict):
        raise DogrulamaHatasi("gecersiz_govde", "İstek gövdesi nesne olmalı.")
    fazla = sorted(set(govde) - set(izinli))
    if fazla:
        raise DogrulamaHatasi("fazladan_alan", "Fazladan alan kabul edilmez: " + ", ".join(fazla))
    return govde
