# -*- coding: utf-8 -*-
"""::DEV — Piyasa koruması kapıları: sermaye erimesini önleyen testler."""
from __future__ import annotations

import json

import pytest

from ui import pazar_korumasi as pk


@pytest.fixture
def fee(monkeypatch):
    from ui import fee_guard

    monkeypatch.setattr(fee_guard, "live_fees",
                        lambda: {"ok": True, "maker_pct": 0.001,
                                 "taker_pct": 0.002})
    return 0.002


def _tr(bid=99.9, ask=100.1, bids=None, spread_bps=None):
    mid = (bid + ask) / 2
    if spread_bps is None:
        spread_bps = (ask / bid - 1) * 10000
    return {"ok": True, "symbol": "TEST_TRY", "bid": bid, "ask": ask,
            "mid": mid, "spread_bps": spread_bps, "ts": pk.time.time(),
            "bids": bids if bids is not None else [[str(bid), "1000"]],
            "asks": [[str(ask), "1000"]], "reason": ""}


def _adil(fiyat=100.2):
    return {"ok": True, "fiyat": fiyat, "fx": 50.0, "ts": pk.time.time(),
            "reason": ""}


def _kayma(n=20, medyan=-0.1):
    return {"n": n, "medyan_pct": medyan, "ortalama_pct": medyan,
            "p90_pct": 0.1, "kaynak": "ölçülen" if n >= 5 else "varsayılan"}


def _yaz(path, rows):
    path.write_text("\n".join(json.dumps(r, ensure_ascii=False)
                              for r in rows) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- adil fiyat
def test_adil_fiyatlar_tek_istek_ve_kur():
    seen = {}

    def fake(url):
        seen["url"] = url
        return [{"symbol": "BTCUSDT", "price": "61000"},
                {"symbol": "XRPUSDT", "price": "2.0"}]

    out = pk.adil_fiyatlar(["BTC_TRY", "XRP_TRY"], fetch=fake, fx=50.0)
    assert out["BTC_TRY"]["fiyat"] == pytest.approx(3_050_000)
    assert out["XRP_TRY"]["fiyat"] == pytest.approx(100)
    assert "BTCUSDT" in seen["url"]


def test_adil_fiyat_kur_yoksa_uydurmaz():
    out = pk.adil_fiyatlar(["BTC_TRY"], fetch=lambda u: [], fx=0.0)
    assert out["BTC_TRY"]["ok"] is False
    assert "USD/TRY" in out["BTC_TRY"]["reason"]


def test_adil_fiyat_bilinmeyen_global_fail_closed():
    out = pk.adil_fiyatlar(["NOPE_TRY"], fetch=lambda u: [], fx=50.0)
    assert out["NOPE_TRY"]["ok"] is False


# ---------------------------------------------------------------- kayma
def test_olculen_kayma_gercek_dolumler(tmp_path):
    p = tmp_path / "emirler.jsonl"
    def row(side, istenen, dolan, qty=1.0):
        return {"kind": "ORDER", "side": side, "symbol": "XRP_TRY",
                "price": istenen,
                "result": {"data": {"data": {"executedPrice": str(dolan),
                                             "executedQty": str(qty)}}}}
    _yaz(p, [
        row("BUY", 100.0, 100.2),    # +0.200
        row("SELL", 100.0, 99.8),    # +0.200
        row("BUY", 50.0, 45.0),      # aykırı (bayat fiyat) — dışlanır
        row("BUY", 100.0, 0),        # dolum yok — sayılmaz
    ])
    k = pk.olculen_kayma(path=p)
    assert k["n"] == 2 and k["aykiri"] == 1
    assert k["medyan_pct"] == pytest.approx(0.2002, abs=1e-3)
    assert k["kaynak"] == "varsayılan"  # 2 örnek < 5


def test_olculen_kayma_yeterli_ornek_kaynak_olculen(tmp_path):
    p = tmp_path / "emirler.jsonl"
    lines = [json.dumps({"kind": "ORDER", "side": "BUY", "symbol": "XRP_TRY",
                         "price": 100.0,
                         "result": {"data": {"data": {
                             "executedPrice": "100.1", "executedQty": "1"}}}})
             for _ in range(6)]
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    k = pk.olculen_kayma(path=p)
    assert k["n"] == 6 and k["kaynak"] == "ölçülen"


def test_olculen_kayma_dosya_yoksa_guvenli():
    k = pk.olculen_kayma(path=pk.Path("olmayan_dosya_xyz.jsonl"))
    assert k["n"] == 0 and k["kaynak"] == "varsayılan"


# ---------------------------------------------------------------- maliyet
def test_maliyet_lehine_kayma_sifir_sayilir(fee):
    m = pk.maliyet_pct("XRP_TRY", kayma=_kayma(20, -0.15))
    assert m["komisyon_pct"] == pytest.approx(0.4)
    assert m["kayma_pct"] == 0.0
    assert m["toplam_pct"] == pytest.approx(0.4 + 0.0 + 0.1)


def test_maliyet_az_ornek_varsayilan(fee):
    m = pk.maliyet_pct("XRP_TRY", kayma=_kayma(1, -0.15))
    assert m["kayma_pct"] == pk.ESIKLER["kayma_varsayilan_pct"]


def test_maliyet_aleyhe_kayma_eklenir(fee):
    m = pk.maliyet_pct("XRP_TRY", kayma=_kayma(20, 0.12))
    assert m["kayma_pct"] == pytest.approx(0.12)
    assert m["toplam_pct"] == pytest.approx(0.4 + 0.12 + 0.1)


# ---------------------------------------------------------------- alım kapısı
def test_alim_kapisi_temel_gecer(fee, tmp_path):
    kap = pk.alim_kapisi("TEST_TRY", edge_pct=1.0, tutar_try=50.0,
                         tr=_tr(), adil=_adil(), hazir={"ok": True, "eksik": []},
                         kayma=_kayma(), kayit_yolu=tmp_path / "k.jsonl")
    assert kap["ok"] is True
    assert kap["karar"] == "alim_uygun"
    assert kap["detay"]["prim_pct"] == pytest.approx(-0.1996, abs=1e-3)


def test_alim_kapisi_tr_primi_engeller(fee, tmp_path):
    kap = pk.alim_kapisi("TEST_TRY", edge_pct=1.0, tutar_try=50.0,
                         tr=_tr(bid=101.9, ask=102.1), adil=_adil(100.0),
                         hazir={"ok": True, "eksik": []}, kayma=_kayma(),
                         kayit_yolu=tmp_path / "k.jsonl")
    assert kap["ok"] is False and "TR primi" in kap["neden"]


def test_alim_kapisi_mutlak_makas_engeller(fee, tmp_path):
    kap = pk.alim_kapisi("TEST_TRY", edge_pct=5.0, tutar_try=10.0,
                         tr=_tr(bid=100.0, ask=100.6), adil=_adil(100.0),
                         hazir={"ok": True, "eksik": []}, kayma=_kayma(),
                         kayit_yolu=tmp_path / "k.jsonl")
    assert kap["ok"] is False and "makas" in kap["neden"]


def test_alim_kapisi_makas_edge_orani_engeller(fee, tmp_path):
    # 40 bp makas, edge %1.0 → %0.40 > %0.35 sınırı.
    kap = pk.alim_kapisi("TEST_TRY", edge_pct=1.0, tutar_try=10.0,
                         tr=_tr(bid=100.0, ask=100.4), adil=_adil(100.0),
                         hazir={"ok": True, "eksik": []}, kayma=_kayma(),
                         kayit_yolu=tmp_path / "k.jsonl")
    assert kap["ok"] is False and "makas" in kap["neden"]


def test_alim_kapisi_derinlik_engeller(fee, tmp_path):
    kap = pk.alim_kapisi("TEST_TRY", edge_pct=1.0, tutar_try=100.0,
                         tr=_tr(bids=[["99.9", "10"]]),  # 999 TRY
                         adil=_adil(), hazir={"ok": True, "eksik": []},
                         kayma=_kayma(), kayit_yolu=tmp_path / "k.jsonl")
    assert kap["ok"] is False and "derinlik" in kap["neden"]


def test_alim_kapisi_net_beklenti_engeller(fee, tmp_path):
    # Maliyet 0.4 + 0.5 + 0.1 = 1.0; edge 1.0 → net 0.0 < 0.05.
    kap = pk.alim_kapisi("TEST_TRY", edge_pct=1.0, tutar_try=10.0,
                         tr=_tr(), adil=_adil(), hazir={"ok": True, "eksik": []},
                         kayma=_kayma(20, 0.5), kayit_yolu=tmp_path / "k.jsonl")
    assert kap["ok"] is False and "net beklenti" in kap["neden"]


def test_alim_kapisi_veri_yok_fail_closed(fee, tmp_path):
    kayit = tmp_path / "k.jsonl"
    kap = pk.alim_kapisi("TEST_TRY", edge_pct=1.0, tutar_try=10.0,
                         tr=_tr(), adil=_adil(),
                         hazir={"ok": False, "eksik": ["tarama önbelleği yok"]},
                         kayma=_kayma(), kayit_yolu=kayit)
    assert kap["ok"] is False and "veri hazır değil" in kap["neden"]
    assert kayit.exists()
    assert "alim_engellendi" in kayit.read_text(encoding="utf-8")


def test_alim_kapisi_prim_ve_makas_detayi_doner(fee, tmp_path):
    kap = pk.alim_kapisi("TEST_TRY", edge_pct=1.0, tutar_try=10.0,
                         tr=_tr(), adil=_adil(), hazir={"ok": True, "eksik": []},
                         kayma=_kayma(), kayit_yolu=tmp_path / "k.jsonl")
    d = kap["detay"]
    assert d["order_sent"] is False
    assert d["spread_pct"] == pytest.approx((100.1 / 99.9 - 1) * 100, abs=1e-6)
    assert d["maliyet"]["toplam_pct"] > 0


# ---------------------------------------------------------------- satış kapısı
def test_satis_kapisi_koruyucu_cikis_muaf():
    sk = pk.satis_kapisi("TEST_TRY", sebep="izleyen_atr_stop")
    assert sk["ok"] is True and sk["karar"] == "satis_muaf"


def test_satis_kapisi_gecici_iskonto_satis_erteler(tmp_path):
    kayit = tmp_path / "k.jsonl"
    sk = pk.satis_kapisi("TEST_TRY", sebep="düşüş_öngörüsü", giris=99.0,
                         tr=_tr(bid=98.0, ask=98.2), adil=_adil(100.0),
                         kayit_yolu=kayit)
    assert sk["ok"] is False and "iskonto" in sk["neden"]
    assert "satis_ertelendi" in kayit.read_text(encoding="utf-8")


def test_satis_kapisi_derin_zararda_koruma_oncelikli():
    # Giriş 105, bid 98 → -%6.7 (<= -%1.5) → bekletmek sermayeyi eritir.
    sk = pk.satis_kapisi("TEST_TRY", sebep="düşüş_öngörüsü", giris=105.0,
                         tr=_tr(bid=98.0, ask=98.2), adil=_adil(100.0))
    assert sk["ok"] is True and sk["karar"] == "satis_zarar_korumasi"


def test_satis_kapisi_erteleme_siniri_sermayeyi_kilitlemez(tmp_path):
    kayit = tmp_path / "k.jsonl"
    rows = [{"ts": pk.time.time(), "tarih": "01.01.2026 00:00:00",
             "karar": "satis_ertelendi", "sembol": "TEST_TRY",
             "neden": "x"} for _ in range(3)]
    _yaz(kayit, rows)
    sk = pk.satis_kapisi("TEST_TRY", sebep="düşüş_öngörüsü", giris=99.0,
                         tr=_tr(bid=98.0, ask=98.2), adil=_adil(100.0),
                         kayit_yolu=kayit)
    assert sk["ok"] is True and sk["karar"] == "satis_erteleme_siniri"


def test_satis_kapisi_olcum_yoksa_sermayeyi_kilitlemez():
    sk = pk.satis_kapisi("TEST_TRY", sebep="düşüş_öngörüsü",
                         tr={"ok": False, "reason": "yok"},
                         adil={"ok": False, "reason": "yok"})
    assert sk["ok"] is True and sk["karar"] == "satis_olcumsuz"


# ---------------------------------------------------------------- veri + kayıt
def test_veri_hazir_bayat_kotasyon_reddeder():
    tr = _tr()
    tr["ts"] = pk.time.time() - 120.0
    h = pk.veri_hazir("TEST_TRY", tarama_gerekli=False, tr=tr, adil=_adil())
    assert h["ok"] is False and "eski" in " ".join(h["eksik"])


def test_veri_hazir_tarama_yasi(tmp_path):
    eski = tmp_path / "firsat.json"
    eski.write_text(json.dumps({"ts": pk.time.time() - 7 * 3600}),
                    encoding="utf-8")
    h = pk.veri_hazir("TEST_TRY", tr=_tr(), adil=_adil(), tarama_yolu=eski)
    assert h["ok"] is False and any("tarama" in e for e in h["eksik"])


def test_gunluk_ozet_ve_kayitlar(tmp_path):
    p = tmp_path / "k.jsonl"
    bugun = pk.time.strftime("%d.%m.%Y")
    _yaz(p, [
        {"ts": pk.time.time(), "tarih": f"{bugun} 10:00:00",
         "karar": "alim_engellendi", "sembol": "XRP_TRY", "neden": "prim"},
        {"ts": pk.time.time(), "tarih": f"{bugun} 11:00:00",
         "karar": "alim_engellendi", "sembol": "SOL_TRY", "neden": "makas"},
        {"ts": pk.time.time(), "tarih": "01.01.2020 00:00:00",
         "karar": "alim_engellendi", "sembol": "BTC_TRY", "neden": "eski"},
    ])
    o = pk.gunluk_ozet(path=p)
    assert o["toplam"] == 2 and o["dagilim"]["alim_engellendi"] == 2
    assert len(pk.kayitlar(10, path=p)) == 3
