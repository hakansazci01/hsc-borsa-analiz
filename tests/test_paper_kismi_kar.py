"""Paper motoru + panel: otomatik kısmi kâr satışı (kurgusal, ağ yok)."""
from __future__ import annotations

import pytest

from app.services import paper_engine as pe
from ui import paper


@pytest.fixture
def ortam(tmp_path, monkeypatch):
    monkeypatch.setattr(pe, "STATE_DIR", tmp_path)
    monkeypatch.setattr(pe, "_guard", lambda: "")
    return tmp_path


def _al(username="hakan"):
    return pe.calistir(username, symbol="BTC_TRY", side="BUY", qty=10.0,
                        price=100.0, stop=95.0, target=150.0,
                        guard_atla=True, simdi=1_800_000_000.0)


def test_motor_kismi_kapat_kalan_pozisyonu_ve_kasayi_gunceller(ortam):
    al = _al()
    pid = al["pozisyon"]["id"]
    r = pe.kismi_kapat("hakan", pid, 5.0, 130.0, "kismi kar",
                       simdi=1_800_000_060.0)

    assert r["ok"] is True and r["reason_code"] == "doldu"
    assert r["partial"] is True and r["qty"] == 5.0
    assert r["remaining_qty"] == 5.0 and r["partial_profit"] == 150.0
    assert r["fill"]["strategy"] == "paper_kismi_kar" and r["fill"]["side"] == "SELL"
    durum = pe.ozet("hakan")
    assert durum["nakit"] == pytest.approx(100_000.0 - 1000.0 + 650.0)
    assert len(durum["pozisyonlar"]) == 1
    pos = durum["pozisyonlar"][0]
    assert pos["qty"] == 5.0 and pos["partial_taken"] is True
    assert pos["partial_qty"] == 5.0 and pos["partial_profit"] == 150.0

    # İkinci kısmi satış reddedilir (çift satış yok).
    again = pe.kismi_kapat("hakan", pid, 1.0, 140.0, "tekrar")
    assert again["ok"] is False and again["reason_code"] == "kismi_zaten_alindi"

    # Kalan pozisyon tam kapatılabilir; toplam kâr 150 + 100 = 250.
    tam = pe.kapat("hakan", pid, 120.0, "kalan", simdi=1_800_000_120.0)
    assert tam is not None and tam["qty"] == 5.0
    son = pe.ozet("hakan")
    assert son["pozisyonlar"] == []
    assert son["nakit"] == pytest.approx(100_000.0 + 250.0)


def test_motor_kismi_miktar_ve_guard_kontrolleri(ortam, monkeypatch):
    al = _al("veli")
    pid = al["pozisyon"]["id"]
    tam = pe.kismi_kapat("veli", pid, 10.0, 130.0, "tam")
    assert tam["ok"] is False and tam["reason_code"] == "kismi_miktar_gecersiz"

    monkeypatch.setattr(pe, "_guard", lambda: "kill-switch/HALT aktif")
    red = pe.kismi_kapat("veli", pid, 5.0, 130.0, "guard")
    assert red["ok"] is False and red["reason_code"] == "guard_reddi"
    assert pe.portfoy("veli")[0]["qty"] == 10.0

    assert pe.kismi_kapat("veli", "olmayan", 5.0, 130.0, "yok") is None


def test_panel_auto_partial_takes_gercek_motorla_bir_kez_satar(ortam, monkeypatch):
    al = _al()
    pid = al["pozisyon"]["id"]
    monkeypatch.setattr(paper, "load_positions", lambda u: pe.portfoy(u))
    monkeypatch.setattr(paper, "save_positions", pe.portfoy_kaydet)
    monkeypatch.setattr(paper, "live_quote",
                        lambda s: {"price": 130.0, "source": "test"})
    monkeypatch.setattr(paper, "get_live_snapshot",
                        lambda s: (_ for _ in ()).throw(RuntimeError("izole")))
    monkeypatch.setattr(paper, "build_decision",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("izole")))
    monkeypatch.setattr(paper, "_motor", lambda: pe)
    hist = []
    monkeypatch.setattr(paper.auth, "append_history",
                        lambda u, r: hist.append(dict(r)))
    monkeypatch.setattr(paper.auth, "_now", lambda: "19.12.2026 12:00")

    settings = {"risk": {"trailing_stop_pct": 0.03}}
    rows = paper.evaluate("hakan", settings)
    assert rows[0]["partial_take"] is True and rows[0]["partial_qty"] == 5.0

    taken = paper.auto_partial_takes("hakan", settings)
    assert len(taken) == 1
    rec = taken[0]
    assert rec["type"] == "PAPER_KISMI_SAT" and rec["qty"] == 5.0
    assert rec["remaining_qty"] == 5.0 and rec["pnl_amount"] == 150.0
    assert len(hist) == 1 and hist[0]["type"] == "PAPER_KISMI_SAT"

    pos = pe.portfoy("hakan")[0]
    assert pos["id"] == pid and pos["qty"] == 5.0
    assert pos["partial_taken"] is True and pos["partial_profit"] == 150.0

    # Sonraki turda ikinci kez satılmaz.
    assert paper.auto_partial_takes("hakan", settings) == []
    assert len(hist) == 1 and pe.portfoy("hakan")[0]["qty"] == 5.0

    # Panel sonrası değerlendirmede alınan kısmi miktar/kâr kaybolmaz.
    son_rows = paper.evaluate("hakan", settings)
    assert son_rows[0]["partial_taken"] is True
    assert son_rows[0]["partial_qty"] == 5.0
    assert son_rows[0]["partial_profit"] == 150.0
