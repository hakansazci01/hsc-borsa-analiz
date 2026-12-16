"""8d — yükleme/hata/boş durum metinleri: TR kaynak + EN anahtarları tam."""
from __future__ import annotations

import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import i18n  # noqa: E402

STANDART = ("Yükleniyor…", "Veri yok", "Hata: {p0}", "Yeniden dene")
DURUM_ONEK = ("Yükleniyor", "Yukleniyor", "Hata", "Veri yok", "Boş", "Bos",
              "Bekleniyor")


def test_standart_durum_metinlerinin_ingilizcesi_var():
    en = i18n.sozluk("en")
    for anahtar in STANDART:
        assert en.get(anahtar), f"İngilizcesi eksik: {anahtar}"


def test_sayfalarda_cevrilmemis_durum_metni_yok():
    """st.info/error/warning/caption/spinner sabit metni durum önekiyle
    başlıyorsa i18n.m ile sarılmış olmalı (bugün ihlal: 0)."""
    ihlal = []
    for p in sorted((ROOT / "app_pages").glob("*.py")):
        agac = ast.parse(p.read_text(encoding="utf-8"))
        for d in ast.walk(agac):
            if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                    and d.func.attr in ("info", "error", "warning", "caption",
                                       "spinner", "markdown")
                    and d.args and isinstance(d.args[0], ast.Constant)
                    and isinstance(d.args[0].value, str)
                    and d.args[0].value.startswith(DURUM_ONEK)):
                ihlal.append(f"{p.name}:{d.lineno}: {d.args[0].value[:60]}")
    assert ihlal == [], ihlal


def test_i18n_m_anahtarlari_ingilizce_sozlukte():
    """Tüm sayfalarda i18n.m ile kullanılan sabit anahtarlar EN'de var."""
    en = i18n.sozluk("en")
    eksik = []
    for p in sorted((ROOT / "app_pages").glob("*.py")):
        agac = ast.parse(p.read_text(encoding="utf-8"))
        for d in ast.walk(agac):
            if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                    and d.func.attr == "m" and d.args
                    and isinstance(d.args[0], ast.Constant)
                    and isinstance(d.args[0].value, str)
                    and d.args[0].value not in en):
                eksik.append(f"{p.name}:{d.lineno}: {d.args[0].value[:60]}")
    assert eksik == [], eksik
