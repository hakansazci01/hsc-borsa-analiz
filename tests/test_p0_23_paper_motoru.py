"""P0-23 — PAPER MOTORU testleri.

Ağ yok, `users/` yazımı yok: `paper_engine.STATE_DIR` geçici dizine yönlendirilir.
Guard (kill-switch/HALT) testlerde açıkça taklit edilir; üretim yolu gerçek.
"""

from __future__ import annotations

import importlib
import json
import threading

import pytest

from app.services import paper_engine as pe

SERMAYE = 100_000.0


@pytest.fixture(autouse=True)
def _ortam(monkeypatch, tmp_path):
    monkeypatch.setattr(pe, "STATE_DIR", tmp_path)
    monkeypatch.setattr(pe, "_guard", lambda: "")     # guard engeli yok
    return tmp_path


def _al(**kw):
    veri = dict(symbol="BTC_TRY", side="BUY", qty=0.5, price=100.0,
                guard_atla=True, simdi=1_800_000_000.0)
    veri.update(kw)
    return pe.calistir("hakan", **veri)


# ------------------------------------------------------------ 1) normal dolum
def test_normal_dolum_kasa_ve_pozisyon():
    sonuc = _al()

    assert sonuc["ok"] is True and sonuc["reason_code"] == "doldu"
    assert sonuc["fill"]["symbol"] == "BTC_TRY" and sonuc["fill"]["qty"] == 0.5
    durum = pe.ozet("hakan")
    assert durum["nakit"] == pytest.approx(SERMAYE - 50.0)
    assert durum["equity"] == pytest.approx(SERMAYE)
    assert len(durum["pozisyonlar"]) == 1
    assert durum["pozisyonlar"][0]["entry_price"] == 100.0


def test_satis_kasayi_artirir_ve_pozisyonu_kapatir():
    _al()
    sonuc = pe.calistir("hakan", symbol="BTC_TRY", side="SELL", qty=0.5,
                        price=110.0, guard_atla=True, simdi=1_800_000_060.0)

    assert sonuc["ok"] is True
    durum = pe.ozet("hakan")
    assert durum["nakit"] == pytest.approx(SERMAYE + 5.0)
    assert durum["pozisyonlar"] == []


# ------------------------------------------------------- 2) yetersiz bakiye
def test_yetersiz_bakiye_reddedilir():
    sonuc = _al(qty=2000.0, price=100.0)          # 200.000 > 100.000

    assert sonuc["ok"] is False
    assert sonuc["reason_code"] == "yetersiz_bakiye"
    durum = pe.ozet("hakan")
    assert durum["nakit"] == pytest.approx(SERMAYE)
    assert durum["pozisyonlar"] == [] and durum["dolum_sayisi"] == 0


def test_satis_pozisyonu_asamaz():
    _al()
    sonuc = pe.calistir("hakan", symbol="BTC_TRY", side="SELL", qty=2.0,
                        price=100.0, guard_atla=True)
    assert sonuc["ok"] is False and sonuc["reason_code"] == "pozisyon_yetersiz"


# -------------------------------------------------------------- 3) guard
def test_guard_reddi(monkeypatch):
    monkeypatch.setattr(pe, "_guard", lambda: "kill-switch/HALT aktif")

    sonuc = _al(guard_atla=False)

    assert sonuc["ok"] is False and sonuc["reason_code"] == "guard_reddi"
    assert "HALT" in sonuc["mesaj"]
    assert pe.ozet("hakan")["dolum_sayisi"] == 0


# ---------------------------------------------------------- 4) idempotency
def test_ayni_niyet_ikinci_kez_doldurmaz():
    ilk = _al(niyet="niyet-1")
    ikinci = _al(niyet="niyet-1")

    assert ilk["reason_code"] == "doldu"
    assert ikinci["ok"] is True and ikinci["reason_code"] == "tekrar"
    assert ikinci["idempotent"] is True
    durum = pe.ozet("hakan")
    assert durum["nakit"] == pytest.approx(SERMAYE - 50.0)
    assert len(durum["pozisyonlar"]) == 1
    assert durum["dolum_sayisi"] == 1


def test_niyet_anahtari_verilmezse_deterministik():
    a = _al(simdi=1_800_000_000.0)
    b = _al(simdi=1_800_000_030.0)       # aynı dakika kovası → aynı anahtar
    assert a["fill"]["niyet"] == b["fill"]["niyet"]
    assert b["reason_code"] == "tekrar"


# ------------------------------------------------------ 5) yeniden başlatma
def test_yeniden_baslatma_sonrasi_kalici(_ortam):
    _al()
    dosya = _ortam / "hakan" / "paper_engine.json"
    assert dosya.exists()
    assert json.loads(dosya.read_text(encoding="utf-8"))["nakit"] == pytest.approx(
        SERMAYE - 50.0)

    # Süreç yeniden başladı: modül yeniden yüklenir (bellek sıfırlanır).
    importlib.reload(pe)
    pe.STATE_DIR = _ortam
    durum = pe.ozet("hakan")
    assert durum["nakit"] == pytest.approx(SERMAYE - 50.0)
    assert len(durum["pozisyonlar"]) == 1
    assert durum["pozisyonlar"][0]["symbol"] == "BTC_TRY"


# ------------------------------------------------------------ 6) eşzamanlılık
def test_eszamanli_ayni_niyet_cift_doldurmaz():
    sonuclar: list[str] = []
    kilit = threading.Lock()

    def cagri():
        sonuc = _al(niyet="niyet-es")
        with kilit:
            sonuclar.append(sonuc["reason_code"])

    kanallar = [threading.Thread(target=cagri) for _ in range(2)]
    for kanal in kanallar:
        kanal.start()
    for kanal in kanallar:
        kanal.join(timeout=10)

    assert sorted(sonuclar) == ["doldu", "tekrar"]
    durum = pe.ozet("hakan")
    assert durum["dolum_sayisi"] == 1
    assert durum["nakit"] == pytest.approx(SERMAYE - 50.0)


# ---------------------------------------------------------------- 7) equity
def test_equity_hesabi():
    _al(symbol="BTC_TRY", qty=0.5, price=100.0, niyet="e1")
    _al(symbol="ETH_TRY", qty=1.0, price=1000.0, niyet="e2")

    durum = pe.ozet("hakan", {"BTC_TRY": 120.0, "ETH_TRY": 900.0})
    assert durum["nakit"] == pytest.approx(SERMAYE - 50.0 - 1000.0)
    assert durum["pozisyon_degeri"] == pytest.approx(60.0 + 900.0)
    assert durum["equity"] == pytest.approx(SERMAYE - 1050.0 + 960.0)


# ------------------------------------------------------------ 8) dolum sınırı
def test_dolum_defteri_sinirli(monkeypatch):
    monkeypatch.setattr(pe, "MAKS_DOLUM", 5)
    for i in range(8):
        _al(niyet=f"n{i}", qty=0.001)

    durum = pe.ozet("hakan")
    assert durum["dolum_sayisi"] == 5
    assert len(durum["pozisyonlar"]) == 8       # pozisyonlar etkilenmez


# ---------------------------------------------------------- 9) panel bağı
def test_panel_open_position_motora_gider(monkeypatch, tmp_path):
    from ui import paper

    monkeypatch.setattr("ui.market_session.status", lambda: {"in_session": True})
    monkeypatch.setattr(paper.auth, "append_history", lambda *a, **k: None)
    import ui.kill_switch as ks

    monkeypatch.setattr(ks, "is_active", lambda: False)
    monkeypatch.setattr(ks, "is_halted", lambda: (False, ""))
    import ui.order_gate as order_gate

    monkeypatch.setattr(order_gate, "trip_reason", lambda: "")
    monkeypatch.setattr(paper, "_motor", lambda: pe)

    position = paper.open_position("hakan", "BTC_TRY", 0.5, 100.0, 95.0, 110.0,
                                   3, "test sinyali", allow_closed=True)

    assert position["symbol"] == "BTC_TRY" and position["qty"] == 0.5
    # Aynı motor durumu: panel ile motor aynı kaynaktan okur.
    assert len(pe.portfoy("hakan")) == 1
    assert pe.ozet("hakan")["nakit"] == pytest.approx(SERMAYE - 50.0)
    assert paper.load_positions("hakan")[0]["entry_price"] == 100.0


def test_panel_bakiye_yetersizse_hata_verir(monkeypatch):
    from ui import paper

    monkeypatch.setattr("ui.market_session.status", lambda: {"in_session": True})
    monkeypatch.setattr(paper.auth, "append_history", lambda *a, **k: None)
    import ui.kill_switch as ks

    monkeypatch.setattr(ks, "is_active", lambda: False)
    monkeypatch.setattr(ks, "is_halted", lambda: (False, ""))
    import ui.order_gate as order_gate

    monkeypatch.setattr(order_gate, "trip_reason", lambda: "")
    monkeypatch.setattr(paper, "_motor", lambda: pe)

    with pytest.raises(ValueError) as hata:
        paper.open_position("hakan", "BTC_TRY", 5000.0, 100.0, None, None, 1,
                            "büyük emir", allow_closed=True)
    assert "Yetersiz bakiye" in str(hata.value)


def test_eski_portfoy_defteri_devralinir(monkeypatch):
    """Panel defterindeki pozisyonlar motor açılışında kaybolmaz."""
    import ui.auth as auth

    monkeypatch.setattr(auth, "read_json", lambda *a, **k: [
        {"id": "eski_1", "symbol": "BTC_TRY", "qty": 1.0,
         "entry_price": 100.0, "stop": None, "target": None,
         "confidence": 2, "reason": "eski", "opened_at": "2026-01-01",
         "peak_price": 100.0}])

    durum = pe.ozet("hakan")
    assert len(durum["pozisyonlar"]) == 1
    assert durum["pozisyonlar"][0]["id"] == "eski_1"
    assert durum["nakit"] == pytest.approx(SERMAYE - 100.0)


def test_status_panel_verisi():
    _al()
    durum = pe.status("hakan")
    assert durum["ok"] is True and durum["motor"] == "paper_engine"
    assert durum["live_allowed"] is False
    assert durum["equity"] == pytest.approx(SERMAYE)
