"""B.5 — Kağıt emir yönetimi: açık emirler, kısmi dolum, onaylı iptal, tekrar iptal."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import kagit_emir as ke  # noqa: E402


def _kur(tmp_path):
    y = tmp_path / "emirler.json"
    assert ke.emir_ekle("e1", "BTC_TRY", "buy", 10, 100, yol=y)["ok"] is True
    assert ke.emir_ekle("e2", "ETH_TRY", "sell", 2, 50, yol=y)["ok"] is True
    return y


def test_acik_emirler_listesi(tmp_path):
    y = _kur(tmp_path)
    acik = ke.acik_emirler(y)
    assert [e["oid"] for e in acik] == ["e1", "e2"]
    assert ke.emir_ekle("e1", "X", "buy", 1, 1, yol=y)["reason"] == "zaten_var"


def test_kismi_dolum_ve_tamamlanma(tmp_path):
    y = _kur(tmp_path)
    r = ke.kismi_dolum("e1", 4, yol=y)
    assert r["ok"] is True and r["emir"]["durum"] == "kismi"
    assert r["emir"]["filled_qty"] == 4.0
    assert ke.kismi_dolum("e1", 6, yol=y)["emir"]["durum"] == "doldu"
    assert len(ke.acik_emirler(y)) == 1
    assert ke.kismi_dolum("e1", 1, yol=y)["reason"] == "emir_kapali"


def test_fazla_dolum_reddedilir(tmp_path):
    y = _kur(tmp_path)
    assert ke.kismi_dolum("e1", 11, yol=y)["reason"] == "fazla_dolum"
    assert ke.kismi_dolum("yok", 1, yol=y)["reason"] == "emir_yok"


def test_onaysiz_iptal_reddedilir(tmp_path):
    y = _kur(tmp_path)
    r = ke.onayli_iptal("e1", onay=False, yol=y)
    assert r["ok"] is False and r["reason"] == "onay_yok"
    assert len(ke.acik_emirler(y)) == 2


def test_onayli_iptal_ve_tekrar_iptal_reddi(tmp_path):
    y = _kur(tmp_path)
    r = ke.onayli_iptal("e1", onay=True, yol=y)
    assert r["ok"] is True and r["emir"]["durum"] == "iptal"
    r2 = ke.onayli_iptal("e1", onay=True, yol=y)
    assert r2["ok"] is False and r2["reason"] == "zaten_iptal"
    ke.kismi_dolum("e2", 2, yol=y)
    assert ke.onayli_iptal("e2", onay=True, yol=y)["reason"] == "emir_doldu"
    assert ke.ozet(y) == {"toplam": 2, "acik": 0, "doldu": 1, "iptal": 1}


def test_panel_apptest_kagit_emir_karti():
    from streamlit.testing.v1 import AppTest

    a = AppTest.from_file(
        str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Kağıt emirler" in str(x.value) for x in a.subheader)
