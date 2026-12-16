"""Telefon bağlantı linki üretici: USB (ev) veya genel tünel (dışarı).

Kullanım:
    python scripts/mobil_bagla.py --mod usb
    python scripts/mobil_bagla.py --mod disari --host <api-tunel> --ui <panel-tunel>

Çıktı: telefonda açılınca uygulamayı yapılandıran hsc:// derin bağlantısı.
Not: tünel adresleri geçicidir; değişince link yenilenmeli.
"""
from __future__ import annotations

import argparse
import urllib.parse


def baglanti_linki(host: str, port: int = 8010, *,
                   scheme: str = "http", ui: str = "",
                   auto: bool = True) -> str:
    """deep_link_service.generateConnectLink ile aynı biçim."""
    ek = "&scheme=https" if scheme == "https" else ""
    ui_ek = f"&ui={urllib.parse.quote(ui, safe='')}" if ui else ""
    return (f"hsc://borsa/connect?host={host}&port={int(port)}"
            f"&auto={'true' if auto else 'false'}{ek}{ui_ek}")


def usb_linki() -> str:
    return baglanti_linki("127.0.0.1", 18010, ui="127.0.0.1:18501")


def disari_linki(host: str, ui: str = "") -> str:
    return baglanti_linki(host, 443, scheme="https", ui=ui)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod", choices=["usb", "disari"], default="usb")
    ap.add_argument("--host", default="")
    ap.add_argument("--ui", default="")
    args = ap.parse_args()
    if args.mod == "usb":
        print(usb_linki())
    else:
        if not args.host:
            print("--host gerekli (genel tünel adresi)")
            return 1
        print(disari_linki(args.host, args.ui))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
