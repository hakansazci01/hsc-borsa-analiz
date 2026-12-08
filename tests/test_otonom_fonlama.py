"""::DEV — gece boyunca TRY'siz kalmayı önleyen kontrollü fonlama."""
from __future__ import annotations

from pathlib import Path

from ui import bnb_try_donusum as bd
from ui import otonom_fonlama as of


def test_plan_rezerv_yok_step_kadar_satilir(monkeypatch):
    monkeypatch.setattr(bd.ts, "asset_balance", lambda a: 0.02 if a == "BNB" else 10.0)
    monkeypatch.setattr(bd.ts, "price", lambda s: 28000.0)
    monkeypatch.setattr(bd.ts, "_filters", lambda s: {"step": 0.001})
    p = bd.plan(bolen=1.0, min_bnb=0.0)
    assert p["miktar"] == 0.02  # rezerv yok, tamamı (step katı)
    assert p["gecerli"] is True


def _kur(monkeypatch, tmp_path, *, try_bakiye, bnb=0.02):
    monkeypatch.setattr(of, "STATE", tmp_path / "fonlama.json")
    monkeypatch.setattr(of._ts, "available_try", lambda: try_bakiye)
    monkeypatch.setattr(of._ts, "asset_balance", lambda a: bnb if a == "BNB" else try_bakiye)
    monkeypatch.setattr(of._ke, "auto_status", lambda u: {
        "aktif": True, "kalan_emir": 0})  # kota bitmiş sayılır
    arm = {}
    monkeypatch.setattr(of._ke, "arm_auto", lambda u, **kw: (
        arm.update(kw) or {"ok": True}))
    cagri = {}
    monkeypatch.setattr(of._bd, "convert", lambda u, **kw: (
        cagri.update(kw) or {"ok": True, "plan": {"tutar_try": 560.0}}))
    return arm


def test_try_yeterliyse_dokunmaz(monkeypatch, tmp_path):
    _kur(monkeypatch, tmp_path, try_bakiye=25.0)  # ₺10 üstü → yeterli
    r = of.ensure("misafir")
    assert r["ok"] is False and r["reason"] == "TRY yeterli"
    assert not of.STATE.exists()


def test_dusuk_try_ve_bnb_donusumu(monkeypatch, tmp_path):
    arm = _kur(monkeypatch, tmp_path, try_bakiye=5.0)
    r = of.ensure("misafir")
    assert r["ok"] is True
    d = of._durum()
    assert d["adet"] == 1 and d["sonuc"] is True
    # F1: ensure_quota artık KENDİLİĞİNDEN arm_auto ÇAĞIRMAZ.
    # Bu test, fonlama (BNB→TRY) çalıştığını doğrular; kota yenileme ayrı akış.
    assert arm == {}  # ensure() convert çağırır, arm_auto YOK


def test_gunluk_limit_YOK_ve_kucuk_bnb_step_kontrolu(monkeypatch, tmp_path):
    _kur(monkeypatch, tmp_path, try_bakiye=5.0)
    of._kaydet({"gun": of.time.strftime("%Y-%m-%d"), "adet": 99})
    assert of.ensure("misafir")["ok"] is True  # 99 dönüşümden sonra da sınır yok
    _kur(monkeypatch, tmp_path, try_bakiye=5.0, bnb=0.0006)
    # step altı kalan BNB satılamaz; dönüşüm denense de gerçek emir çıkmaz.
    assert "reason" not in of.ensure("misafir")


def test_motor_baglantisi():
    root = Path(__file__).resolve().parent.parent
    motor = (root / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    assert "otonom_fonlama as _fon" in motor and "_fon.ensure(" in motor
