# -*- coding: utf-8 -*-
"""::DEV186 — Sade Türkçe hazırlık analizini yazar (modu AÇMAZ)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main() -> None:
    from ui import gercek_mod_hazirlik as h

    target = ROOT / "reports" / "GERCEK_MOD_HAZIRLIK.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(h.report(), encoding="utf-8")
    print(f"[HSC-HAZIRLIK] {target}")


if __name__ == "__main__":
    main()
