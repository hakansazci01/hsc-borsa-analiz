"""4 dilli i18n kapsama: anahtar eşitliği + panelde ham Türkçe metin taraması."""
from __future__ import annotations

import ast
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import i18n  # noqa: E402

TR_HARF = set("çğıöşüÇĞİÖŞÜ")
GOSTER = {
    "title", "header", "subheader", "write", "caption", "markdown", "text",
    "info", "warning", "error", "success", "metric", "button",
    "download_button", "link_button", "toggle", "checkbox", "radio",
    "selectbox", "multiselect", "slider", "number_input", "text_input",
    "text_area", "date_input", "time_input", "file_uploader", "color_picker",
    "form_submit_button", "expander", "popover", "tabs", "spinner", "toast",
    "badge", "progress", "status", "dataframe", "data_editor", "table",
    "set_page_config", "Page", "image", "audio", "video", "help", "columns",
    "container", "empty", "sidebar",
}
PANEL_DOSYALARI = (
    sorted((ROOT / "app_pages").glob("*.py"))
    + sorted((ROOT / "ui").glob("panel_*.py"))
    + [ROOT / "streamlit_app.py"]
)


def _dokumansi(tree: ast.AST) -> set[int]:
    out: set[int] = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if (n.body and isinstance(n.body[0], ast.Expr)
                    and isinstance(n.body[0].value, ast.Constant)
                    and isinstance(n.body[0].value.value, str)):
                out.add(id(n.body[0].value))
    return out


def _cagri_mi(n: ast.Call) -> bool:
    f = n.func
    return isinstance(f, ast.Attribute) and f.attr in GOSTER


def test_dort_dil_anahtar_esitligi_ve_bos_yok():
    sozlukler = {d: i18n.sozluk(d) for d in i18n.DILLER}
    kumeler = {d: set(s) for d, s in sozlukler.items()}
    for d in ("en", "de", "ar"):
        fark = kumeler[d] ^ kumeler["tr"]
        assert not fark, (d, sorted(fark)[:10])
    assert len(kumeler["tr"]) >= 2500
    for d, s in sozlukler.items():
        bos = [k for k, v in s.items() if not str(v).strip()]
        assert bos == [], (d, bos[:5])


def test_panel_kullanilan_anahtarlar_dort_dilde_tam():
    sozlukler = {d: i18n.sozluk(d) for d in i18n.DILLER}
    eksik = []
    for p in PANEL_DOSYALARI:
        t = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(t):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                    and n.func.attr in ("m", "cevir") and n.args
                    and isinstance(n.args[0], ast.Constant)
                    and isinstance(n.args[0].value, str)):
                k = n.args[0].value
                for d in i18n.DILLER:
                    if k not in sozlukler[d]:
                        eksik.append(f"{p.name}:{n.lineno}:{d}:{k[:40]}")
    assert eksik == [], eksik[:20]


def test_panelde_ham_turkce_metin_yok():
    """Görüntüleme çağrılarındaki Türkçe sabitler i18n.m içinde olmalı."""
    ham = []
    for p in PANEL_DOSYALARI:
        t = ast.parse(p.read_text(encoding="utf-8"))
        docs = _dokumansi(t)

        def tara(node: ast.AST, icinde_i18n: bool = False) -> None:
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if (id(node) not in docs and not icinde_i18n
                        and any(c in TR_HARF for c in node.value)
                        and len(node.value.strip()) >= 2
                        and not node.value.strip().startswith("<")):
                    ham.append(f"{p.name}:{node.lineno}: {node.value[:50]}")
                return
            if isinstance(node, (ast.JoinedStr, ast.FormattedValue)):
                return
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("m", "cevir")):
                icinde_i18n = True
            for c in ast.iter_child_nodes(node):
                tara(c, icinde_i18n)

        for n in ast.walk(t):
            if isinstance(n, ast.Call) and _cagri_mi(n):
                for a in list(n.args) + [k.value for k in n.keywords]:
                    tara(a, False)
    assert ham == [], ham[:20]
