"""API uçlarının tam listesi + yetki sınıfı → docs/API_UCLARI.md.

Sınıflar:
- ``herkese açık``: backend/app/main.py ``_UZAK_SERBEST`` (yalnız sağlık/giriş/apk).
- ``mobil: X-HSC-Token + rol``: /mobile/* (P0-66, ayrıca bayrak kapalıysa 403).
- ``WS: uzaktan token``: /ws* (uzak bağlantı token ister).
- ``uzaktan token (yerel ağ serbest)``: geri kalan tüm uçlar.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from backend.app.main import _UZAK_SERBEST, app  # noqa: E402

MOBIL_ONEK = "/mobile/"
HASSAS = ("admin", "order", "kill", "backup", "secret", "mobile", "vault",
          "auth/logout", "push/send")


def siniflandir(path: str) -> str:
    p = str(path)
    if p in _UZAK_SERBEST:
        return "herkese açık"
    if p.startswith(MOBIL_ONEK):
        return "mobil: X-HSC-Token + rol"
    if p.startswith("/ws"):
        return "WS: uzaktan token"
    return "uzaktan token (yerel ağ serbest)"


def satirlar() -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for r in app.routes:
        yol = getattr(r, "path", None)
        if not yol:
            continue
        metotlar = getattr(r, "methods", None)
        if metotlar:
            for m in sorted(set(metotlar) - {"HEAD", "OPTIONS"}):
                out.append((m, str(yol), siniflandir(str(yol))))
        else:
            out.append(("WS", str(yol), siniflandir(str(yol))))
    return sorted(set(out), key=lambda x: (x[1], x[0]))


def yaz(yol: Path | None = None) -> Path:
    hedef = yol or (ROOT / "docs" / "API_UCLARI.md")
    rows = satirlar()
    say: dict[str, int] = {}
    for _m, _p, k in rows:
        say[k] = say.get(k, 0) + 1
    satirlar_md = [
        "# API uçları ve yetki gereksinimleri",
        "",
        "Otomatik üretildi: `python scripts/api_listesi.py`. Kaynak: `backend/app/main.py`.",
        "",
        "Yetki mimarisi: yerel ağ istekleri serbesttir; **uzaktan** (X-Forwarded-For)",
        "istekler `X-HSC-Token` ister. Aşağıdaki `herkese açık` liste tek istisnadır",
        f"(`_UZAK_SERBEST = {list(_UZAK_SERBEST)}`). `/mobile/*` ayrıca oturum + rol +",
        "`config.yaml mobile_actions` bayrağı ister (varsayılan KAPALI → 403).",
        "",
        "| Sınıf | Uç sayısı |",
        "|---|---|",
    ]
    for k in sorted(say):
        satirlar_md.append(f"| {k} | {say[k]} |")
    satirlar_md += ["", "| Metot | Yol | Yetki |", "|---|---|---|"]
    for m, p, k in rows:
        satirlar_md.append(f"| {m} | `{p}` | {k} |")
    satirlar_md += ["", f"Toplam: **{len(rows)}** uç.",
                    "Gerçek emir yetkisi bu listeden BAĞIMSIZ olarak `ui/order_gate.py`"
                    " kapısındadır; hiçbir uç `allow_real_orders` açamaz.", ""]
    hedef.write_text("\n".join(satirlar_md), encoding="utf-8")
    return hedef


if __name__ == "__main__":
    y = yaz()
    print(f"yazildi: {y} · {len(satirlar())} uc")
