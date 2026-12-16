"""P0-68 — düz metin API anahtarlarını şifreli kasaya taşı (değer yazdırmaz).

Kullanım:
    python scripts/p0_68_anahtar_gocu.py --durum
    python scripts/p0_68_anahtar_gocu.py --tasi

Çıktı yalnız sayı/durum içerir; anahtar değeri asla yazılmaz.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ui import anahtar_kasasi as ak  # noqa: E402


def durum() -> dict:
    kasa, hata = ak.kasa_oku()
    return {
        "sifreli_kasa_var": ak.kasa_var(),
        "duz_metin_var": ak.duz_metin_var(),
        "kasa_cozulebilir": bool(ak.kasa_var() and not hata),
        "kasa_hata": hata or None,
        "kasa_bolum_sayisi": len(kasa),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-68 anahtar kasası göçü")
    ap.add_argument("--durum", action="store_true", help="yalnız durum")
    ap.add_argument("--tasi", action="store_true", help="düz metni kasaya taşı")
    ns = ap.parse_args(argv)
    if ns.durum and not ns.tasi:
        print(json.dumps(durum(), ensure_ascii=False))
        return 0
    sonuc = ak.goc_et()
    print(json.dumps(sonuc, ensure_ascii=False))
    return 0 if sonuc.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
