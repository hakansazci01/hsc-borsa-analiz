"""Yedek al / prova et — kapsam: config.yaml, users/, results/ (sırlar hariç).

Kullanım:
  yedek_al.py --hedef <dizin>
  yedek_al.py --prova [--rapor <json>]
  yedek_al.py --kapsam
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import yedek_provasi as yp  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Yedek al (sırlar hariç)")
    ap.add_argument("--kaynak", default=str(ROOT))
    ap.add_argument("--hedef", default="")
    ap.add_argument("--prova", action="store_true")
    ap.add_argument("--kapsam", action="store_true")
    ap.add_argument("--rapor", default="")
    args = ap.parse_args(argv)
    if args.kapsam:
        r = yp.kapsam_raporu(args.kaynak)
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    if args.prova:
        r = yp.prova(args.kaynak, args.rapor or None)
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0 if r.get("ok") else 1
    hedef = args.hedef or str(ROOT / "backups" /
                              f"yedek_{time.strftime('%Y%m%d_%H%M%S')}")
    r = yp.yedek_al(args.kaynak, hedef)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
