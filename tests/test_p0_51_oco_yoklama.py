"""P0-51 — OCO bacak dolum yoklaması sürekli koruma sürücüsünde.

Ağ YOK, gerçek emir YOK: bacak sorgusu ve iptal sahte; defterler tmp_path'te.
"""

from __future__ import annotations

import json

import pytest

from app.services import koruma_surucusu as ks
from ui import oco

PHRASE = "CANLI-EMIR-ONAYLIYORUM"
FILTERS = {"minQty": 0.001, "stepSize": 0.001, "tickSize": 0.01,
           "minNotional": 10.0}


def _bracket(path, *, anahtar="k1", symbol="BTC_TRY", mod=oco.MOD_BORSA,
             bacaklar=None):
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
    yaz = oco._yaz(kayit, path)
    assert yaz["ok"] is True
    return anahtar


# ------------------------------------------------- 1) dolan bacak → diğer iptal
def test_bacak_dolduysa_diger_bacak_iptal_edilir_ve_oco_raporlanir(
        tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    defter = tmp_path / "oco.jsonl"
    _bracket(defter)
    iptaller: list = []

    def iptal(order_id=None, client_order_id=None):
        iptaller.append((order_id, client_order_id))
        return {"ok": True}

    def sorgu(oid):
        return ({"durum": "dolduruldu", "filled_qty": 0.4}
                if str(oid) == "501" else {"durum": "acik"})

    rapor = ks.tek_tur(
        state_path=defter, bacak_sorgu=sorgu, cancel_fn=iptal,
        borsa_acik_emirler=lambda sym: {501, 502},
        simdi=1_700_000_000.0)

    assert rapor["oco"]["ok"] is True
    assert rapor["oco"]["acik"] == 1 and rapor["oco"]["borsa"] == 1
    assert rapor["oco"]["hata"] == 0
    assert rapor["oco"]["dolan"][0]["dolan"] == "hedef"
    assert rapor["oco"]["dolan"][0]["diger_bacak_iptal"] == 1
    assert iptaller == [(502, "stop-1")]          # HEDEF doldu → STOP iptal
    assert oco.acik_bracketler(None, defter) == {}  # bracket kapandı
    olaylar = [k for k in oco.kayitlar(defter) if k.get("tip") == "tetiklendi"]
    assert len(olaylar) == 1 and olaylar[0]["dolan"] == "hedef"


# ------------------------------------------------- 2) iptal hatası: hata + devam
def test_iptal_hatasi_hata_sayacina_yazilir_ve_tur_devam_eder(
        tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    defter = tmp_path / "oco.jsonl"
    _bracket(defter)

    def iptal(order_id=None, client_order_id=None):
        return {"ok": False, "reason_code": "exchange_unavailable"}

    def sorgu(oid):
        return ({"durum": "dolduruldu"}
                if str(oid) == "501" else {"durum": "acik"})

    rapor = ks.tek_tur(
        state_path=defter, bacak_sorgu=sorgu, cancel_fn=iptal,
        borsa_acik_emirler=lambda sym: {501, 502},
        simdi=1_700_000_000.0)

    # Hata sayıldı, uyarı üretildi ama tur DURMADI (toparlama/mutabakat var).
    assert rapor["oco"]["ok"] is False
    assert rapor["oco"]["hata"] >= 1
    assert rapor["oco"]["reason_code"] == "diger_bacak_iptal_basarisiz"
    assert any("iptal edilemedi" in u for u in rapor["oco"]["uyari"])
    assert rapor["toparlama"]["ok"] is True
    assert "mutabakat" in rapor and rapor["tur"] == 1
    # Bracket AÇIK kalır → sonraki turda yeniden denenir.
    assert len(oco.acik_bracketler(None, defter)) == 1
    assert not [k for k in oco.kayitlar(defter) if k.get("tip") == "tetiklendi"]
    # Durum dosyasına hata yazıldı (yeni pozisyon kapısı bunu görür).
    durum = ks.durum()
    assert durum["oco"]["ok"] is False and durum["ok"] is False

    # Sonraki tur: iptal düzelirse bracket kapanır.
    rapor2 = ks.tek_tur(
        state_path=defter, bacak_sorgu=sorgu,
        cancel_fn=lambda *a, **k: {"ok": True},
        borsa_acik_emirler=lambda sym: {501, 502},
        simdi=1_700_000_030.0)
    assert rapor2["oco"]["ok"] is True
    assert oco.acik_bracketler(None, defter) == {}


# ------------------------------------------------- 3) OCO okunamazsa fail-closed
def test_oco_durumu_okunamazsa_fail_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    bozuk = tmp_path / "oco.jsonl"
    bozuk.write_text("{bozuk json\n", encoding="utf-8")

    rapor = ks.tek_tur(state_path=bozuk,
                       borsa_acik_emirler=lambda sym: set(),
                       emir_sorgu=None)

    assert rapor["oco"]["ok"] is False
    assert rapor["oco"]["hata"] == 1
    assert rapor["oco"]["reason_code"] == "oco_durumu_okunamadi"
    assert rapor["oco"]["uyari"]
    assert rapor["ok"] is False
    assert ks.durum()["oco"]["ok"] is False

    # Doğrudan kapı: OCO durumu okunamıyorsa yeni pozisyon RED.
    ok, neden = oco.yeni_pozisyon_kapisi(
        path=bozuk, koruma_path=tmp_path / "surucu.json")
    assert ok is False and neden == "oco_durumu_okunamadi"


def test_surucu_oco_hatasi_emir_kapisinda_yeni_pozisyonu_kapatir(
        tmp_path, monkeypatch):
    """Fail-closed kapı guard_order'a bağlı: BUY RED, kapatma SELL serbest."""
    from ui import kill_switch as kill
    from ui import order_gateway as og
    from ui import order_integrity as oi

    def _limits():
        return {"live": True, "armed": True,
                "symbol_whitelist": ["BTC_TRY", "ETH_TRY"],
                "max_order_try": 50.0, "max_notional_try": 50.0,
                "max_qty": 1000000, "price_collar_pct": 1.0,
                "max_orders_per_minute": 5, "min_seconds_between_orders": 1,
                "session_start": "00:00", "session_end": "23:59",
                "data_max_age_sec": 10, "approval_phrase": PHRASE,
                "max_open_positions": 1, "max_exposure_pct": 20}

    monkeypatch.setattr(og, "limits", _limits)
    monkeypatch.setenv("BOT_LIVE_CONFIRM", "1")
    monkeypatch.setenv("BOT_LIVE_ARM", "1")
    monkeypatch.setattr(kill, "FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(kill, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(kill, "LOG", tmp_path / "kill_switch.log")
    monkeypatch.setattr(kill, "LEGACY_PATHS",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(oi, "RECON_STATE", tmp_path / "recon.json")
    monkeypatch.setattr(oi, "LEDGER", tmp_path / "order_intents.jsonl")
    monkeypatch.setattr(og, "_state", lambda: {"arrivals": []})
    monkeypatch.setattr(og, "_save_state", lambda d: None)
    monkeypatch.setattr(og, "_audit", lambda *a, **k: None)
    oi.mark_reconciled({"qty": 0.0, "open_orders": 0},
                       {"qty": 0.0, "open_orders": 0})

    # OCO defteri okunamıyor + sürücü durumu yok → belirsizlik.
    bozuk = tmp_path / "oco_bozuk.jsonl"
    bozuk.write_text("bozuk\n", encoding="utf-8")
    monkeypatch.setattr(oco, "BRACKETS", bozuk)
    monkeypatch.setattr(oco, "KORUMA_STATE", tmp_path / "yok.json")

    temel = {"symbol": "BTC_TRY", "qty": 0.4, "price": 100.0,
             "reference_price": 100.0, "reference_age_sec": 1,
             "session_armed": True, "phrase": PHRASE, "filters": FILTERS}

    ok, kod, _ = og.guard_order(side="BUY", **temel)
    assert (ok, kod) == (False, "oco_durumu_okunamadi")

    # Kapatma/azaltma (SELL) muaf: koruma kaldırılamaz.
    ok_s, kod_s, _ = og.guard_order(side="SELL", **temel)
    assert (ok_s, kod_s) == (True, "gateway_ok")


def test_koruma_durumu_bozuksa_ve_ya_oco_hataliysa_kapi_reddeder(tmp_path):
    defter = tmp_path / "oco_ham.jsonl"       # boş/geçerli OCO defteri yok
    defter.write_text("{}\n", encoding="utf-8")

    # Koruma sürücüsü durum dosyası bozuk → belirsiz, engelle.
    ks_bozuk = tmp_path / "ks.json"
    ks_bozuk.write_text("{bozuk", encoding="utf-8")
    assert oco.yeni_pozisyon_kapisi(
        path=defter, koruma_path=ks_bozuk) == (False, "oco_yoklamasi_belirsiz")

    # Son turda OCO hatası yazılmış → o reason_code ile engelle.
    ks_hata = tmp_path / "ks_hata.json"
    ks_hata.write_text(json.dumps(
        {"ok": False, "oco": {"ok": False,
                              "reason_code": "diger_bacak_iptal_basarisiz"}}),
        encoding="utf-8")
    assert oco.yeni_pozisyon_kapisi(path=defter, koruma_path=ks_hata) == (
        False, "diger_bacak_iptal_basarisiz")

    # Durum dosyası yoksa (sürücü hiç çalışmamış) engelleme yok.
    assert oco.yeni_pozisyon_kapisi(
        path=defter, koruma_path=tmp_path / "yok.json") == (True, "")


# ------------------------------------------------- 4) yoklama durum dosyasına yazılır
def test_yoklama_turun_durum_dosyasina_yazilir_ve_varsayilan_sorgu_baglanir(
        tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    defter = tmp_path / "oco.jsonl"
    _bracket(defter)
    cagrilar: list = []

    def sahte_sorgu(oid):
        cagrilar.append(str(oid))
        return {"durum": "acik"}

    monkeypatch.setattr(ks, "varsayilan_bacak_sorgu", sahte_sorgu)

    rapor = ks.tur(
        state_path=defter,
        fiyat_oku_fn=lambda s, **k: {"ok": False, "fiyat": None,
                                     "reason_code": "taze_fiyat_yok"})

    assert set(cagrilar) == {"501", "502"}      # sürücü varsayılan sorguyu bağladı
    durum = ks.durum()
    assert durum["oco"]["ok"] is True
    assert durum["oco"]["acik"] == 1 and durum["oco"]["borsa"] == 1
    assert durum["oco"]["yerel"] == 0 and durum["oco"]["hata"] == 0
    assert rapor["oco"]["ok"] is True


# ------------------------------------------------- 5) yerel mod görünürlüğü
def test_yerel_mod_uyarisi_raporda_ve_durumda_gorunur(tmp_path, monkeypatch):
    monkeypatch.setattr(ks, "STATE", tmp_path / "surucu.json")
    defter = tmp_path / "oco.jsonl"
    _bracket(defter, mod=oco.MOD_YEREL,
             bacaklar=[{"taraf": "stop", "order_id": None},
                       {"taraf": "hedef", "order_id": None}])

    rapor = ks.tek_tur(state_path=defter)

    assert rapor["oco"]["ok"] is True          # yerel mod hata değil, RİSK
    assert rapor["oco"]["yerel"] == 1 and rapor["oco"]["borsa"] == 0
    assert any("yerel koruma" in u for u in rapor["oco"]["uyari"])
    durum = ks.durum()
    assert durum["oco"]["yerel"] == 1
    st = oco.status(defter)
    assert st["yerel"] == 1 and "KAYBOLUR" in st["uyari"]
    # Yerel bracket varken OCO durumu okunabiliyor ve sürücü hatası yok →
    # kapı açık (uyarı görünür, kalıcı engel yok).
    assert oco.yeni_pozisyon_kapisi(
        path=defter, koruma_path=ks.STATE) == (True, "")
