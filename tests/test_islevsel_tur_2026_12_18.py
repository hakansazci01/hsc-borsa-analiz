"""İşlevsel tur 2026-12-18: maker giriş, fast_maker çağrısı, kâr koruma, denetim fail-closed."""
from __future__ import annotations

import pytest

from borsa_bot.config import Config
from ui import autonomous_scheduler as sch
from ui import fast_maker, mobil_onay, paper
from ui import entry_orders as eo


def test_config_varsayilan_limit_ve_fast_maker_kapali():
    cfg = Config()
    assert cfg.get("risk", "entry_order_type") == "limit"
    assert cfg.get("risk", "entry_limit_fallback") == "cancel"
    assert cfg.get("trading", "fast_maker_enabled") is False
    assert eo.ayarlar()["entry_order_type"] == "limit"
    assert fast_maker.etkin() is False


def test_fast_maker_scheduler_cagrisi_kapili_ve_acikken_cagirir(monkeypatch):
    # Varsayılan kapı kapalı: step çağrılmaz.
    cagri = []
    monkeypatch.setattr(fast_maker, "etkin", lambda: False)
    monkeypatch.setattr(fast_maker, "step", lambda: cagri.append("step") or [])
    assert sch.fast_maker_tick() is False and cagri == []

    # Kapı açıkken scheduler fast_maker.step'i çağırır.
    monkeypatch.setattr(fast_maker, "etkin", lambda: True)
    assert sch.fast_maker_tick() is True and cagri == ["step"]

    # Hata akışı scheduler'ı düşürmez.
    monkeypatch.setattr(fast_maker, "step", lambda: (_ for _ in ()).throw(RuntimeError("x")))
    monkeypatch.setattr(sch.ops, "_log", lambda *a, **k: None)
    assert sch.fast_maker_tick() is False


def _pozisyon(**kw):
    p = {
        "id": "p1", "symbol": "THYAO", "qty": 10.0,
        "entry_price": 100.0, "stop": 95.0, "target": 150.0,
        "peak_price": 100.0, "confidence": 70, "reason": "test",
    }
    p.update(kw)
    return p


def _degerlendir(monkeypatch, poz, fiyat, *, settings=None):
    monkeypatch.setattr(paper, "load_positions", lambda u: [poz])
    monkeypatch.setattr(paper, "save_positions", lambda u, p: None)
    monkeypatch.setattr(paper, "live_quote", lambda s: {"price": fiyat, "source": "test"})
    monkeypatch.setattr(paper, "get_live_snapshot", lambda s: (_ for _ in ()).throw(RuntimeError("izole")))
    monkeypatch.setattr(paper, "build_decision", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("izole")))
    return paper.evaluate(
        "test_kullanici",
        settings or {"risk": {"trailing_stop_pct": 0.03}},
    )[0]


def test_paper_basabas_stop_maliyet_dahil(monkeypatch):
    row = _degerlendir(monkeypatch, _pozisyon(peak_price=101.0), 100.5)
    assert row["breakeven_price"] > 100.0  # maliyet (taker tur) dahil
    assert row["breakeven_stop"] == pytest.approx(row["breakeven_price"], abs=1e-4)
    assert row["action"] == "SAT"
    assert any("Başabaş stop" in r for r in row["reasons"])


def test_paper_kismi_kar_bolgesi_ve_izleyen_stop_tabani(monkeypatch):
    row = _degerlendir(monkeypatch, _pozisyon(), 130.0)
    assert row["partial_price"] == 125.0  # 100 -> 150 hedefinin yarısı
    assert row["partial_take"] is True and row["partial_qty"] == 5.0
    assert any("Kısmi kâr" in r for r in row["reasons"])
    # İzleyen stop, maliyet dahil başabaşın altına inmez.
    assert row["trailing_stop"] >= row["breakeven_price"]


def test_mobil_onay_denetim_yazilamazsa_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(mobil_onay, "PROPOSALS", tmp_path / "onaylar.json")
    # AUDIT'i dizin yap: yazma açıkça başarısız (OSError).
    audit_dir = tmp_path / "audit_dir"
    audit_dir.mkdir()
    monkeypatch.setattr(mobil_onay, "AUDIT", audit_dir)
    p = mobil_onay.create_proposal("BTC_TRY", "BUY", 0.01, 1000.0)
    cagri = []
    r = mobil_onay.approve(p["id"], "admin", paper_fn=lambda *a, **k: cagri.append(k) or {"ok": True})
    assert r == {"ok": False, "reason": "denetim_yazilamadi"}
    assert cagri == []
    assert mobil_onay.list_proposals()[0]["status"] == "bekliyor"
    r2 = mobil_onay.reject(p["id"], "admin")
    assert r2 == {"ok": False, "reason": "denetim_yazilamadi"}
    with pytest.raises(OSError):
        mobil_onay.audit("admin", "onayla", "ok", proposal_id=p["id"])


def test_mobil_onay_acil_durdurma_denetim_hatasinda_da_calisir(tmp_path, monkeypatch):
    monkeypatch.setattr(mobil_onay, "AUDIT", tmp_path / "audit_dir")
    (tmp_path / "audit_dir").mkdir()
    monkeypatch.setattr(mobil_onay.kill_switch, "engage",
                        lambda *a, **k: {"ok": True})
    monkeypatch.setattr(mobil_onay.kill_switch, "is_active", lambda: True)
    r = mobil_onay.emergency_stop("admin", cancel_fn=lambda oid: {"ok": True}, order_ids=[])
    assert r["ok"] is True and r["audit_ok"] is False
