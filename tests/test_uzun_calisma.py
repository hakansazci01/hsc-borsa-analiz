"""Uzun çalışma simülasyonu: hız, satır/boyut hesabı, bellek raporu."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import uzun_calisma_testi as uz  # noqa: E402


def test_kisa_simulasyon_hizli_ve_sayilar_dogru(tmp_path):
    r = uz.simule(tur=300, kapanis=30, bildirim=30, kok=tmp_path / "kosu")
    assert r["sure_sn"] < 5
    assert r["defter_satir"] == 30 and r["bildirim_satir"] == 30
    assert r["uyarilar"] == [] and r["ok"] is True


def test_dosya_boyutlari_ve_kok_olusur(tmp_path):
    r = uz.simule(tur=100, kapanis=5, bildirim=5, kok=tmp_path / "k")
    assert pathlib.Path(r["kok"]).is_dir()
    assert r["boyutlar"]["ledger.jsonl"] > 0
    assert r["boyutlar"]["bildirimler.jsonl"] > 0


def test_bellek_zirvesi_raporlanir(tmp_path):
    r = uz.simule(tur=500, kapanis=50, bildirim=50, kok=tmp_path / "b")
    assert r["bellek_zirve_bayt"] > 0
    assert r["bellek_artis_bayt"] >= 0
