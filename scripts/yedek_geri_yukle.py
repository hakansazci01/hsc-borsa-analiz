"""Yedeği hedefe geri yükle ve SHA ile doğrula.

Canlı proje kökü/users hedefi için açık ``--canli-onay`` ister; prova için
geçici dizin kullanın. Mevcut hedef dosyaları silinmez, yalnız kapsam yazılır.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import yedek_provasi as yp  # noqa: E402


def _canli_mi(hedef: Path) -> bool:
    hr, rr = hedef.resolve(), ROOT.resolve()
    return hr == rr or rr in hr.parents


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Yedeği geri yükle")
    ap.add_argument("yedek")
    ap.add_argument("hedef")
    ap.add_argument("--canli-onay", action="store_true",
                    help="canlı proje ağacına yazmayı açıkça onayla")
    ap.add_argument("--dogrula", action="store_true")
    args = ap.parse_args(argv)
    hedef = Path(args.hedef)
    if _canli_mi(hedef) and not args.canli_onay:
        print(json.dumps({"ok": False,
                          "reason": "canli_hedef_reddedildi (prova icin gecici dizin)"},
                         ensure_ascii=False))
        return 1
    if args.dogrula:
        r = yp.dogrula(args.yedek, hedef)
    else:
        r = yp.geri_yukle(args.yedek, hedef)
        if r.get("ok"):
            r = {**r, "dogrulama": yp.dogrula(args.yedek, hedef)}
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
