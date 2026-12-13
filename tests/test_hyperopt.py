"""Walk-forward hyperopt testleri (ağ yok, emir yok)."""
from __future__ import annotations

from ui import hyperopt as ho

VERI = list(range(100))


def test_en_iyi_egitim_ve_oos():
    # Her parametre farklı sabit getiri verir; OOS da aynı büyüklükte.
    def deger(p, dilim):
        return p["x"] * len(dilim) / 100.0

    r = ho.tara(VERI, [{"x": 1}, {"x": 2}, {"x": 3}], deger)
    assert r["ok"] is True and r["n_trials"] == 3
    assert r["best_params"] == {"x": 3}
    assert r["egitim_net"] > 0 and r["oos_net"] > 0
    assert r["overfit"] is False
    assert r["aday"] is True
    assert r["verdict"] == "NO-GO" and r["live_allowed"] is False


def test_overfit_egitimde_iyi_testte_kotu():
    # x=9 eğitimde en iyi ama testte negatif -> overfit bayrağı.
    def deger(p, dilim):
        if p["x"] == 9:
            return 10.0 if len(dilim) > 60 else -5.0
        return -1.0

    r = ho.tara(VERI, [{"x": 1}, {"x": 9}], deger)
    assert r["best_params"] == {"x": 9}
    assert r["overfit"] is True and r["aday"] is False
    assert "aşırı-uydurma" in r["uyari"] or "OOS" in r["uyari"]


def test_egitim_birincisi_medyan_altinda_overfit():
    # x=2 eğitimde en iyi, testte en kötü (3 deneme -> sıralama < 0.5).
    test_deger = {1: 5.0, 2: -5.0, 3: 3.0}

    def deger(p, dilim):
        if len(dilim) > 60:
            return {1: 1.0, 2: 4.0, 3: 2.0}[p["x"]]
        return test_deger[p["x"]]

    r = ho.tara(VERI, [{"x": 1}, {"x": 2}, {"x": 3}], deger)
    assert r["best_params"] == {"x": 2}
    assert r["oos_siralama_pct"] < 0.5
    assert r["overfit"] is True


def test_hatalar_ve_gecersiz_girdi():
    def patla(p, dilim):
        raise RuntimeError("bozuk")

    assert ho.tara(VERI, [{"x": 1}], patla)["ok"] is False
    assert ho.tara(VERI[:5], [{"x": 1}], lambda p, d: 1.0)["ok"] is False
    assert ho.tara(VERI, [], lambda p, d: 1.0)["ok"] is False
    r = ho.tara(VERI, [{"x": 1}, {"x": 2}], lambda p, d: (
        1.0 if p["x"] == 1 else float("nan")))
    assert r["ok"] is True and r["n_trials"] == 1 and r["hatalar"] == 1


def test_embargo_ve_analiz():
    def deger(p, dilim):
        return float(len(dilim))

    r = ho.tara(VERI, [{"x": 1}], deger, egitim_orani=0.6, embargo=5)
    assert r["kesim"] == 60 and r["embargo"] == 5
    assert r["rows"][0]["egitim"] == 60.0
    assert r["rows"][0]["test"] == 35.0
    a = ho.analiz()
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False
