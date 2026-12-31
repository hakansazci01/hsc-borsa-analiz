"""::DEV — maker emir fiyatlaması ve TTL iptali (komisyon yarıya iner)."""
from __future__ import annotations

import json
import time
from pathlib import Path

from ui import maker_emir as mk
from ui import tr_scalper as ts


def test_maker_fiyat_al_ve_sat(monkeypatch, tmp_path):
    monkeypatch.setattr(ts, "_filters", lambda s: {"tick": 1.0, "step": 0.001})
    al = mk.fiyat("SOL_TRY", "BUY", 3600.0)
    sat = mk.fiyat("SOL_TRY", "SELL", 3600.0)
    assert al < 3600.0 and sat > 3600.0
    assert abs(al - 3598.2) < 1.0 and abs(sat - 3601.8) < 1.0


def test_bekleyen_emir_izin_kaydetme_temizleme(monkeypatch, tmp_path):
    monkeypatch.setattr(mk, "STATE", tmp_path / "bekleyen.json")
    assert mk.izin("SOL_TRY") is True
    mk.kaydet("SOL_TRY", 12345)
    assert mk.izin("SOL_TRY") is False
    mk.temizle("SOL_TRY")
    assert mk.izin("SOL_TRY") is True


def test_ttl_dolan_emir_iptal(monkeypatch, tmp_path):
    monkeypatch.setattr(mk, "STATE", tmp_path / "bekleyen.json")
    mk.kaydet("XRP_TRY", 999)
    d = json.loads(mk.STATE.read_text(encoding="utf-8"))
    d["XRP_TRY"]["ts"] = time.time() - mk.TTL_SEC - 1
    mk.STATE.write_text(json.dumps(d), encoding="utf-8")
    iptal_edilen = []
    monkeypatch.setattr(ts, "cancel_order",
                        lambda order_id=None, **k: (
                            iptal_edilen.append(order_id) or {"ok": True}))
    out = mk.suresi_gecenleri_iptal_et()
    assert "XRP_TRY" in out and "999" in iptal_edilen
    assert mk.izin("XRP_TRY") is True


def test_maker_deftere_yatis_beklenenemir_kaydi(monkeypatch, tmp_path):
    """::DEV — post-only emir dolmadan YUVA açık kalır: bekleyen emir
    kaydedilir, pozisyon ANAĞIR açılmaz, kota düşülmez; dolum
    confirm_fill ile işlenir."""
    from ui import kullanici_emir as ke
    from ui import order_gate as og

    monkeypatch.setattr(ke, "REAL_POS_FILE", tmp_path / "pos.json")
    # P0-12: kota canlı yetki olmadan arm edilmez — insan kilidi taklit edilir.
    monkeypatch.setattr(og, "insan_kilidi", lambda: True)
    # P0 — arm_user_order genel canlı-emir kilidini de sorar; bu testin odağı
    # maker bekleyen-emir akışı olduğundan kilit açık varsayılır. status()'un
    # paper_only=True görünümü korunur (arm_auto'nun "zaten açık" reddi için).
    monkeypatch.setattr(og, "allow_real_orders", lambda: True)
    _gercek_status = og.status
    monkeypatch.setattr(og, "status",
                        lambda: {**_gercek_status(), "paper_only": True})
    # F1: otonom emir yalnızca maliyet sonrası edge kanıtı GO iken geçer.
    monkeypatch.setattr(og, "edge_status", lambda: {"go": True, "reasons": []})
    monkeypatch.setattr(ke, "_write", lambda r: r)
    yol = tmp_path / "onay.json"
    monkeypatch.setattr(ke, "_auto_yolu", lambda u: yol)
    # Emir deftere yattı (executedQty=0, orderId=777) — anlık dolum yok.
    monkeypatch.setattr("ui.tr_scalper._order", lambda *a, **k: {
        "ok": True, "data": {"code": 0, "data": {
            "orderId": 777, "executedQty": "0", "executedPrice": "0"}}})
    monkeypatch.setattr(mk, "STATE", tmp_path / "bekleyen.json")
    ke.arm_auto("u", max_total_try=1000, max_orders=10, sure_saat=168,
                ack=True, phrase="")
    r = ke.place_auto("u", symbol="SOL_TRY", side="BUY", qty=0.027, price=3645)
    assert r["ok"] is True
    # Bekleyen yuva: maker TTL (5 dk) içinde dolmazsa iptal edilir.
    assert "SOL_TRY" in mk._yukle()
    # Dolum görülmediği için pozisyon ANAĞIR YOK, kota düşmedi.
    assert "SOL_TRY" not in ke.real_positions("u")
    assert ke.auto_status("u")["kalan_emir"] == 10
    # Gerçek dolum (motor sync_fills → confirm_fill) → pozisyon + kota.
    ke.confirm_fill("u", "SOL_TRY", 0.027, 3644.0)
    assert "SOL_TRY" in ke.real_positions("u")
    assert ke.auto_status("u")["kalan_emir"] == 9


def test_dolum_sonrasi_pozisyon_ve_kota(monkeypatch, tmp_path):
    from ui import kullanici_emir as ke

    monkeypatch.setattr(ke, "REAL_POS_FILE", tmp_path / "pos.json")
    monkeypatch.setattr(ke.order_gate, "insan_kilidi", lambda: True)
    yol = tmp_path / "onay.json"
    monkeypatch.setattr(ke, "_auto_yolu", lambda u: yol)
    ke.arm_auto("u", max_total_try=1000, max_orders=10, sure_saat=168,
                ack=True, phrase="")
    ke.confirm_fill("u", "SOL_TRY", 0.027, 3645.0)
    assert "SOL_TRY" in ke.real_positions("u")
    assert ke.auto_status("u")["kalan_emir"] == 9


def test_baglanti():
    root = Path(__file__).resolve().parent.parent
    ke = (root / "ui" / "kullanici_emir.py").read_text(encoding="utf-8")
    motor = (root / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    assert "post_only=True" in ke  # maker emir: 1 tick iyi fiyata yerleş, dolmazsa iptal
    assert "maker_emir as _mk0" in motor and "suresi_gecenleri_iptal_et" in motor
    assert "sync_fills()" in motor and "confirm_fill" in ke
    assert "post_only=True" in ke  # maker komisyon avantajı
