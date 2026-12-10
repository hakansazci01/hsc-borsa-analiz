"""P0-20 — ÜRETİM HATTI: tr_scalper, binance_tr_bot ve oco sözleşmeden geçer.

Ağ çağrısı YOK: `order_gateway.send_payload` ya yakalanır ya da "ağa çıkıldı"
diye patlar. `users/` yazımı yok (user_dir/audit_log taklit edilir).
"""

from __future__ import annotations

import time

import pytest

from borsa_bot import signals as br_signals
from ui import order_gateway as gw
from ui import sinyal_sozlesmesi as ss


def _sinyal(**over):
    temel = dict(symbol="BTC_TRY", side=ss.Side.BUY, qty=1.0, price=100.0,
                 strategy="test", ts=time.time())
    temel.update(over)
    return ss.Sinyal(**temel)


def _bomba(*a, **k):
    raise AssertionError("AĞA ÇIKILDI — sözleşme kapısı atlandı")


class _Cfg:
    def __init__(self, deger):
        self._d = deger

    def get(self, *_keys):
        return self._d


# ------------------------------------------------------- 1) tazelik/config
def test_config_tazelik_okunur():
    assert ss.tazelik_ayari(_Cfg(None)) == {"ok": True, "deger": 120.0,
                                            "kaynak": "varsayilan"}
    assert ss.tazelik_ayari(_Cfg(45))["deger"] == 45.0
    assert ss.tazelik_ayari(_Cfg("45"))["deger"] == 45.0
    # Gerçek config.yaml değeri okunur (P0-20 anahtarı).
    assert ss.tazelik_ayari()["deger"] == 120.0


@pytest.mark.parametrize("bozuk", ["abc", 0, -5, float("nan"), float("inf"), ""])
def test_config_bozuksa_fail_closed(bozuk):
    sonuc = ss.tazelik_ayari(_Cfg(bozuk))
    assert sonuc["ok"] is False and sonuc["deger"] == 0.0


def test_config_okunamazsa_fail_closed(monkeypatch):
    class Patlak:
        def get(self, *_a):
            raise OSError("config okunamadı")

    assert ss.tazelik_ayari(Patlak())["deger"] == 0.0


def test_config_bozuksa_buy_durur(monkeypatch):
    """Sınır 0.0 → her sinyal bayat → BUY ağa çıkmadan durur."""
    import borsa_bot.config as br_config

    monkeypatch.setattr(br_config, "Config", lambda *a, **k: _Cfg("bozuk"))
    assert ss.maks_yas_sec() == 0.0

    sonuc = ss.dogrula(_sinyal())
    assert sonuc["ok"] is False and sonuc["reason_code"] == "veri_bayat"

    kapi = ss.uretim_hatti(_sinyal(), kaynak="test")
    assert kapi["ok"] is False and kapi["reason_code"] == "veri_bayat"


def test_config_siniri_gercekten_uygulanir(monkeypatch):
    import borsa_bot.config as br_config

    monkeypatch.setattr(br_config, "Config", lambda *a, **k: _Cfg(30))
    simdi = 1_800_000_000.0
    assert ss.dogrula(_sinyal(ts=simdi - 10), simdi=simdi)["ok"] is True
    bayat = ss.dogrula(_sinyal(ts=simdi - 60), simdi=simdi)
    assert bayat["ok"] is False and bayat["reason_code"] == "veri_bayat"


# ------------------------------------------------------ 2) hat tek başına
def test_hat_gecerli_sinyali_gecirir():
    kapi = ss.uretim_hatti(_sinyal(), kaynak="test")
    assert kapi["ok"] is True and kapi["reason_code"] == "gecerli"
    assert kapi["sinyal"].qty == 1.0          # adet DEĞİŞMEZ
    assert kapi["sinyal"].confidence is None      # skor yok → uydurulmaz


def test_hat_bozuk_sinyali_denetime_yazar(monkeypatch):
    kayit: list[dict] = []
    monkeypatch.setattr(ss, "denetime_yaz", lambda k, *, kaynak: kayit.append(k) or True)

    kapi = ss.uretim_hatti(_sinyal(qty="1"), kaynak="test")
    assert kapi["ok"] is False and kapi["reason_code"] == "miktar_gecersiz"
    assert kapi["alan"] == "qty" and kapi["sinyal"] is None
    assert kayit and kayit[0]["reason_code"] == "miktar_gecersiz"


def test_sinyal_olustur_ham_olmadan_guven_uydurmaz():
    s = br_signals.sinyal_olustur(None, symbol="BTC_TRY", side="BUY", qty=1.0,
                                  price=100.0, strategy="manuel")
    assert s.confidence is None and "score" not in s.meta
    with pytest.raises(ss.SozlesmeIhlali) as hata:
        br_signals.sinyal_olustur(None, symbol="BTC_TRY", qty=1.0,
                                  price=100.0, strategy="manuel")
    assert hata.value.kod == "taraf_gecersiz"


# ------------------------------------------------- 3) tr_scalper._order
def _tr_hazirla(monkeypatch):
    from ui import tr_scalper

    monkeypatch.setattr(tr_scalper, "_filters",
                        lambda _s: {"step": 0.0, "tick": 0.0})
    import ui.order_gate as order_gate

    monkeypatch.setattr(order_gate, "guard", lambda *a, **k: (True, ""))
    monkeypatch.setattr(order_gate, "user_order_context", lambda: {})
    import ui.order_guard as order_guard

    monkeypatch.setattr(order_guard, "allow_order", lambda: (True, ""))
    return tr_scalper


def test_tr_scalper_order_gecerli_sinyal_gecer(monkeypatch):
    tr = _tr_hazirla(monkeypatch)
    yakalanan: list[dict] = []
    monkeypatch.setattr(
        gw, "send_payload",
        lambda payload, **k: (yakalanan.append(payload) or
                              (True, {"code": 0, "data": {"orderId": 1}})))

    res = tr._order("BTC_TRY", 0, 1.5, price_limit=100.0)

    assert res["ok"] is True and len(yakalanan) == 1
    assert yakalanan[0] == {"symbol": "BTC_TRY", "side": 0, "type": 1,
                            "quantity": "1.5", "price": "100"}


def test_tr_scalper_order_bozuk_sinyal_aga_cikmaz(monkeypatch):
    tr = _tr_hazirla(monkeypatch)
    monkeypatch.setattr(gw, "send_payload", _bomba)

    res = tr._order("BTCUSDT", 0, 1.5, price_limit=100.0)

    assert res["ok"] is False and res["reason_code"] == "sembol_gecersiz"
    assert res["alan"] == "symbol"


def test_tr_scalper_order_nan_adet_aga_cikmaz(monkeypatch):
    tr = _tr_hazirla(monkeypatch)
    monkeypatch.setattr(gw, "send_payload", _bomba)

    res = tr._order("BTC_TRY", 0, float("nan"), price_limit=100.0)

    assert res["ok"] is False and res["reason_code"] == "miktar_gecersiz"


# ----------------------------------------------------- 4) tr_scalper.sell
def test_tr_scalper_sell_bozuk_sinyal_aga_cikmaz(monkeypatch):
    tr = _tr_hazirla(monkeypatch)
    monkeypatch.setattr(gw, "send_payload", _bomba)

    res = tr.sell("BTCUSDT", 1.0, "test")

    assert res["ok"] is False and res["reason_code"] == "sembol_gecersiz"


def test_tr_scalper_sell_gecerli_sinyal_gecer(monkeypatch):
    tr = _tr_hazirla(monkeypatch)
    monkeypatch.setattr(tr, "asset_balance", lambda *a, **k: 5.0)
    monkeypatch.setattr(tr, "price", lambda *a, **k: 100.0)
    monkeypatch.setattr(tr, "_record_sell",
                        lambda symbol, qty, px, reason, partial, dust:
                        {"ok": True, "qty": qty, "px": px, "dust": dust})
    yakalanan: list[dict] = []
    monkeypatch.setattr(
        gw, "send_payload",
        lambda payload, **k: (yakalanan.append(payload) or
                              (True, {"code": 0,
                                      "data": {"orderId": 2, "executedQty": 2.0,
                                               "executedPrice": 100.0}})))

    res = tr.sell("BTC_TRY", 2.0, "TP")

    assert res["ok"] is True and res["qty"] == 2.0
    assert yakalanan[0]["side"] == 1 and yakalanan[0]["type"] == 2
    assert yakalanan[0]["quantity"] == "2"


# ------------------------------------------------ 5) binance_tr_bot.execute
def _btr_hazirla(monkeypatch, tmp_path):
    from ui import binance_tr_bot as b

    monkeypatch.setattr(b, "guard", lambda *a, **k: (True, [], {}))
    monkeypatch.setattr(b.auth, "user_dir", lambda _u: tmp_path)
    import ui.audit_log as audit_log

    monkeypatch.setattr(audit_log, "append", lambda *a, **k: True)
    monkeypatch.setattr(b.log_store, "append", lambda *a, **k: True)
    monkeypatch.setattr(b.log_store, "read", lambda *a, **k: [])
    return b


def test_binance_tr_execute_gecerli_sinyal_gecer(monkeypatch, tmp_path):
    b = _btr_hazirla(monkeypatch, tmp_path)
    yakalanan: list[dict] = []
    monkeypatch.setattr(
        gw, "send_payload",
        lambda payload, **k: (yakalanan.append(payload) or
                              (True, {"code": 0, "data": {"orderId": 3}})))

    res = b.execute("hakan", "BTC_TRY", "BUY", 1.0, 100.0)

    assert res["ok"] is True and len(yakalanan) == 1
    assert yakalanan[0]["side"] == 0 and yakalanan[0]["type"] == 1
    assert yakalanan[0]["timeInForce"] == "GTC"
    assert yakalanan[0]["quantity"] == "1"


@pytest.mark.parametrize("symbol,qty,price,kod", [
    ("BTCUSDT", 1.0, 100.0, "sembol_gecersiz"),
    ("BTC_TRY", 0.0, 100.0, "miktar_gecersiz"),
    ("BTC_TRY", 1.0, 0.0, "fiyat_gecersiz"),
])
def test_binance_tr_execute_bozuk_sinyal_aga_cikmaz(monkeypatch, tmp_path,
                                                    symbol, qty, price, kod):
    b = _btr_hazirla(monkeypatch, tmp_path)
    monkeypatch.setattr(gw, "send_payload", _bomba)

    res = b.execute("hakan", symbol, "BUY", qty, price)

    assert res["ok"] is False and res["reason_code"] == kod, res


# ------------------------------------------------------------ 6) oco
def test_oco_bracket_bozuk_sinyal_aga_cikmaz(monkeypatch, tmp_path):
    from ui import oco

    monkeypatch.setattr(oco, "_yaz", lambda *a, **k: {"ok": True})
    monkeypatch.setattr(oco, "mod_sec",
                        lambda **k: (oco.MOD_BORSA, {"neden": "test"}))
    monkeypatch.setattr(gw, "send_payload", _bomba)
    # oco'nun kendi doğrulaması geçsin, sözleşme kapısı yakalasın.
    monkeypatch.setattr(
        ss, "uretim_hatti",
        lambda *a, **k: {"ok": False, "reason_code": "miktar_gecersiz",
                         "kategori": "sozlesme_ihlali", "alan": "qty",
                         "mesaj": "test", "symbol": "BTC_TRY",
                         "sinyal": None})

    res = oco.bracket_kur("BTC_TRY", 100.0, 95.0, 110.0, 1.0, oco=True,
                          state_path=tmp_path / "brackets.json",
                          defter_path=tmp_path / "pending.json")

    assert res["ok"] is False and res["reason_code"] == "miktar_gecersiz"
    assert res["alan"] == "qty"


def test_oco_bracket_gecerli_sinyal_gecer(monkeypatch, tmp_path):
    from ui import oco

    monkeypatch.setattr(oco, "_yaz", lambda *a, **k: {"ok": True})
    monkeypatch.setattr(oco, "mod_sec",
                        lambda **k: (oco.MOD_BORSA, {"neden": "test"}))
    yakalanan: list[dict] = []
    monkeypatch.setattr(
        gw, "send_payload",
        lambda payload, **k: (yakalanan.append(payload) or
                              (True, {"data": {"orderListId": 7, "orders": [
                                  {"orderId": 11}, {"orderId": 12}]}})))

    res = oco.bracket_kur("BTC_TRY", 100.0, 95.0, 110.0, 1.0, oco=True,
                          state_path=tmp_path / "brackets.json",
                          defter_path=tmp_path / "pending.json")

    assert res["ok"] is True and len(yakalanan) == 1
    assert yakalanan[0]["side"] == 1 and yakalanan[0]["price"] == "110"
    assert yakalanan[0]["stopPrice"] == "95"


def test_oco_yerel_kapat_bozuk_sinyal_aga_cikmaz(monkeypatch):
    from ui import oco

    monkeypatch.setattr(gw, "send_payload", _bomba)

    res = oco._yerel_kapat("BTCUSDT", 1.0, 100.0, "stop")

    assert res["ok"] is False and res["reason_code"] == "sembol_gecersiz"


def test_oco_yerel_kapat_gecerli_sinyal_gecer(monkeypatch):
    from ui import oco

    yakalanan: list[dict] = []
    monkeypatch.setattr(
        gw, "send_payload",
        lambda payload, **k: (yakalanan.append(payload) or
                              (True, {"code": 0, "data": {"orderId": 9}})))

    res = oco._yerel_kapat("BTC_TRY", 1.0, 100.0, "stop")

    assert res["ok"] is True and yakalanan[0]["type"] == 2
    assert yakalanan[0]["quantity"] == "1" and yakalanan[0]["side"] == 1
