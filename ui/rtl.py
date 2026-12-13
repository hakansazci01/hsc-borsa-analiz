"""RTL (sağdan sola) yerleşim desteği (F5) — Arapça için panel yönü.

Streamlit varsayılan olarak LTR'dir. Dil Arapça seçildiğinde ince bir CSS
katmanı uygulanır: metin yönü, hizalama ve tablo yönü sağdan sola döner.
Grafikler ve sayısal alanlar Latin rakamlarıyla olduğu gibi kalır.

Ağ yok, emir yok; yalnızca stil.
"""
from __future__ import annotations

from typing import Any

RTL_DILLER = ("ar", "he", "fa")

_CSS = """
<style>
  .stApp, [data-testid="stAppViewContainer"] { direction: rtl; }
  .stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3,
  .stApp h4, .stApp h5, .stApp h6, .stApp label,
  [data-testid="stMarkdownContainer"] {
    direction: rtl; text-align: right;
  }
  [data-testid="stSidebar"] { direction: rtl; }
  [data-testid="stDataFrame"], [data-testid="stTable"],
  pre, code, .stCode { direction: ltr; text-align: left; }
  input, textarea { direction: rtl; text-align: right; }
  input[type="number"], input[type="password"] { direction: ltr; text-align: left; }
</style>
"""


def rtl_gerekli(dil: str | None = None) -> bool:
    """Seçili dil sağdan-sola mı?"""
    d = str(dil or "").strip().lower()
    if not d:
        try:
            from ui import i18n

            d = str(i18n.dil())
        except Exception:
            d = "tr"
    return d in RTL_DILLER


def css(dil: str | None = None) -> str:
    """RTL ise CSS katmanı, değilse boş metin (Türkçe/İngilizce/Almanca değişmez)."""
    return _CSS if rtl_gerekli(dil) else ""


def uygula(dil: str | None = None) -> dict[str, Any]:
    """Streamlit sayfasına RTL stilini uygula (yalnızca bağlam varsa)."""
    gerekli = rtl_gerekli(dil)
    if gerekli:
        try:
            import streamlit as st

            st.html(css(dil))
        except Exception:
            pass
    return {"rtl": gerekli, "dil": dil or "", "live_allowed": False, "go": False}


__all__ = ["RTL_DILLER", "rtl_gerekli", "css", "uygula"]
