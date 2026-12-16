"""8c — panel sağlık şeridi: ok / hata / boş durumları ve gerçek dosya kaynakları."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import saglik_seridi as ss  # noqa: E402


def _patla(exc: Exception):
    def _f():
        raise exc
    return _f


def test_bes_kart_saglikli():
    kartlar = ss.topla({
        "API /health": lambda: {"ok": True, "version": "abc1234"},
        "Panel :8501": lambda: {"port": 8501},
        "Koruma turu": lambda: {"tur": 42, "at": 0},
        "Açık pozisyon": lambda: 2,
        "Son hata": lambda: "son hata satiri",
    })
    assert len(kartlar) == 5
    assert all(k["durum"] == "ok" for k in kartlar)
    assert kartlar[0]["deger"] == "200 OK · sürüm abc1234"
    assert kartlar[3]["deger"] == "2 pozisyon"


def test_hata_karti_istisna_metni_tasir():
    kartlar = ss.topla({"API /health": _patla(RuntimeError("baglanti yok"))})
    assert kartlar[0]["durum"] == "hata"
    assert "RuntimeError" in kartlar[0]["detay"]
    assert kartlar[0]["deger"] == "—"


def test_bos_kart_veri_yok_der():
    kartlar = ss.topla({"Son hata": lambda: ""})
    assert kartlar[4]["durum"] == "bos"
    assert kartlar[4]["deger"] == "—"


def test_sifir_pozisyon_bos_degil():
    kartlar = ss.topla({"Açık pozisyon": lambda: 0})
    assert kartlar[3]["durum"] == "ok"
    assert kartlar[3]["deger"] == "0 pozisyon"


def test_koruma_ve_son_hata_gercek_dosyalardan(tmp_path, monkeypatch):
    monkeypatch.setattr(ss, "KORUMA", tmp_path / "koruma.json")
    monkeypatch.setattr(ss, "AUTOSTART", tmp_path / "autostart.log")
    (tmp_path / "koruma.json").write_text('{"tur": 7, "at": 1}', encoding="utf-8")
    (tmp_path / "autostart.log").write_text(
        "satir1\n[..] Sonuç: BAŞARISIZ — deneme\n[..] Başlatıldı\n",
        encoding="utf-8")
    assert ss.koruma_kaynagi()["tur"] == 7
    assert "BAŞARISIZ" in ss.son_hata_kaynagi()


def test_son_hata_yoksa_bos_doner(tmp_path, monkeypatch):
    monkeypatch.setattr(ss, "AUTOSTART", tmp_path / "autostart.log")
    (tmp_path / "autostart.log").write_text("hepsi yolunda\n", encoding="utf-8")
    assert ss.son_hata_kaynagi() == ""
