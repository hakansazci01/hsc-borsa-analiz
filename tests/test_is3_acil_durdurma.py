"""İş 3/1 — Acil durdurma yolu (paper): gerçek guard, tmp_path izolasyonu.

Canlı ağaçta KILL_SWITCH/HALT dosyası oluşturulmaz; tüm yollar tmp_path'e
yönlendirilir. Paper emri durdurma açıkken kesilir, kalkınca normale döner.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.services import paper_engine as pe
from ui import kill_switch as ks
from ui import order_gate as og

ROOT = Path(__file__).resolve().parent.parent
CANLI_KILL = ROOT / "users" / "KILL_SWITCH"
CANLI_HALT = ROOT / "users" / "HALT_STATE"


@pytest.fixture(autouse=True)
def _izole(monkeypatch, tmp_path):
    """Tüm kill/HALT yollarını geçici dizine al; canlı dosyalara dokunma."""
    assert not CANLI_KILL.exists() and not CANLI_HALT.exists()
    kf = tmp_path / "KILL_SWITCH"
    hf = tmp_path / "HALT_STATE"
    legacy = (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP")
    monkeypatch.setattr(ks, "FILE", kf)
    monkeypatch.setattr(ks, "HALT_FILE", hf)
    monkeypatch.setattr(ks, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(ks, "LEGACY_PATHS", legacy)
    monkeypatch.setattr(og, "KILL_FILE", kf)
    monkeypatch.setattr(og, "HALT_FILE", hf)
    monkeypatch.setattr(og, "LEGACY_KILL_FILES", legacy)
    monkeypatch.setattr(pe, "STATE_DIR", tmp_path / "paper")
    return tmp_path


def _emir(simdi: float = 1_800_000_000.0, **kw):
    veri = dict(symbol="BTC_TRY", side="BUY", qty=0.1, price=100.0,
                simdi=simdi)
    veri.update(kw)
    return pe.calistir("hakan", **veri)


def test_paper_kill_switch_keser_ve_kalkinca_devam_eder(_izole):
    ilk = _emir()
    assert ilk["ok"] is True and ilk["reason_code"] == "doldu"

    # Idempotent engage: ikinci çağrı dosyayı değiştirmez.
    ks.engage("test", "pytest")
    icerik = ks.FILE.read_bytes()
    ks.engage("test", "pytest")
    assert ks.FILE.read_bytes() == icerik
    assert ks.is_active() is True

    engelli = _emir(simdi=1_800_000_060.0)
    assert engelli["ok"] is False and engelli["reason_code"] == "guard_reddi"
    assert pe.ozet("hakan")["dolum_sayisi"] == 1

    # Yanlış onay ile kalkmaz (fail-closed).
    yanlis = ks.disengage("YANLIS", env_confirm="1")
    assert yanlis.get("ok") is False and ks.is_active() is True

    # Doğru iki adımlı onay ile kalkar; paper emri tekrar çalışır.
    kalkan = ks.disengage(ks.CONFIRM_PHRASE, env_confirm="1")
    assert kalkan.get("ok") is True and ks.is_active() is False
    tekrar = _emir(simdi=1_800_000_120.0)
    assert tekrar["ok"] is True and tekrar["reason_code"] == "doldu"
    assert pe.ozet("hakan")["dolum_sayisi"] == 2
    assert not CANLI_KILL.exists() and not CANLI_HALT.exists()


def test_bozuk_halt_fail_closed_emri_keser(_izole):
    assert pe._guard() == ""
    ks.HALT_FILE.write_text("{bozuk", encoding="utf-8")
    halted, _ = ks.is_halted()
    assert halted is True
    sonuc = _emir()
    assert sonuc["ok"] is False and sonuc["reason_code"] == "guard_reddi"
    assert "HALT" in sonuc["mesaj"]


def test_guard_okunamazsa_fail_closed(_izole, monkeypatch):
    def _patla():
        raise OSError("disk yok")

    monkeypatch.setattr(ks, "is_active", _patla)
    engel = pe._guard()
    assert "okunamadı" in engel
    sonuc = _emir()
    assert sonuc["ok"] is False and sonuc["reason_code"] == "guard_reddi"


def test_order_gate_hatasi_fail_closed(_izole, monkeypatch):
    monkeypatch.setattr(og, "trip_reason", lambda: (_ for _ in ()).throw(RuntimeError("bozuk")))
    engel = pe._guard()
    assert "okunamadı" in engel
    sonuc = _emir()
    assert sonuc["ok"] is False and sonuc["reason_code"] == "guard_reddi"
