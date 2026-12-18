"""Tur 2 ölçüm betiği ve sonuç JSON'u için hızlı doğrulama testleri (ağ yok)."""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import strateji_arastirma_2026_12_18 as t2  # noqa: E402

JSON_YOL = ROOT / "results" / "strateji_arastirma_2026_12_18.json"


def _sonuc():
    return json.loads(JSON_YOL.read_text(encoding="utf-8"))


def test_meta_ve_n_toplam():
    r = _sonuc()
    assert r["meta"]["n_tur1"] == 194
    assert r["meta"]["n_tur2_ek"] == 60
    assert r["meta"]["n_toplam"] == 254
    assert r["meta"]["dsr_min"] == 0.95 and r["meta"]["pbo_max"] == 0.10


def test_karar_ve_taker020_esigi():
    r = _sonuc()
    k = r["karar"]
    assert k["maker_gecti"] is True
    assert k["maker_0_10_secimli_oos"]["islem"] == 5690
    assert math.isclose(k["maker_0_10_secimli_oos"]["net_ort"], 0.18602, abs_tol=1e-5)
    assert k["maker_0_10_secimli_oos"]["pbo"] == 0.0
    assert k["taker020_gecti"] is False
    assert k["taker_0_20_secimli_oos"]["dsr"] < 0.95
    assert k["taker_0_20_secimli_oos"]["pbo"] <= 0.10
    assert k["nihai"] == "veri/gerçekçilik yetersiz, doğrulanamadı"


def test_maliyet_egrisi_ve_basabas():
    m = _sonuc()["maliyet_icra"]
    assert 0.30 < m["ham_ort_puan"] < 0.33
    ort = [m["maliyet_egrisi"][k]["ort"] for k in ("0.10", "0.20", "0.30", "0.40")]
    assert ort == sorted(ort, reverse=True)
    assert m["maliyet_egrisi"]["0.30"]["ort"] > 0
    assert m["maliyet_egrisi"]["0.32"]["ort"] < 0
    assert m["maliyet_egrisi"]["0.40"]["ort"] < 0
    assert "veri yok" in m["dolum_verisi"]


def test_komsular_grid_ve_veri_yok():
    k = _sonuc()["komsular"]
    assert len(k["grid"]["maker"]) == 16
    assert k["grid_ozet"]["maker"]["pozitif_sayisi"] == 12
    assert len(k["grid"]["taker"]) == 16
    assert k["grid_ozet"]["taker"]["pozitif_sayisi"] == 7
    assert "19" in k["veri_yok"]["giris_19"] and "veri yok" in k["veri_yok"]["giris_19"]
    assert k["yon"]["maker"]["long"]["ort"] > 0 > k["yon"]["maker"]["short"]["ort"]


def test_capraz_kaynak_ve_bar_turu():
    c = _sonuc()["capraz"]
    yf = c["yfinance_1h"]["maker"]
    assert yf["eslesen_islem"] > 6000
    assert yf["eslesen_korelasyon"] > 0.9
    assert abs(yf["fark_ort_puan"]) < 0.05
    b1 = c["borsapy_1h_geri_kurulum"]["maker"]
    assert b1["1h"]["islem"] == b1["4h_ayni_donem"]["islem"] == 7085
    assert abs(b1["fark_ort_puan"]) < 0.01


def test_donem_dayaniklilik_ve_yeni_adaylar():
    r = _sonuc()
    d = r["donem"]["donem"]
    assert d["2020_2024"]["maker"]["dogrulandi"] is True
    assert d["2025_2026"]["maker"]["dogrulandi"] is False
    assert d["2025_2026"]["maker"]["net_ort"] < 0.0
    assert d["2025_2026"]["maker"]["adaylar"]["H17"]["dsr"] < 0.95
    y = r["yeni_adaylar"]
    assert y["BIST_4h_filtre"]["maker"]["pbo"] > 0.10
    assert y["BIST_4h_filtre"]["maker"]["dogrulandi"] is False
    assert y["Binance_1d_F1_filtre"]["maker"]["pbo"] > 0.10


def test_hayatta_kalma_ve_delist():
    r = _sonuc()
    h = r["hayatta_kalma"]
    assert len(h["sembol"]["maker"]) == 10
    top2 = h["en_iyi2_cikar"]["maker"]
    assert top2["cikarilan"] == ["ASELS", "THYAO"]
    assert top2["secimli_oos"]["dogrulandi"] is True
    assert r["delist_arastirma"]["sonuc"] == "veri yok"


def test_met_yardimcisi():
    m = t2._met([1.0, -1.0], 0.1, 254)
    assert m["islem"] == 2
    assert math.isclose(m["ham_ort"], 0.0)
    assert math.isclose(m["ort"], -0.1)
    m0 = t2._met([], 0.1, 254)
    assert m0["islem"] == 0 and m0["ort"] is None
