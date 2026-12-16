"""Tanılama paketi: maskeleme, sır sızdırmama, bozuk log, boyut sınırı, özet."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import tanilama as tn  # noqa: E402


def test_maskele_alanlari():
    ham = ("password=abc123 token: 'xyz' api_key=KEY123 cookie=session=1 "
           "email hakan@example.com hex " + "a" * 40
           + " path users/totp_master.key")
    m = tn.maskele(ham)
    for s in ("abc123", "xyz", "KEY123", "hakan@example.com", "a" * 40,
              "totp_master.key"):
        assert s not in m, s
    assert tn.MASKE in m


def test_paket_sahte_sirlari_sizdirmaz(tmp_path):
    (tmp_path / "users").mkdir()
    (tmp_path / "users" / "backend.log").write_text(
        "2026-01-01 HATA token=COKGIZLI123 password=PAROLA42 "
        "kullanici@x.com\n" + "a" * 40 + "\n", encoding="utf-8")
    p = tn.paket_olustur(tmp_path)
    for s in ("COKGIZLI123", "PAROLA42", "kullanici@x.com", "a" * 40):
        assert s not in p, s
    assert tn.MASKE in p


def test_bozuk_log_satiri_cokertmez(tmp_path):
    (tmp_path / "users").mkdir()
    (tmp_path / "users" / "backend.log").write_bytes(b"\xff\xfe bozuk \x00 satir\n")
    p = tn.paket_olustur(tmp_path)
    assert "# HSC Tanılama Paketi" in p


def test_log_yoksa_veri_yok(tmp_path):
    p = tn.paket_olustur(tmp_path)
    assert "veri yok" in p
    assert tn.durum_istatistikleri(tmp_path) == []


def test_boyut_siniri():
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        tmp = pathlib.Path(d)
        (tmp / "users").mkdir()
        (tmp / "users" / "backend.log").write_text(
            ("HATA " + "x" * 5000 + "\n") * 100, encoding="utf-8")
        p = tn.paket_olustur(tmp, boyut_siniri=500)
        assert len(p.encode("utf-8")) <= 500
        assert "boyut sınırı" in p


def test_sir_dosyalari_okunmaz(tmp_path):
    (tmp_path / "users").mkdir()
    (tmp_path / "users" / "accounts_vault.json.enc").write_bytes(b"GIZLI")
    assert tn.durum_istatistikleri(tmp_path) == []
    p = tn.paket_olustur(tmp_path)
    assert "GIZLI" not in p


def test_durum_ozeti_sayar(tmp_path):
    (tmp_path / "users").mkdir()
    (tmp_path / "users" / "koruma_surucusu.json").write_text(
        '{"tur": 1}\n', encoding="utf-8")
    d = tn.durum_istatistikleri(tmp_path)
    assert len(d) == 1 and d[0]["satir"] == 1 and d[0]["boyut"] > 0

def test_panel_apptest_tanilama_dugmesi():
    from streamlit.testing.v1 import AppTest

    a = AppTest.from_file(
        str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Tanılama" in str(x.value) for x in a.subheader)
