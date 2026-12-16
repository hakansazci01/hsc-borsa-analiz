"""Bildirim tercihleri: önem eşiği, kaynak filtresi, sessiz saat, bozuk dosya."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import bildirim_tercihleri as bt  # noqa: E402


def test_onem_esigi():
    t = {**bt.VARSAYILAN, "onem_esigi": "uyari"}
    assert bt.gosterilsin_mi({"onem": "bilgi"}, t) is False
    assert bt.gosterilsin_mi({"onem": "uyari"}, t) is True
    assert bt.gosterilsin_mi({"onem": "kritik"}, t) is True


def test_kaynak_filtresi():
    t = {**bt.VARSAYILAN, "kaynaklar": {"koruma": False}}
    assert bt.gosterilsin_mi({"onem": "kritik", "kaynak": "koruma"}, t) is False
    assert bt.gosterilsin_mi({"onem": "kritik", "kaynak": "baska"}, t) is True


def test_sessiz_saat_ici_kritik_haric():
    t = dict(bt.VARSAYILAN)
    assert bt.gosterilsin_mi({"onem": "bilgi"}, t, an_dk=23 * 60 + 30) is False
    assert bt.gosterilsin_mi({"onem": "kritik"}, t, an_dk=23 * 60 + 30) is True


def test_sessiz_saat_disi():
    assert bt.gosterilsin_mi({"onem": "bilgi"}, dict(bt.VARSAYILAN),
                             an_dk=12 * 60) is True


def test_gece_yarisini_asan_aralik():
    assert bt.sessiz_mi(7 * 60, "23:00", "08:00") is True
    assert bt.sessiz_mi(12 * 60, "23:00", "08:00") is False
    assert bt.sessiz_mi(23 * 60, "23:00", "08:00") is True


def test_bozuk_tercih_dosyasi_varsayilan(tmp_path):
    p = tmp_path / "bozuk.json"
    p.write_text("{bozuk", encoding="utf-8")
    t = bt.yukle(p)
    assert t["onem_esigi"] == "bilgi" and t["kaynaklar"] == {}
    assert bt.gosterilsin_mi({"onem": "kritik"}, t) is True
    assert bt.yukle(tmp_path / "yok.json")["sessiz_bas"] == "23:00"
