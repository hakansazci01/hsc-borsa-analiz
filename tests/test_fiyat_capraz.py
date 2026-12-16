"""A.5 — Fiyat kaynağı çapraz doğrulama: eşik, giriş engeli, uyarı, kaynak yok."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import entry_orders, price_crosscheck as pc  # noqa: E402


def test_esik_config_ve_varsayilan(tmp_path):
    c = tmp_path / "config.yaml"
    c.write_text("guards:\n  fiyat_fark_esigi_pct: 1.5\n", encoding="utf-8")
    assert pc.esik_oku(c) == 1.5
    assert pc.esik_oku(tmp_path / "yok.yaml") == pc.GIRIS_ESIK_PCT == 2.0
    bad = tmp_path / "bozuk.yaml"
    bad.write_text("guards: [", encoding="utf-8")
    assert pc.esik_oku(bad) == 2.0


def test_esik_alti_uyumlu():
    r = pc.giris_kapisi("BTC_TRY", primary=100.0, secondary=101.0, esik_pct=2.0)
    assert r["giris_ok"] is True and r["durum"] == "uyumlu"
    assert r["fark_pct"] < 2.0 and r["uyari"] == ""


def test_esik_ustu_giris_yok_uyari():
    r = pc.giris_kapisi("BTC_TRY", primary=100.0, secondary=105.0, esik_pct=2.0)
    assert r["giris_ok"] is False and r["durum"] == "fark_asimi"
    assert r["fark_pct"] > 2.0 and "giriş yok" in r["uyari"].lower()


def test_kaynak_yoksa_karsilastirilamadi():
    r = pc.giris_kapisi("BTC_TRY", primary=None, secondary=100.0)
    assert r["durum"] == "karsilastirilamadi" and r["fark_pct"] is None
    assert "karşılaştırılamadı" in r["uyari"].lower()
    r2 = pc.giris_kapisi("BTC_TRY", primary=0, secondary=-5)
    assert r2["durum"] == "karsilastirilamadi"


def test_iki_kaynak_yoksa_denetim_karsilastirilamadi():
    def yok(_):
        raise OSError("kaynak yok")
    r = pc.giris_denetimi("BTC_TRY", primary_fn=yok, secondary_fn=yok)
    assert r["durum"] == "karsilastirilamadi" and r["giris_ok"] is True


def test_giris_emri_fark_ustunde_emir_gondermez():
    cagrildi = []

    def order_fn(*a, **k):
        cagrildi.append(1)
        return {"ok": True}

    r = entry_orders.giris_emri(
        "BTC_TRY", 0, 1.0, ref_price=100.0, order_fn=order_fn,
        price_fn=lambda s: 100.0, capraz_fiyat_fn=lambda s: 110.0,
        esik_pct=2.0, bekle=False)
    assert r["ok"] is False and cagrildi == []
    assert "giriş yok" in r["uyari"].lower() and r["capraz"]["durum"] == "fark_asimi"
