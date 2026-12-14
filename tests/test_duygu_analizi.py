"""Haber duygu analizi testleri (ağ yok, emir yok)."""
from __future__ import annotations

from ui import duygu_analizi as da


def test_olumlu_ve_olumsuz():
    iyi = da.skor(["Şirket rekor kâr açıkladı", "Yeni yatırım anlaşması imzalandı"])
    assert iyi["ok"] is True and iyi["skor"] > 0 and iyi["etiket"] == "olumlu"
    kotu = da.skor(["Şirket zarar açıkladı", "Hisseye tedbir geldi", "Soruşturma başlatıldı"])
    assert kotu["skor"] < 0 and kotu["etiket"] == "olumsuz"
    assert kotu["negatif"] > 0


def test_notr_ve_bos():
    r = da.skor(["Genel kurul toplantısı yapıldı"])
    assert r["skor"] == 0.0 and r["etiket"] == "nötr"
    assert da.skor([])["baslik_sayisi"] == 0
    assert da.skor(None)["ok"] is True


def test_turkce_kucuk_harf():
    # 'İ' -> 'i' ve 'I' -> 'ı' doğru olmalı; aksi halde KÂR gibi kelimeler kaçar.
    r = da.skor(["KÂR AÇIKLADI"])
    assert r["pozitif"] > 0
    r2 = da.skor(["ZARAR AÇIKLADI"])
    assert r2["negatif"] > 0


def test_dict_bicimleri():
    r = da.skor([{"content": {"title": "Strong profit growth"}},
                 {"title": "Loss and penalty"}])
    assert r["baslik_sayisi"] == 2 and r["eslesen"]


def test_acil_mi():
    assert da.acil_mi(["Hisse işlemi askıya alındı"])["acil"] is True
    assert da.acil_mi(["Genel kurul"])["acil"] is False
    assert da.acil_mi([])["acil"] is False


def test_analiz():
    a = da.analiz()
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False
