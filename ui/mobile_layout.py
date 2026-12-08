"""MOBİL DÜZEN — Streamlit arayüzünü telefonda okunur hale getirir.

Streamlit masaüstü için tasarlandığında yan çubuk ekranın yarısını kaplar,
sütunlar üst üste biner. Telefon (WebView) için: yan çubuk gizlenir, tek
sütunlu akış, büyük dokunma alanları ve Streamlit düğmesiyle açılan menü.
Salt görseldir; karar, kilit veya emir değiştirmez.
"""
from __future__ import annotations

import streamlit as st

BASE_CSS = """
<style>
[data-testid="stSidebar"] { overflow-y: auto !important; }
/* L1 — telefon-layout'ta hamburger kurtarma; wide viewport'ta gizle. */
.st-key-mobile_menu_toggle_narrow { display: none !important; }
@media (max-width: 820px), (max-height: 500px) {
  /* L4 — `extra`, caption, HIGH_CONTRAST, `.block-container` font-size yalnızca
     küçük viewport'ta; desktop için scope dışına çıkmamalı. */
  [data-testid="stCaptionContainer"] p,
  [data-testid="stMarkdownContainer"] p { color: #cbd5e1 !important; }
  __EXTRA__
  .st-key-mobile_menu_toggle_narrow { display: block !important; }
  __SIDEBAR__
  .block-container {
    max-width: 100% !important; padding: 0.6rem 0.7rem 5rem !important;
  }
  h1 { font-size: 1.35rem !important; }
  h2, h3 { font-size: 1.1rem !important; }
  [data-testid="stHorizontalBlock"] {
    flex-wrap: wrap !important; gap: 0.35rem !important;
  }
  [data-testid="stColumn"] {
    flex: 1 1 46% !important; min-width: 0 !important;   /* L3 */
  }
  [data-testid="stMetric"] {
    min-width: 110px !important; padding: 0.4rem !important;
  }
  [data-testid="stDataFrame"] { overflow-x: auto !important; }
  .stButton button, .stLinkButton a {
    min-height: 44px !important; min-width: 44px !important;
    max-width: 100% !important;
    overflow-wrap: anywhere !important; word-break: break-word !important;
    hyphens: auto !important;
  }
  /* L6/L7 — button içi metin taşması önle */
  .stButton p, .stButton span, .stLinkButton p, .stLinkButton span,
  .stDownloadButton p, .stDownloadButton span,
  .stFormSubmitButton p, .stFormSubmitButton span {
    overflow-wrap: anywhere !important; word-break: break-word !important;
    min-width: 0 !important; max-width: 100% !important;
    margin: 0 !important; padding: 0 !important;
  }
  .stButton button span.stMarkdownEllipsis,
  .stButton button div.stMarkdownEllipsis {
    max-width: 100% !important; overflow-wrap: anywhere !important;
  }
  .hsc-mobile-toggle button {
    min-width: 56px !important; min-height: 44px !important;
  }
  .st-key-hscBottomNav {
    position: fixed !important; bottom: 0 !important; left: 0 !important;
    right: 0 !important; z-index: 9998 !important;
    background: #0b1220 !important; border-top: 1px solid #1e293b !important;
    padding: 5px 4px calc(5px + env(safe-area-inset-bottom)) !important;
    display: flex !important; justify-content: space-around !important;
    gap: 2px !important;
  }
  .st-key-hscBottomNav a {
    display: flex !important; flex-direction: column !important;
    align-items: center !important; justify-content: center !important;
    min-width: 44px !important; min-height: 48px !important;
    font-size: 11px !important; text-align: center !important;
    text-decoration: none !important; color: #cbd5e1 !important;
  }
  .st-key-hscBottomNav a:hover { color: #60a5fa !important; }
  /* L2 — bottom nav conflict: scope stColumn/stHorizontalBlock + reserve height */
  .st-key-hscBottomNav [data-testid="stHorizontalBlock"] {
    flex-wrap: nowrap !important; gap: 0 !important;
  }
  .st-key-hscBottomNav [data-testid="stColumn"] {
    flex: 1 1 0 !important; min-width: 0 !important;
  }
  .st-key-hscBottomNav { max-height: 72px !important; }
  .block-container { padding-bottom: max(5rem, calc(76px + env(safe-area-inset-bottom))) !important; }
}
</style>
"""

TEXT_SCALES = (0.9, 1.0, 1.15, 1.3)
HIGH_CONTRAST_CSS = (
    '.block-container { background: #000 !important; color: #fff !important; } '
    '[data-testid="stSidebar"] { background: #000 !important; '
    'color: #fff !important; } '
    '[data-testid="stMetricValue"], h1, h2, h3 { color: #fff !important; }'
)
SIDEBAR_HIDDEN = '[data-testid="stSidebar"] { display: none !important; }'
SIDEBAR_OPEN = ('[data-testid="stSidebar"] { display: block !important; '
                'position: fixed !important; top: 0; left: 0; '
                'height: 100vh !important; width: 86vw !important; '
                'z-index: 9999 !important; box-shadow: 0 0 30px rgba(0,0,0,.55); }')


def inject(open_menu: bool = False, scale: float = 1.0,
           high_contrast: bool = False) -> None:
    """Yalnızca mobil oturumda çağrılır; masaüstü etkilenmez."""
    try:
        factor = float(scale)
    except (TypeError, ValueError):
        factor = 1.0
    factor = min(TEXT_SCALES, key=lambda x: abs(x - factor))
    extra = (f".block-container {{ font-size: calc(16px * {factor}) !important; }}"
             + (HIGH_CONTRAST_CSS if high_contrast else ""))
    st.html(BASE_CSS.replace("__SIDEBAR__",
                             SIDEBAR_OPEN if open_menu else SIDEBAR_HIDDEN)
            .replace("__EXTRA__", extra))
