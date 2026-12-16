"""B.1 — Güvenlik öz denetimi betiği. Varsayılan: ekrana özet; --rapor: docs/GUVENLIK_DENETIMI.md yazar."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import guvenlik_denetimi as gd  # noqa: E402


def rapor_metni(sonuc: dict) -> str:
    satirlar = [
        "# Güvenlik öz denetimi — 2026-12-17",
        "",
        "Kaynak: `python scripts/guvenlik_denetimi.py --rapor` (salt okunur; sır değeri okunmaz/yazılmaz).",
        "",
        f"- Genel durum: **{'GEÇTİ' if sonuc['ok'] else 'KRİTİK BULGU'}**",
        f"- Kritik bulgu: {sonuc['kritik_sayisi']}",
        f"- Düz metin sır taraması: {len(sonuc['sir_bulgulari'])} bulgu",
        "",
        "| Kontrol | Durum | Not |",
        "|---|---|---|",
    ]
    for b in sonuc["bulgular"]:
        satirlar.append(f"| {b['ad']} | {b['durum']} | {b['mesaj']} |")
    if sonuc["sir_bulgulari"]:
        satirlar += ["", "## Sır taraması bulguları (değer yok, yalnız yol:satır:tür)", ""]
        for s in sonuc["sir_bulgulari"]:
            satirlar.append(f"- `{s.get('dosya')}:{s.get('satir')}` — {s.get('tur')}")
    satirlar += ["", "Not: Bu denetim gerçek emir değiştirmez; `allow_real_orders: false` korunur.", ""]
    return "\n".join(satirlar)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rapor", action="store_true")
    a = ap.parse_args()
    sonuc = gd.denetle()
    if a.rapor:
        hedef = ROOT / "docs" / "GUVENLIK_DENETIMI.md"
        hedef.write_text(rapor_metni(sonuc), encoding="utf-8")
        print(f"rapor yazıldı: {hedef}")
    else:
        for b in sonuc["bulgular"]:
            print(f"{b['durum']:7} {b['ad']}: {b['mesaj']}")
    print(f"ok={sonuc['ok']} kritik={sonuc['kritik_sayisi']} sir_bulgu={len(sonuc['sir_bulgulari'])}")
    return 0 if sonuc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
