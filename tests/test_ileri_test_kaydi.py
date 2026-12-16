"""5.3 — Kağıt ileri test kaydı."""
from __future__ import annotations

from pathlib import Path

from scripts import ileri_test_kaydi as it


def test_kayit_yok_ifadesi(tmp_path):
    o = it.ozet(yol=tmp_path / "yok.jsonl")
    assert o["durum"] == "kayıt yok" and o["kayit"] == 0


def test_karar_ekleme_ve_alanlar(tmp_path):
    yol = tmp_path / "users" / "ileri_test_kaydi.jsonl"
    r = it.karar_kaydet("btc_try", "AL", "sma kesisimi", 3500000.0, zaman=1000, yol=yol)
    assert r["sembol"] == "BTC_TRY" and r["varsayilan_parametre"] == "P0-70 trend"
    rows = it.kayitlar(yol)
    assert len(rows) == 1 and rows[0]["fiyat"] == 3500000.0 and rows[0]["zaman"] == 1000


def test_30_gun_ozeti_ve_yasaklar():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        yol = Path(d) / "k.jsonl"
        it.karar_kaydet("ETH_TRY", "BEKLE", "trend yok", 150.0, zaman=1000, yol=yol)
        o = it.ozet(simdi=1000 + 31 * 86400, yol=yol)
        assert o["durum"] == "karşılaştırma hazır" and o["olgun_kayit"] == 1
        assert it.ozet(simdi=1000 + 86400, yol=yol)["durum"] == "30 gün dolmadı"
    src = Path(it.__file__).read_text(encoding="utf-8")
    for yasak in ("schedule", "aktif_parametreler.json", "order_gate", "allow_real_orders = True"):
        assert yasak not in src
