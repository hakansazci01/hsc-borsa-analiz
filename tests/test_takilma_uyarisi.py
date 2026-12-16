"""Takılma uyarısı: taze tur → sessiz, eski/yok → uyarı, kalp atışı satırı."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import takilma_uyarisi as tu  # noqa: E402


def _yaz(tmp_path, tur=42, yas_sn=10.0, at=None):
    p = tmp_path / "koruma.json"
    an = 1_000_000.0
    p.write_text(json.dumps({"tur": tur,
                             "at": an - yas_sn if at is None else at}),
                 encoding="utf-8")
    return p, an


def test_taze_tur_uyari_yok(tmp_path):
    p, an = _yaz(tmp_path, yas_sn=10)
    d = tu.durum(p, simdi=an)
    assert d["uyari"] is False and d["tur"] == 42
    assert d["yas_sn"] == 10.0


def test_eski_tur_uyari_var(tmp_path):
    p, an = _yaz(tmp_path, yas_sn=500)
    d = tu.durum(p, simdi=an, esik_sn=120)
    assert d["uyari"] is True
    assert "500 sn ilerlemedi" in d["mesaj"]


def test_dosya_yoksa_uyari_var(tmp_path):
    d = tu.durum(tmp_path / "yok.json", simdi=1_000_000.0)
    assert d["uyari"] is True and "durumu yok" in d["mesaj"]


def test_bozuk_dosya_uyari_var(tmp_path):
    p = tmp_path / "bozuk.json"
    p.write_text("{bozuk", encoding="utf-8")
    assert tu.durum(p, simdi=1_000_000.0)["uyari"] is True


def test_esik_siniri(tmp_path):
    p, an = _yaz(tmp_path, yas_sn=120)
    assert tu.durum(p, simdi=an, esik_sn=120)["uyari"] is False
    p2, an2 = _yaz(tmp_path, yas_sn=121)
    p2 = tmp_path / "koruma.json"
    p2.write_text(json.dumps({"tur": 1, "at": an2 - 121}), encoding="utf-8")
    assert tu.durum(p2, simdi=an2, esik_sn=120)["uyari"] is True


def test_esik_configten_okunur(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("guards:\n  koruma_takilma_esik_sn: 300\n", encoding="utf-8")
    assert tu.esik_oku(p) == 300.0


def test_esik_bozuk_veya_yoksa_varsayilan(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("guards:\n  koruma_takilma_esik_sn: abc\n", encoding="utf-8")
    assert tu.esik_oku(p) == tu.ESIK_SN
    assert tu.esik_oku(tmp_path / "yok.yaml") == tu.ESIK_SN


def test_durum_config_esigini_kullanir(tmp_path, monkeypatch):
    p = tmp_path / "c.yaml"
    p.write_text("guards:\n  koruma_takilma_esik_sn: 50\n", encoding="utf-8")
    monkeypatch.setattr(tu, "CONFIG", p)
    k = tmp_path / "k.json"
    k.write_text(json.dumps({"tur": 1, "at": 1_000_000.0 - 60}),
                 encoding="utf-8")
    d = tu.durum(k, simdi=1_000_000.0)  # esik_sn verilmedi → config 50
    assert d["esik_sn"] == 50.0 and d["uyari"] is True


def test_kalp_atisi_satiri_yazilir(tmp_path):
    p, an = _yaz(tmp_path, yas_sn=5)
    kalp = tmp_path / "kalp.jsonl"
    tu.durum(p, simdi=an, kalp_yaz=True, kalp=kalp)
    satir = json.loads(kalp.read_text(encoding="utf-8").splitlines()[-1])
    assert satir["tur"] == 42 and satir["uyari"] is False
    assert set(satir) == {"ts", "at", "tur", "yas_sn", "uyari"}
