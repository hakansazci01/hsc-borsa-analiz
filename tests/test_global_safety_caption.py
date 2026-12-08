"""::DEV117 — her sayfada paper-only / NO-GO güvencesi görünür.

L12/L11 — sabit `Kurgusal...` iddia yerine `truth_engine` dynamic `mode`,
`kill`, `halt`, `edge`, `paper`, `reasons`, `paper_only`, `kill_reason`
summary + paper/live/NO-GO rendering. Banner `_safety()` her sayfada.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_global_caption_wiring():
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert "if not _is_main_page():" in src
    # Her sayfa dynamic safety strip; sabit paper-only metni zorunlu değil.
    assert src.count("_safety()") >= 2
    # Ana sayfada zaten _safety() var; her sayfada var; yinelenmesin.
    assert "if _is_main_page():\n    _safety()" in src
