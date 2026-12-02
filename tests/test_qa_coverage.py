# -*- coding: utf-8 -*-
"""::DEV119 — QA taraması ana betiği de kapsamalı."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_qa_scans_main_entry_too():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "qa_tarama_module", ROOT / "tests" / "qa_tarama.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    names = [name for name, _ in mod.PAGE_FILES]
    assert "streamlit_app" in names
    assert any(path.name == "streamlit_app.py" for _, path in mod.PAGE_FILES)
    qa_src = (ROOT / "tests" / "qa_tarama.py").read_text(encoding="utf-8")
    assert "ANA BETİĞİ" in qa_src
    assert 'os.environ.setdefault("HSC_ALERT_SCHEDULER", "0")' in qa_src  # ::DEV147
    assert "Replay parmak izi" in qa_src  # ::DEV171
