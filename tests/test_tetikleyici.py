"""Tetikleyici motoru testleri (ağ yok, emir yok, sandbox users/)."""
from __future__ import annotations

from ui import auth, tetikleyici as tk


def _sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "USERS_DIR", tmp_path)


def test_ekle_dogrula_ve_sil(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    r = tk.ekle({"id": "t1", "kosul": {"tip": "fiyat_ustu", "sembol": "BTC_TRY",
                                       "deger": 100},
                "eylem": {"tip": "bildir", "mesaj": "BTC 100 ustunde"}})
    assert r["ok"] is True and r["adet"] == 1
    assert tk.kurallar()[0]["kosul"]["sembol"] == "BTC_TRY"
    assert tk.ekle({"kosul": {"tip": "yok"}, "eylem": {"tip": "bildir"}})["ok"] is False
    assert tk.ekle({"kosul": {"tip": "fiyat_ustu", "deger": 1},
                    "eylem": {"tip": "bildir"}})["ok"] is False
    assert tk.ekle({"kosul": {"tip": "zarar_pct", "deger": 5},
                    "eylem": {"tip": "emir_gonder"}})["ok"] is False
    assert tk.sil("t1")["ok"] is True and tk.kurallar() == []


def test_fiyat_kosulu_tetiklemez(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    tk.ekle({"id": "a", "kosul": {"tip": "fiyat_ustu", "sembol": "BTC_TRY",
                                  "deger": 100},
             "eylem": {"tip": "bildir", "mesaj": "yüksek"}})
    r = tk.degerlendir({"fiyatlar": {"BTC_TRY": 90}})
    assert r["adet"] == 0 and r["mesajlar"] == [] and r["duraklat"] is False
    r = tk.degerlendir({"fiyatlar": {"BTC_TRY": 101}})
    assert r["adet"] == 1 and r["mesajlar"] == ["TETİKLEYİCİ: yüksek"]


def test_zarar_ve_isi_kosullari_duraklat(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    tk.ekle({"id": "z", "kosul": {"tip": "zarar_pct", "deger": 3},
             "eylem": {"tip": "duraklat", "mesaj": "gunluk zarar"}})
    tk.ekle({"id": "h", "kosul": {"tip": "isi_pct", "deger": 10},
             "eylem": {"tip": "bildir", "mesaj": "isi yuksek"}})
    r = tk.degerlendir({"net_pct": -3.5, "isi_pct": 11})
    assert r["adet"] == 2 and r["duraklat"] is True
    assert any("duraklat" in m for m in r["mesajlar"])
    assert any("isi yuksek" in m for m in r["mesajlar"])
    # aynı kural bekleme süresi içinde tekrar tetiklenmez
    r2 = tk.degerlendir({"net_pct": -4, "isi_pct": 12})
    assert r2["adet"] == 0
    r3 = tk.degerlendir({"net_pct": -4, "isi_pct": 12}, simdi=9e9)
    assert r3["adet"] == 2


def test_kar_kosulu_ve_pozitif_deger():
    # sandbox gerekmez: kural yoksa boş döner
    r = tk.degerlendir({"net_pct": 5})
    assert r["ok"] is True and r["adet"] == 0


def test_aktif_degilse_atlanir(tmp_path, monkeypatch):
    _sandbox(tmp_path, monkeypatch)
    tk.ekle({"id": "x", "aktif": False,
             "kosul": {"tip": "fiyat_alti", "sembol": "A", "deger": 10},
             "eylem": {"tip": "bildir", "mesaj": "m"}})
    assert tk.degerlendir({"fiyatlar": {"A": 1}})["adet"] == 0


def test_analiz():
    a = tk.analiz()
    assert a["verdict"] == "NO-GO" and a["live_allowed"] is False


def test_uc_noktalari(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    _sandbox(tmp_path, monkeypatch)
    from backend.app.main import app

    with TestClient(app) as c:
        r = c.post("/triggers", json={"id": "api1",
                                     "kosul": {"tip": "fiyat_alti", "sembol": "BTC_TRY",
                                               "deger": 10},
                                     "eylem": {"tip": "bildir", "mesaj": "dip"}})
        assert r.status_code == 200 and r.json()["ok"] is True
        l = c.get("/triggers").json()
        assert len(l["kurallar"]) == 1 and l["analiz"]["live_allowed"] is False
        assert c.delete("/triggers/api1").json()["ok"] is True
        assert c.get("/triggers").json()["kurallar"] == []
