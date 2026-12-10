"""RSI(2) dip dönüşü — paper-only kanıtlı sinyal sözleşmesi."""

from __future__ import annotations

from ui import rsi2_rev as r


def test_rsi2_dip_ve_normal():
    # İki düşüşten sonra RSI(2) 10 altına iner; yükselişte 100'e çıkar.
    dip = [100.0] * 20 + [99.0, 98.0]
    yukselis = [100.0] * 20 + [101.0, 102.0]
    assert r.rsi(dip) < 10.0
    assert r.rsi(yukselis) > 90.0
    assert r.giris_sinyali("BTCUSDT", dip) is True
    assert r.giris_sinyali("ETHUSDT", dip) is True
    assert r.giris_sinyali("SOLUSDT", dip) is False  # yalnızca BTC/ETH
    assert r.giris_sinyali("BTCUSDT", yukselis) is False
    assert r.giris_sinyali("BTCUSDT", [100.0] * 5) is False  # veri yetersiz


def test_cikis_kurali_hedef_ve_sure():
    cik, neden = r.cikis_sinyali(100.0, [100.5, 103.05, 100.8])
    assert cik is True and "hedef" in neden
    cik2, neden2 = r.cikis_sinyali(100.0, [99.0, 99.5, 100.2, 100.4, 100.1, 100.2,
                                          100.3, 100.4, 100.5, 100.1, 100.2, 100.3,
                                          100.4])
    assert cik2 is True and "bar" in neden2
    cik3, _ = r.cikis_sinyali(100.0, [99.0, 99.5])
    assert cik3 is False
    assert r.cikis_sinyali(0.0, [100.0])[0] is False


def test_analiz_sadece_oneri():
    a = r.analiz()
    assert a["verdict"] == "ONERI"
    assert a["live_allowed"] is False
    assert a["paper_only"] is True
    assert "BTCUSDT" in a["symbols"] and "ETHUSDT" in a["symbols"]


def test_maker_limit_ve_dolum_kontrol():
    limit = r.maker_limit(100.0)
    assert limit < 100.0 and limit == round(100.0 * 0.9998, 8)
    eski = [[0.0, 100, 100, 1.0, 100, 1.0]]  # bas_ts'den önce: sayılmaz
    print(eski)
    assert r.dolum_kontrol(limit, eski, bas_ts=1_000_000.0) is False
    # kuyruk payı: low tam limitte yetmez, 1 bp altında dolar
    ts_ms = 1_000_001_000.0
    tam = [[ts_ms, 100, 100, limit, 100, 1.0]]
    assert r.dolum_kontrol(limit, tam, bas_ts=1_000_000.0) is False
    alt = [[ts_ms, 100, 100, limit * 0.99985, 100, 1.0]]
    assert r.dolum_kontrol(limit, alt, bas_ts=1_000_000.0) is True


def test_dort_saatlik_seri_ve_yedek(monkeypatch):
    monkeypatch.setattr(r, "_SERI_CACHE", {})
    bars = [[0, 0, 0, 0, 100.0 + i, 0] for i in range(60)]
    seri = r.dort_saatlik_kapanislar("BTCUSDT", fetch=lambda s, tf, total: bars)
    assert len(seri) == 60 and seri[0] == 100.0
    assert r.karar_serisi("BTCUSDT") == seri  # önbellekten
    assert r.karar_serisi("SOLUSDT", [1.0, 2.0]) == [1.0, 2.0]  # majör değil → yedek
    # fetch hata verirse yedek seri kullanılır (fail-closed)
    monkeypatch.setattr(r, "_SERI_CACHE", {})

    def _boom(*a, **k):
        raise RuntimeError("ag yok")

    assert r.dort_saatlik_kapanislar("ETHUSDT", fetch=_boom) == []
    # 4h serisi hiç alınamıyorsa karar yedek seriyle sürer (fail-closed değil,
    # çünkü sinyal üretmez: yedekte RSI dip koşulu ayrıca aranır).
    monkeypatch.setattr(r, "dort_saatlik_kapanislar",
                        lambda s, fetch=None: [])
    assert r.karar_serisi("ETHUSDT", [5.0, 6.0]) == [5.0, 6.0]


def test_cikis_karari_hedef_ve_sure():
    cik, neden = r.cikis_karari(100.0, 103.5, 1.0)
    assert cik is True and "hedef" in neden
    cik2, neden2 = r.cikis_karari(100.0, 100.5, r.MAX_SAAT + 1)
    assert cik2 is True and "saat" in neden2
    cik3, _ = r.cikis_karari(100.0, 100.5, 1.0)
    assert cik3 is False
    assert r.cikis_karari(0.0, 100.0, 1.0)[0] is False
