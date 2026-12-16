"""
Gizli anahtarlara güvenli erişim.

Öncelik: Streamlit st.secrets (.streamlit/secrets.toml - gitignore).
Yedek: ortam değişkenleri / .env (mevcut Config altyapısı ile uyumlu).
Anahtarlar asla kaynak koda gömülmez ve arayüzde gösterilmez.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
SECRETS_PATH = ROOT / ".streamlit" / "secrets.toml"


def _toml_fallback() -> dict[str, Any]:
    try:
        import tomllib
    except ImportError:
        return {}
    if not SECRETS_PATH.exists():
        return {}
    try:
        return tomllib.loads(SECRETS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def get(section: str, key: str, default: str = "") -> str:
    """P0-68 şifreli kasa -> st.secrets -> ortam değişkeni -> TOML sırasıyla okur.

    Şifreli kasa bozuksa/çözülemezse FAIL-CLOSED: anahtar yok sayılır, uyarı
    verilir, default döner (düz metne uydurma değer üretilmez).
    """
    import logging

    try:
        from ui import anahtar_kasasi as ak

        if ak.kasa_var():
            veri, hata = ak.kasa_oku()
            if hata:
                logging.getLogger(__name__).warning(
                    "şifreli anahtar kasası çözülemedi (%s) — anahtar yok sayıldı",
                    hata)
                return str(default)
            bulunan = (veri.get(section) or {}).get(key, "")
            if bulunan:
                return str(bulunan)
    except Exception:  # noqa: BLE001 — kasa okunamazsa düz metne düşme
        return str(default)
    env_name = f"{section.upper()}_{key.upper()}"
    try:
        value = st.secrets.get(section, {}).get(key, "")
        if value:
            return str(value)
    except Exception:
        pass
    import os

    value = os.getenv(env_name, "")
    if value:
        return str(value)
    return str(_toml_fallback().get(section, {}).get(key, default) or default)


def status(section: str, keys: tuple[str, ...]) -> dict[str, Any]:
    """Anahtarların varlığını (değerini göstermeden) raporlar."""
    present = {k: bool(get(section, k)) for k in keys}
    return {"section": section, "keys": present, "configured": all(present.values())}
