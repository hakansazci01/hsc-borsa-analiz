"""::DEV — otonom gerçek emir durum paneli: tek bakışta doğru durum."""
from __future__ import annotations

import json
import time
from pathlib import Path

from ui import otonom_durum as od
from ui import order_gate


def _fake(monkeypatch, *, onay=True, arm=True, kill=False, yetki=False):
    monkeypatch.setattr(od._ke, "auto_status", lambda u: {
        "ok": True, "aktif": onay, "kalan_emir": 4, "kalan_try": 400.0,
        "config": {"kullanilan": 1, "sure_saat": 72.0},
    })
    monkeypatch.setattr(od._tr, "is_local_armed", lambda: arm)
    monkeypatch.setattr(od._ks, "is_active", lambda: kill)
    monkeypatch.setattr(od, "live_account", lambda: {
        "ok": True, "try": 856.0, "open_count": 1, "balances": {"TRY": 856.0},
    })
    monkeypatch.setattr(od, "HEARTBEAT", Path("/__yok__"))
    monkeypatch.setattr(od, "MOTOR_LOG", Path("/__yok__"))
    # Otonom yetki durumu (snapshot içi otonom_yetki anahtarı).
    import ui.otonom_yetki as oy

    monkeypatch.setattr(oy, "durum", lambda: {
        "armed": yetki, "verdict": "GO" if yetki else "NO-GO",
        "kademe": "A" if yetki else "KAPALI", "sembol": None,
        "kalan_sn": 3600.0, "son_kontrol_iso": "2026-12-01T00:00:00",
        "kriterler": [], "nedenler": [], "code_version": "",
    })
    # Testler aynı süreçte koşar; P0 hız limiti önceki testin emrini saymasın.
    from ui import order_gateway as _gw

    monkeypatch.setattr(_gw, "_mark_arrival", lambda: None)
    monkeypatch.setattr(_gw, "_state", lambda: {"arrivals": []})


def test_onay_arm_ve_kill_birlikte_gercek_durumu_verir(monkeypatch):
    _fake(monkeypatch)
    s = od.snapshot("misafir")
    assert s["otonom_aktif"] is True
    assert s["kalan_emir"] == 4 and s["kalan_try"] == 400.0
    assert s["live"]["try"] == 856.0


def test_kill_switch_veya_arm_otonomu_kapatir(monkeypatch):
    _fake(monkeypatch, kill=True)
    assert od.snapshot("misafir")["otonom_aktif"] is False
    _fake(monkeypatch, kill=False, arm=False)
    assert od.snapshot("misafir")["otonom_aktif"] is False
    _fake(monkeypatch, onay=False)
    assert od.snapshot("misafir")["otonom_aktif"] is False


def test_gercek_emir_defteri_okunur(monkeypatch, tmp_path):
    _fake(monkeypatch)
    ledger = tmp_path / "emirler.jsonl"
    ledger.write_text(
        json.dumps({"kind": "ORDER", "user": "misafir", "symbol": "BNB_TRY",
                    "side": "BUY", "qty": 0.1, "price": 370.0,
                    "result": {"ok": True, "data": {"orderId": 42}},
                    "ts": time.time()}) + "\n"
        + json.dumps({"kind": "ORDER", "user": "baskasi", "symbol": "BTC_TRY",
                      "side": "BUY", "qty": 0.1, "price": 100.0,
                      "result": {"ok": False, "reason": "not_armed"},
                      "ts": time.time()}) + "\n",
        encoding="utf-8")
    monkeypatch.setattr(od._ke, "LEDGER", ledger)
    rows = od.real_orders("misafir")
    assert len(rows) == 1
    assert rows[0]["sembol"] == "BNB_TRY"
    assert rows[0]["sonuç"] == "BAŞARILI"
    assert rows[0]["emir_no"] == "42"
    s = od.snapshot("misafir")
    assert s["basarili_emir"] == 1
    assert s["son_emir"]["sembol"] == "BNB_TRY"


def test_rozet_ve_sayfa_baglantisi():
    root = Path(__file__).resolve().parent.parent
    mod = (root / "ui" / "otonom_durum.py").read_text(encoding="utf-8")
    assert "OTONOM GERÇEK ALIM AKTİF" in mod
    assert "BAŞARILI" in mod and "_gw.OPEN_ORDERS_PATH" in mod
    panel = (root / "app_pages" / "bot_durumu.py").read_text(encoding="utf-8")
    assert "_od.render(" in panel
    akis = (root / "app_pages" / "otonom_durum.py").read_text(encoding="utf-8")
    assert "_od.render(" in akis
    app = (root / "streamlit_app.py").read_text(encoding="utf-8")
    assert "otonom_durum as _odurum" in app and "_odurum.badge" in app


def test_rozet_acik_ve_kapali_metin(monkeypatch):
    _fake(monkeypatch, yetki=True)
    assert "KÂRA AÇIK" in od.badge("misafir")
    _fake(monkeypatch, onay=True, yetki=False)
    assert "KULLANICI ONAYLI" in od.badge("misafir")
    _fake(monkeypatch, onay=False, yetki=False)
    assert "KAPALI" in od.badge("misafir")


def test_emir_no_ici_ice_yanitta_bulunur(monkeypatch, tmp_path):
    _fake(monkeypatch)
    ledger = tmp_path / "emirler.jsonl"
    ledger.write_text(json.dumps({
        "kind": "ORDER", "user": "misafir", "symbol": "XRP_TRY",
        "side": "BUY", "qty": 1.8, "price": 52.7,
        "result": {"ok": True, "data": {"code": 0,
                                       "data": {"orderId": 1394450001}}},
        "ts": time.time()}) + "\n", encoding="utf-8")
    monkeypatch.setattr(od._ke, "LEDGER", ledger)
    assert od.real_orders("misafir")[0]["emir_no"] == "1394450001"


def test_red_edilen_emir_kotayi_tuketmez(monkeypatch, tmp_path):
    from ui import binance_tr_bot as bt
    from ui import kullanici_emir as ke

    _fake(monkeypatch)
    monkeypatch.setattr(bt, "_request", lambda *a, **k: (
        False, {"code": -1, "msg": "2202: Insufficient balance"}))
    monkeypatch.setattr(ke, "_write", lambda row: row)
    monkeypatch.setattr(ke, "REAL_POS_FILE", tmp_path / "pos.json")
    yol = tmp_path / "onay.json"
    monkeypatch.setattr(ke, "_auto_yolu", lambda u: yol)

    def _gercek_durum(u):
        cf = json.loads(yol.read_text(encoding="utf-8"))
        return {"ok": True, "aktif": cf["aktif"], "config": cf,
                "kalan_emir": int(cf["max_orders"]) - int(cf["kullanilan"]),
                "kalan_try": float(cf["max_total_try"]) - float(cf["toplam_try"])}

    monkeypatch.setattr(ke, "auto_status", _gercek_durum)
    # P0-12: kota canlı yetki olmadan arm edilmez — insan kilidi taklit edilir.
    monkeypatch.setattr(ke.order_gate, "insan_kilidi", lambda: True)
    ke.arm_auto("misafir", max_total_try=500.0, max_orders=5,
                sure_saat=72.0, ack=True, phrase="")
    r = ke.place_auto("misafir", symbol="XRP_TRY", side="BUY",
                      qty=1.8, price=52.7)
    assert r["ok"] is False
    cf = json.loads(yol.read_text(encoding="utf-8"))
    assert cf["kullanilan"] == 0 and cf["toplam_try"] == 0.0
    assert "XRP_TRY" not in ke.real_positions("misafir")


def test_gercek_pozisyon_satisi_ve_temizligi(monkeypatch, tmp_path):
    from ui import kullanici_emir as ke
    from ui import tr_scalper as ts

    _fake(monkeypatch)
    monkeypatch.setattr(ke, "REAL_POS_FILE", tmp_path / "pos.json")
    monkeypatch.setattr(ke, "_write", lambda row: row)
    monkeypatch.setattr(ke.order_gate, "trip_reason", lambda: "")
    # P0 — tek-emir onayı da genel canlı-emir kilidini aşamaz; bu testin
    # odağı pozisyon satışı olduğundan kilit açık varsayılır (kilit kapalıyken
    # reddedilme ayrı testte: test_kapi_kapaliyken_arm_ve_place_reddedilir).
    monkeypatch.setattr(order_gate, "allow_real_orders", lambda: True)
    monkeypatch.setattr(ke.order_gate, "allow_real_orders", lambda: True)
    satilan = {}
    monkeypatch.setattr(ts, "sell", lambda s, q, r, **kw: (
        satilan.update({"s": s, "q": q, "r": r})
        or {"ok": True, "data": {"orderId": 5}}))

    ke.add_real_position("misafir", symbol="XRP_TRY", qty=1.8, price=52.7)
    assert "XRP_TRY" in ke.real_positions("misafir")
    assert "XRP_TRY" not in ke.real_positions("baskasi")
    r = ke.place_auto_sell("misafir", symbol="XRP_TRY", qty=1.8,
                           price=52.7, reason="düşüş_öngörüsü")
    assert r["ok"] is True
    assert satilan["s"] == "XRP_TRY" and satilan["q"] == 1.8
    assert "XRP_TRY" not in ke.real_positions("misafir")


def test_kullanici_onayli_emir_p0_kapisindan_gecer(monkeypatch, tmp_path):
    """Onaylı otonom emir not_armed olmadan P0 kapısından ağa ulaşır."""
    from ui import binance_tr_bot as bt
    from ui import kullanici_emir as ke
    from ui import order_gate
    from ui import order_gateway as gw
    from ui import order_integrity as oi
    from ui import tr_scalper as ts

    gonderilen = []

    def sahte_istek(path, params=None, *, signed=False, method="GET", **kw):
        if str(method).upper() == "POST":
            gonderilen.append((path, dict(params or {}), kw))
        return True, {"code": 0, "data": {"orderId": 987}}

    monkeypatch.setattr(bt, "_request", sahte_istek)
    monkeypatch.setattr(ts, "price", lambda sym: 100.0)
    # Gerçek BNB_TR filtreleri gibi step=0.1 — yuvarlama hatası burada yakalanır.
    monkeypatch.setattr(ts, "_filters", lambda sym: {
        "min_qty": 0.1, "step": 0.1, "min_notional": 10.0, "tick": 0.01})
    monkeypatch.setattr(gw, "read_query",
                        lambda *a, **k: (True, {"data": {"list": []}}))
    monkeypatch.setattr(order_gate, "trip_reason", lambda: "")
    # F1: otonom emir yalnızca edge GO iken geçer — bu testin odağı P0 kapısı.
    monkeypatch.setattr(order_gate, "edge_status", lambda: {"go": True, "reasons": []})
    monkeypatch.setattr(oi, "require_reconciliation", lambda: (True, "test"))
    monkeypatch.setattr(ke, "_write", lambda row: row)
    yol = tmp_path / "otonom.json"
    monkeypatch.setattr(ke, "_auto_yolu", lambda u: yol)

    monkeypatch.setattr(order_gate, "insan_kilidi", lambda: True)
    # P0 — arm_user_order artık genel canlı-emir kilidini de sorar; bu testin
    # odağı P0 kapısı olduğundan kilit açık varsayılır. status().paper_only
    # allow_real_orders'a bağlı; arm_auto'nun "zaten açık" reddine düşmemek
    # için status'un paper_only=True kalan görünümü korunur.
    monkeypatch.setattr(order_gate, "allow_real_orders", lambda: True)
    _gercek_status = order_gate.status
    monkeypatch.setattr(
        order_gate, "status",
        lambda: {**_gercek_status(), "paper_only": True})
    arm = ke.arm_auto("misafir", max_total_try=300.0, max_orders=1,
                      sure_saat=1.0, ack=True, phrase="")
    assert arm["ok"] is True
    sonuc = ke.place_auto("misafir", symbol="XRP_TRY", side="BUY",
                          qty=1.875066962156969, price=100.0)
    assert sonuc["ok"] is True, sonuc
    assert len(gonderilen) == 1
    assert gonderilen[0][1]["symbol"] == "XRP_TRY"
    assert gonderilen[0][1]["quantity"] == "1.8"  # step'e aşağı yuvarlandı
    assert gonderilen[0][2].get("gateway_approved") is True
