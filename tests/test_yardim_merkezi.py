"""1.1 — Yardım merkezi: 7 başlık, adımlar, belge, arama, sır sormaz."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import yardim_merkezi as ym  # noqa: E402


def test_yedi_baslik_ve_adim_sinirlari():
    assert ym.konu_sayisi() == 7
    for k in ym.KONULAR:
        assert 3 <= len(k["adimlar"]) <= 6, k["baslik"]
        assert k["belge"].startswith("docs/") and k["belge"].endswith(".md")
    basliklar = {k["baslik"] for k in ym.KONULAR}
    assert {"Bağlantı yok", "Yedek başarısız", "2FA açıkken giriş", "Kasa çözülemedi",
            "Defter doğrulanamadı", "Panel açılmıyor", "Veri çekilemedi"} <= basliklar


def test_arama_sozluk_icinde_suzer():
    assert len(ym.ara("")) == 7
    assert [k["baslik"] for k in ym.ara("2FA")] == ["2FA açıkken giriş"]
    assert "Bağlantı yok" in [k["baslik"] for k in ym.ara("bağlantı")]
    assert ym.ara("olmayan-kelime-xyz") == []


def test_sir_sormaz():
    metin = " ".join(str(k) for k in ym.KONULAR).lower()
    for yasak in ("api key gir", "parolanızı yazın", "token girin", "şifrenizi girin"):
        assert yasak not in metin


def test_yardim_sayfasi_apptest():
    from streamlit.testing.v1 import AppTest

    a = AppTest.from_file(str(ROOT / "app_pages" / "yardim.py"), default_timeout=120).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Yardım" in str(x.value) for x in a.title)
    assert a.text_input[0].label == "Ara"
    a.text_input[0].input("yedek").run()
    assert len(a.exception) == 0
    assert any("Yedek başarısız" in str(x.label) for x in a.expander)
