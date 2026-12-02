# -*- coding: utf-8 -*-
"""::DEV116 — EXE, dağıtılan güncel kaynağı gerçekten içeriyor mu?"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXE = ROOT / "dist_windows" / "HSC_Borsa_Analiz.exe"


def test_exe_embeds_current_streamlit_source():
    if not EXE.exists():
        return  # derleme yapılmamış ortamda atlanır (bilgi)
    from PyInstaller.archive.readers import CArchiveReader

    reader = CArchiveReader(str(EXE))
    embedded = reader.extract("streamlit_app.py")
    current = (ROOT / "streamlit_app.py").read_bytes()
    assert embedded == current, "EXE içindeki kaynak disktekiyle aynı değil"
    text = embedded.decode("utf-8")
    for marker in ("alert_feed.price_map(", "apply_notify(",
                   "_at.message(_a)", "user=st.session_state.user"):
        assert marker in text, f"EXE güncel özelliği içermiyor: {marker}"
