"""P0-27 — süreçten bağımsız koruma sürücüsü: stop BORSAYA gider mi?

Ağ çağrıları MOCK (``request_fn`` taklidi); canlı emir yok. Bracket defteri ve
sürücü durumu ``state_path``/sandbox ile geçici dizinde tutulur — ``users/``
altındaki canlı dosyalara dokunulmaz.
"""

from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

from app.services import koruma_surucusu as ks
from ui import oco

PHRASE = "CANLI-EMIR-ONAYLIYORUM"
FILTERS = {"minQty": 0.001, "stepSize": 0.001, "tickSize": 0.01,
           "minNotional": 10.0}

#: Gerçek Binance TR OCO yanıt şeması (orders[] = bacaklar).
OCO_CEVAP = (True, {"code": 0, "data": {
    "orderListId": 77,
    "contingencyType": "OCO",
    "orders": [
        {"orderId": 501, "clientOrderId": "hedef-1", "price": "110", "stopPrice": "0"},
        {"orderId": 502, "clientOrderId": "stop-1", "price": "0", "stopPrice": "95"},
    ],
}})


class SahteBorsa:
    """request_fn taklidi: (path, payload) çağrılarını kaydeder."""

    def __init__(self, cevap=None):
        self.cagrilar: list[dict] = []
        self.cevap = cevap if cevap is not None else OCO_CEVAP

    def __call__(self, path, params=None, **kw):
        self.cagrilar.append({"path": path, "payload": dict(params or {})})
        return self.cevap


class SahteAdaptor:
    """Adaptör destek matrisi taklidi (features['oco'])."""

    def __init__(self, oco_destek: bool = True):
        self.exchange_info = SimpleNamespace(features={"oco": bool(oco_destek)})


def _limits(**overrides):
    cfg = {
        "live": True, "armed": True,
        "symbol_whitelist": ["BTC_TRY", "ETH_TRY"],
        "max_order_try": 50.0, "max_notional_try": 50.0, "max_qty": 1000000,
        "price_collar_pct": 1.0, "max_orders_per_minute": 5,
        "min_seconds_between_orders": 1, "session_start": "00:00",
        "session_end": "23:59", "data_max_age_sec": 10,
        "approval_phrase": PHRASE, "max_open_positions": 1,
        "max_exposure_pct": 20,
    }
    cfg.update(overrides)
    return cfg


@pytest.fixture
def armed(monkeypatch, tmp_path):
    """LIVE+ARMED taklidi — ağ YOK; kill-switch ve mutabakat tmp_path'te."""
    from ui import kill_switch as ks_mod
    from ui import order_gateway as gw
    from ui import order_integrity as oi

    monkeypatch.setattr(gw, "limits", _limits)
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")
    monkeypatch.setattr(ks_mod, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(ks_mod, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(ks_mod, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(ks_mod, "LEGACY_PATHS",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(oi, "RECON_STATE", tmp_path / "reconciliation_state.json")
    monkeypatch.setattr(oi, "LEDGER", tmp_path / "order_intents.jsonl")
    monkeypatch.setattr(gw, "_state", lambda: {"arrivals": []})
    monkeypatch.setattr(gw, "_save_state", lambda d: None)
    monkeypatch.setattr(gw, "_audit", lambda *a, **k: None)
    oi.mark_reconciled({"qty": 0.0, "open_orders": 0},
                       {"qty": 0.0, "open_orders": 0})
    yield


# ------------------------------------------------------------------ yardımcı
def _bracket(path, *, anahtar="b1", symbol="BTC_TRY", mod=oco.MOD_BORSA,
             bacaklar=None) -> str:
    """Bracket defterine tek 'kur' olayı yaz (append-only biçim)."""
    kayit = {
        "tip": "kur", "anahtar": anahtar, "symbol": symbol, "mod": mod,
        "yon": "BUY", "qty": 0.4, "giris": 100.0, "stop": 95.0,
        "hedef": 110.0,
        "bacaklar": bacaklar if bacaklar is not None else [
            {"taraf": "hedef", "order_id": 501, "client_order_id": "hedef-1"},
            {"taraf": "stop", "order_id": 502, "client_order_id": "stop-1"},
        ],
        "at": "2026-01-01T00:00:00",
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(kayit, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    return anahtar


def _denetimler() -> list[dict]:
    from ui import audit_log

    return audit_log.recent("system", limit=50)


# ------------------------------------------------- 1) stop BORSAYA gider
def test_stop_borsaya_gider(armed, monkeypatch, tmp_path):
    monkeypatch.setattr(oco, "_canli_yetki", lambda: True)
    borsa = SahteBorsa()
    defter = tmp_path / "brackets.jsonl"

    sonuc = oco.bracket_kur(
        "BTC_TRY", 100.0, 95.0, 110.0, 0.4, yon="BUY",
        exchange=SahteAdaptor(True), mevcut_qty=0.4, filters=FILTERS,
        request_fn=borsa, bar_time=time.time(), state_path=defter)

    assert sonuc["ok"] is True and sonuc["mod"] == oco.MOD_BORSA
    assert len(borsa.cagrilar) == 1
    assert borsa.cagrilar[0]["path"] == "/open/v1/orders/oco"
    payload = borsa.cagrilar[0]["payload"]
    assert payload["stopPrice"] == "95" and payload["stopLimitPrice"] == "95"
    assert borsa.cagrilar[0]["payload"]["quantity"] == "0.4"
    assert [b["order_id"] for b in sonuc["bacaklar"]] == [501, 502]


def test_borsa_okunamazsa_yerel_kayda_dokunulmaz(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter)

    rapor = ks.toparla(state_path=defter)

    assert rapor["ok"] is True
    assert rapor["borsa_okunamadi"] == 1 and rapor["duzeltilen"] == 0
    assert rapor["ayrinti"][0]["karar"] == ks.KOD_BORSA_OKUNAMADI
    assert len(oco.acik_bracketler(None, defter)) == 1      # DOKUNULMADI


def test_bacak_durumu_bilinmiyorsa_dokunulmaz(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter)

    rapor = ks.toparla(
        state_path=defter,
        borsa_acik_emirler=lambda sym: set(),
        bacak_sorgu=lambda oid: {"durum": "hata"})

    assert rapor["borsa_okunamadi"] == 1 and rapor["duzeltilen"] == 0
    assert len(oco.acik_bracketler(None, defter)) == 1


def test_borsada_yoksa_yerel_kayit_duzeltilir(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    anahtar = _bracket(defter)

    rapor = ks.toparla(state_path=defter,
                       borsa_acik_emirler=lambda sym: set())

    assert rapor["duzeltilen"] == 1 and rapor["korumasiz"] == 1
    assert oco.acik_bracketler(None, defter) == {}
    olay = [d for d in _denetimler() if d.get("type") == "KORUMA_UYUMSUZ"]
    assert olay, "uyuşmazlık denetime yazılmadı"
    assert olay[0]["symbol"] == "BTC_TRY" and olay[0]["decision"] == "KORUMA"
    assert olay[0]["idempotency_key"] == "koruma:" + anahtar


def test_uyumlu_bracket_dokunulmaz(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter)

    rapor = ks.toparla(state_path=defter,
                       borsa_acik_emirler=lambda sym: {502})

    assert rapor["uyumlu"] == 1 and rapor["duzeltilen"] == 0
    assert len(oco.acik_bracketler(None, defter)) == 1


def test_dolan_bacak_tetiklenir_digeri_iptal(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter)
    iptaller: list = []

    def iptal(order_id=None, client_order_id=None):
        iptaller.append(order_id)
        return {"ok": True}

    rapor = ks.toparla(
        state_path=defter, cancel_fn=iptal,
        bacak_sorgu=lambda oid: {"durum": "dolduruldu" if str(oid) == "502"
                                else "acik"})

    assert rapor["dolan"] == 1 and rapor["ayrinti"][0]["taraf"] == "stop"
    assert iptaller == [501]                       # hedef bacağı iptal
    assert oco.acik_bracketler(None, defter) == {}
    assert [d for d in _denetimler() if d.get("type") == "KORUMA_BACAK_DOLDU"]


def test_yerel_mod_borsa_kaynagina_sorulmaz(tmp_path):
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter, mod=oco.MOD_YEREL,
             bacaklar=[{"taraf": "stop", "order_id": None},
                       {"taraf": "hedef", "order_id": None}])
    cagrilar: list = []

    rapor = ks.toparla(state_path=defter,
                       borsa_acik_emirler=lambda sym: cagrilar.append(sym) or set())

    assert rapor["bracket"] == 1 and rapor["borsa_okunamadi"] == 0
    assert rapor["duzeltilen"] == 0 and cagrilar == []
    assert len(oco.acik_bracketler(None, defter)) == 1


# ------------------------------------------------- 2) giriş + stop (fail-closed)
def test_stop_reddedilirse_pozisyon_kapatilir(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    kapatma: list = []

    sonuc = ks.koruma_ile_ac(
        giris_fn=lambda: {"ok": True, "symbol": "BTC_TRY", "qty": 0.4},
        bracket_fn=lambda: {"ok": False, "reason_code": "oco_reddedildi"},
        kapat_fn=lambda neden: kapatma.append(neden) or {"ok": True})

    assert sonuc["ok"] is False
    assert sonuc["reason_code"] == "stop_reddedildi_kapatildi"
    assert kapatma == ["oco_reddedildi"]           # PİYASA kapatma çağrıldı
    olay = [d for d in _denetimler() if d.get("type") == "KORUMA_YOK_KAPATILDI"]
    assert olay and olay[0]["kapatildi"] is True


def test_kapatma_basarisizsa_kod_ayrilir(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")

    sonuc = ks.koruma_ile_ac(
        giris_fn=lambda: {"ok": True, "symbol": "BTC_TRY"},
        bracket_fn=lambda: {"ok": False, "reason_code": "oco_reddedildi"},
        kapat_fn=lambda neden: {"ok": False, "reason_code": "borsa_yok"})

    assert sonuc["ok"] is False
    assert sonuc["reason_code"] == "stop_reddedildi_kapatilamadi"
    assert sonuc["kapatma"]["ok"] is False


def test_stop_kabul_edilirse_pozisyon_acik_kalir(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")

    sonuc = ks.koruma_ile_ac(
        giris_fn=lambda: {"ok": True, "symbol": "BTC_TRY"},
        bracket_fn=lambda: {"ok": True, "bacaklar": [{"order_id": 501}]},
        kapat_fn=lambda neden: pytest.fail("kapatma çağrılmamalı"))

    assert sonuc["ok"] is True and sonuc["reason_code"] == "stop_borsada"


def test_giris_reddedilirse_bracket_denenmez(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")

    sonuc = ks.koruma_ile_ac(
        giris_fn=lambda: {"ok": False, "reason_code": "kural_red"},
        bracket_fn=lambda: pytest.fail("giriş yokken bracket denenmemeli"),
        kapat_fn=lambda neden: pytest.fail("kapatma çağrılmamalı"))

    assert sonuc["ok"] is False and sonuc["reason_code"] == "giris_basarisiz"


# ------------------------------------------------- 3) tur / döngü / başlangıç
def test_tek_tur_mutabakat_ve_durum_yazar(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter)

    ilk = ks.tek_tur(state_path=defter,
                     borsa_acik_emirler=lambda sym: {501})
    ikinci = ks.tek_tur(state_path=defter,
                        borsa_acik_emirler=lambda sym: {501})

    assert ilk["tur"] == 1 and ilk["baslangic"] is True
    assert ilk["toparlama"]["uyumlu"] == 1
    assert ilk["mutabakat"]["atlandi"] == "emir_sorgu yok"
    assert ikinci["tur"] == 2 and ikinci["baslangic"] is False
    assert ks.durum()["tur"] == 2                  # durum dosyası YAZILDI


def test_cokme_sonrasi_ilk_tur_toparlama_yapar(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    # Çökme öncesi kalmış durum: 41. tur, yerel kayıt açık.
    ks.STATE.write_text(json.dumps({"ok": True, "tur": 41}), encoding="utf-8")
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter)

    rapor = ks.tek_tur(state_path=defter,
                       borsa_acik_emirler=lambda sym: set())

    assert rapor["tur"] == 42
    assert rapor["toparlama"]["duzeltilen"] == 1
    assert oco.acik_bracketler(None, defter) == {}


def test_baslat_ilk_tur_toparlar_sonra_devam_eder(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    defter = tmp_path / "brackets.jsonl"
    _bracket(defter)
    cagri: list = []

    def oku(sym):
        cagri.append(sym)
        return {502}

    sonuc = ks.baslat(aralik_sn=0, tek_tur_sn=3, state_path=defter,
                      borsa_acik_emirler=oku)

    assert sonuc["tur_sayisi"] == 3
    assert sonuc["ilk"]["tur"] == 1
    assert sonuc["son"]["tur"] == 3
    assert sonuc["ilk"]["toparlama"]["uyumlu"] == 1
    assert len(cagri) == 3


def test_baslat_dur_ile_hemen_durur(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")

    sonuc = ks.baslat(aralik_sn=30, dur=lambda: True)

    assert sonuc["tur_sayisi"] == 1 and sonuc["durdu"] is True


def test_surekli_mod_durmadan_calisir(tmp_path, monkeypatch):
    """--tur vermeden: her tur sonunda tekrar dener, dur() True'da biter."""
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    sinir = {"n": 0}

    def dur() -> bool:
        sinir["n"] += 1
        return sinir["n"] >= 3

    sonuc = ks.baslat(aralik_sn=0, tek_tur_sn=None, dur=dur)
    # İlk tur + dur() False döndükçe yeni turlar; üçüncü sorguda durur.
    assert sonuc["tur_sayisi"] == 3 and sonuc["durdu"] is True


# ------------------------------------------- 4) watchdog sürücüyü ayakta tutar
def test_watchdog_koruma_surucusunu_izler(monkeypatch):
    """Sürücü düşerse watchdog onu KILL/HALT'tan bağımsız yeniden başlatır."""
    from ui import autonomous_ops as ops

    canli = {"backend.app.services.koruma_surucusu": (False, None, "—")}
    baslatilan: list = []

    monkeypatch.setattr(ops, "process_state",
                        lambda pattern: canli.get(pattern, (True, 111, "00:00:00")))
    monkeypatch.setattr(ops, "_start_module",
                        lambda modul: baslatilan.append(modul) or 4242)
    monkeypatch.setattr(ops, "_log", lambda *a, **k: None)
    monkeypatch.setattr(ops, "_send", lambda *a, **k: None)

    rapor = ops.watchdog_once()

    assert rapor["koruma_alive"] is False
    assert baslatilan == ["backend.app.services.koruma_surucusu"]
    assert any("KORUMA SÜRÜCÜSÜ yeniden başlatıldı (PID 4242)" in a
               for a in rapor["actions"])


def test_watchdog_saglikli_surucuyu_yeniden_baslatmaz(monkeypatch):
    from ui import autonomous_ops as ops

    baslatilan: list = []
    monkeypatch.setattr(ops, "process_state",
                        lambda pattern: (True, 2276, "00:00:00"))
    monkeypatch.setattr(ops, "_start_module",
                        lambda modul: baslatilan.append(modul) or 4242)
    monkeypatch.setattr(ops, "_log", lambda *a, **k: None)
    monkeypatch.setattr(ops, "_send", lambda *a, **k: None)

    rapor = ops.watchdog_once()

    assert rapor["koruma_alive"] is True
    assert baslatilan == []


def test_main_tek_tur_sifir_doner(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")

    kod = ks.main(["--tek-tur"])

    assert kod == 0
    assert '"tur": 1' in capsys.readouterr().out
