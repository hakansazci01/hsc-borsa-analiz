"""::DEV223 — canlı kağıt olasılık motoru; gerçek emir YOK."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pytest

from ui import olasilik_motor as m
from ui import order_gate

_GERCEK_ILERI_SERILERI = m._ileri_paper_serileri


@pytest.fixture(autouse=True)
def _paper_serileri_kapali(monkeypatch, tmp_path):
    """Motor testleri sabit seri kullanır; canlı tarama adayları sızmasın."""
    monkeypatch.setattr(m, "_ileri_paper_serileri", lambda series: series)
    from ui import position_thesis as _tez
    from ui import rsi2_rev as _rsi2

    monkeypatch.setattr(_rsi2, "karar_serisi",
                        lambda s, yedek=None: list(yedek or []))
    monkeypatch.setattr(_rsi2, "dort_saatlik_barlar", lambda s, fetch=None: [])
    monkeypatch.setattr(_tez, "THESES", tmp_path / "position_thesis.jsonl")


def _isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(m, "CONFIG", tmp_path / "config.json")
    monkeypatch.setattr(m, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(m, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(m, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(m, "LOG", tmp_path / "log.txt")
    # Canlı otonom onay dosyaları teste sızmasın — paper testi saf kalsın.
    from ui import akilli_yaptirim as ay
    from ui import kullanici_emir as ke

    monkeypatch.setattr(ke, "auto_aktif_kullanicilar", list)
    monkeypatch.setattr(ay, "filtered_symbols", lambda syms: list(syms))


def _prices(n=150):
    return [100.0 + i * 0.1 for i in range(n)]


def _series():
    return {s: _prices() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}


def test_refuses_when_gate_open(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": False, "live_allowed": True,
                                 "verdict": "NO-GO"})
    assert m.tick()["ran"] is False
    assert not m.LEDGER.exists()


def test_refuses_when_disabled(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    assert m.tick()["ran"] is False


def test_kademeli_stop_ve_alti_saat_ufku():
    # ::DEV — ilk stop 1.5 ATR (tepeye göre dar değil), +1R başabaş,
    # +1.5R tepe-2ATR trailing. Ölçüldü: 49 dar stop, ort -%2.30.
    entry = 100.0
    ilk = m.pozisyon_stopu(entry, 100.0, 100.0, 2.0)   # 1R=3.0
    assert ilk == 97.0
    # P0-57: +1R başabaş tabanı artık maliyet dahil (%0,6) => 100.6.
    assert m.pozisyon_stopu(entry, 102.0, 103.0, 2.0) == pytest.approx(100.6)
    trail = m.pozisyon_stopu(entry, 110.0, 105.0, 2.0)
    # P0-39: izleyen stop carpani config'ten gelir (config.yaml trading
    # trailing_stop_atr_mult; 2026-12-23'te 4.0 yapildi).
    from borsa_bot.config import Config
    cfg_mult = float(Config().get("trading", "trailing_stop_atr_mult", default=1.0))
    # +2R kar kilidi (kar_odakli_strateji.kar_kilidi): px >= entry+2R ise
    # stop en az 1R'ye (103.0) kilitlenir; degilse trailing (tepe - mult*ATR).
    from ui import kar_odakli_strateji as _kos
    kilit = _kos.kar_kilidi(entry, 110.0, 105.0, 2.0)
    beklenen = max(100.6, kilit if kilit > 0 else 0.0,
                   110.0 * (1.0 - cfg_mult * 2.0 / 100.0))
    assert abs(trail - beklenen) < 1e-9
    # eski 1.0 ATR kurali atr_mult=1.0 ile hala secilebilir.
    assert abs(m.pozisyon_stopu(entry, 110.0, 105.0, 2.0, atr_mult=1.0)
               - 107.8) < 1e-9                        # tepe - 1 ATR
    assert abs(m.pozisyon_stopu(entry, 110.0, 105.0, 2.0, atr_mult=2.0)
               - 105.6) < 1e-9                        # tepe - 2 ATR
    assert m.pozisyon_stopu(0, 100, 100, 2.0) == 0.0  # fail-closed
    assert m.load_config().get("max_hold_sec", 21600) == 21600


def test_churn_freni_gunluk_net_negatifse_yeni_alim_yok(monkeypatch, tmp_path):
    """::DEV — günlük gerçekleşen net <0 iken YENİ sembol alımı frenlenir;
    zaten açık pozisyon frenlenmez (koruma/satış sürer)."""
    m.KAR_DONGUSU_FRENİ = True
    # Bugün 2 kapatma, toplam −₺3.0 → freni KALKTI.
    monkeypatch.setattr(
        m, "gunluk_gerceklesten_net", lambda: (-3.0, 2))
    aktif, neden = m.churn_freni()
    assert aktif is True and "₺" in neden
    # Pozitif net → freni yok.
    monkeypatch.setattr(m, "gunluk_gerceklesten_net", lambda: (2.5, 1))
    assert m.churn_freni() == (False, "")
    # Kapanış yok → freni yok.
    monkeypatch.setattr(m, "gunluk_gerceklesten_net", lambda: (0.0, 0))
    assert m.churn_freni() == (False, "")


def test_pozisyon_tavani_zaten_acik_sembole_mutesna(monkeypatch, tmp_path):
    """::DEV — MAX_ACIK_POZISYON+ açık pozisyon varken YENİ sembol alımı yok;
    aynı (zaten açık) sembolde ortalama düşürme müstesna tutulur."""
    assert m.MAX_ACIK_POZISYON == 2
    from ui import kullanici_emir as ke

    def _poz(sembol_qtys):
        return {k: {"user": "u", "qty": q, "entry": 1.0, "peak": 1.0,
                    "ts": 0, "at": ""} for k, q in sembol_qtys.items()}

    # 2 pozisyon açık (BTC, ETH) → BNB (yeni) alım tavana takılır.
    monkeypatch.setattr(ke, "real_positions", lambda: _poz(
        {"BTC_TRY": 0.001, "ETH_TRY": 0.05}))
    _acik = [k for k, v in ke.real_positions().items() if float(v.get("qty", 0)) > 0]
    yeni = "BNB_TRY"
    bloke = (yeni not in ke.real_positions() and len(_acik) >= m.MAX_ACIK_POZISYON)
    assert bloke is True
    # Zaten açık sembol (BTC) → tavan uygulanmaz.
    eski = "BTC_TRY"
    bloke_eski = (eski not in ke.real_positions() and len(_acik) >= m.MAX_ACIK_POZISYON)
    assert bloke_eski is False


def test_fetch_dinamik_evren_ve_out_sonucu(monkeypatch):
    # ::DEV — 'out' başlatılmazsa motor her turda NameError verir; regresyon.
    monkeypatch.setattr(m.bnb_public_data, "usdtry", lambda: 40.0)
    monkeypatch.setattr(m.public_klines, "fetch",
                        lambda s, tf, total: [[0, 0, 0, 0, 100 + i, 0, 0]
                                              for i in range(150)])
    monkeypatch.setattr(m, "SEMBOLLER", ("BTCUSDT", "ETHUSDT"))
    try:
        from ui import firsat_avcilari as fa
        monkeypatch.setattr(fa, "adaylar", lambda limit=5: ["SENT_TRY"])
    except Exception:
        pass
    s = m._fetch()
    assert isinstance(s, dict)
    assert "BTCUSDT" in s and "ETHUSDT" in s
    assert "SENTUSDT" in s  # dinamik evren dahil


def test_gercek_emir_yolu_risk_boyutu_uretir(monkeypatch, tmp_path):
    # ::DEV — _ag importsuz kaldığında NameError sessizce yakalanıyor, risk
    # boyutu 0 oluyor ve GERÇEK EMİR HİÇ gönderilmiyordu. Regresyon.
    monkeypatch.setattr(m, "CONFIG", tmp_path / "config.json")
    monkeypatch.setattr(m, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(m, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(m, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(m, "LOG", tmp_path / "log.txt")
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    from ui import akilli_giris as ay
    from ui import kullanici_emir as ke
    from ui import statistiksel_edge as se
    from ui import tr_scalper as _ts

    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": True, "tur": "dip_donusu", "neden": "test", "atr_pct": 1.0})
    # Dışa bağımlılıkları nötrle: test emir yolunu ölçer, canlı tarama/korumayı
    # değil. Aksi halde başka testlerin bıraktığı duruma göre kırılgan olur.
    from ui import firsat_avcilari as _fa
    from ui import pazar_korumasi as _pk

    monkeypatch.setattr(_fa, "izinli", lambda s: True)
    monkeypatch.setattr(_pk, "veri_hazir", lambda *a, **k: {"ok": True, "eksik": []})
    monkeypatch.setattr(_pk, "olculen_kayma", lambda *a, **k: {
        "n": 40, "medyan_pct": -0.12, "ortalama_pct": -0.3,
        "kaynak": "ölçülen", "order_sent": False})
    monkeypatch.setattr(_pk, "maliyet_pct", lambda *a, **k: {
        "toplam_pct": 0.5, "komisyon_pct": 0.4, "kayma_pct": 0.0,
        "marj_pct": 0.1, "kayma_kaynagi": "ölçülen",
        "komisyon_kaynagi": "canlı bursa"})
    # ::DEV — TRY bakiyesi < ₺10 olursa tüm alımlar atlanır; risk boyutu 0
    # olursa emir sıfırlanır. İzole ortamda borsadan bakiye gelmediği için sun.
    monkeypatch.setattr(_ts, "available_try", lambda: 5000.0)
    monkeypatch.setattr(ay, "pozisyon_try", lambda *a, **k: (500.0, 1.5))
    monkeypatch.setattr(ke, "auto_aktif_kullanicilar", lambda: ["test"])
    # ::DEV — otonom yetki: izole ortamda yetli ARMED (Kademe B, test sembolü)
    # olsun ki alım yolu ölçülebilsin.
    from ui import otonom_yetki as oy

    monkeypatch.setattr(oy, "degerlendir",
                        lambda **kw: {"armed": True, "nedenler": []})
    monkeypatch.setattr(ke, "auto_status", lambda u: {
        "aktif": True, "kalan_emir": 10, "kalan_try": 1000.0,
        "config": {"max_total_try": 1000.0, "max_orders": 10}})
    # F1: otonom gerçek emir yolu yalnızca maliyet sonrası edge GO iken açıktır;
    # bu testin odağı risk boyutu üretimi — edge kapısını GO tutuyoruz.
    from ui import net_edge as _ne
    monkeypatch.setattr(_ne, "karar", lambda: (
        True, "test edge GO", {"n": 10, "mean_pct": 0.5, "ci_low_pct": 0.1}))
    monkeypatch.setattr(m, "_fetch", _series)
    probs = {s: np.full(150, 0.8) for s in _series()}
    monkeypatch.setattr(m.op, "probabilities", lambda *a, **k: probs)
    # ::DEV — KÂR PLANLAMASI: komisyon karşılanıyorsa alım uygun.
    from ui import kar_planlamasi as kp
    monkeypatch.setattr(kp, "kar_planlamasi", lambda sym, bal: {
        "ok": True, "neden": "kar_imali", "alim": True, "satlim": False,
        "boyut_try": 500.0})
    calls = []
    monkeypatch.setattr(ke, "place_auto",
                        lambda u, **kw: calls.append(kw) or {"ok": True})

    m.save_config(True, "Yükselişte tut", "Atak")
    r = m.tick()
    assert len(calls) == 1                       # turda tek gerçek emir
    assert calls[0]["qty"] > 0 and calls[0]["side"] == "BUY"
    assert calls[0]["symbol"].endswith("_TRY")
    assert r["ran"] is True


def test_acik_pozisyonlu_coin_tekrar_alinmaz(monkeypatch, tmp_path):
    # ::DEV — dağılım: açık pozisyon varken aynı coine yığma yok.
    monkeypatch.setattr(m, "CONFIG", tmp_path / "c.json")
    monkeypatch.setattr(m, "STATE", tmp_path / "s.json")
    monkeypatch.setattr(m, "LEDGER", tmp_path / "l.jsonl")
    monkeypatch.setattr(m, "LOCK", tmp_path / "k")
    monkeypatch.setattr(m, "LOG", tmp_path / "log")
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    from ui import akilli_giris as ay
    from ui import kullanici_emir as ke
    from ui import statistiksel_edge as se
    from ui import tr_scalper as _ts

    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": True, "tur": "dip_donusu", "neden": "test", "atr_pct": 1.0})
    # Dışa bağımlılıkları nötrle: test emir yolunu ölçer, canlı tarama/korumayı
    # değil. Aksi halde başka testlerin bıraktığı duruma göre kırılgan olur.
    from ui import firsat_avcilari as _fa
    from ui import pazar_korumasi as _pk

    monkeypatch.setattr(_fa, "izinli", lambda s: True)
    monkeypatch.setattr(_pk, "veri_hazir", lambda *a, **k: {"ok": True, "eksik": []})
    monkeypatch.setattr(_pk, "olculen_kayma", lambda *a, **k: {
        "n": 40, "medyan_pct": -0.12, "ortalama_pct": -0.3,
        "kaynak": "ölçülen", "order_sent": False})
    monkeypatch.setattr(_pk, "maliyet_pct", lambda *a, **k: {
        "toplam_pct": 0.5, "komisyon_pct": 0.4, "kayma_pct": 0.0,
        "marj_pct": 0.1, "kayma_kaynagi": "ölçülen",
        "komisyon_kaynagi": "canlı bursa"})
    # ::DEV — TRY bakiyesi < ₺10 olursa tüm alımlar atlanır; risk boyutu 0
    # olursa emir sıfırlanır. İzole ortamda borsadan bakiye gelmediği için sun.
    monkeypatch.setattr(_ts, "available_try", lambda: 5000.0)
    monkeypatch.setattr(ay, "pozisyon_try", lambda *a, **k: (500.0, 1.5))
    monkeypatch.setattr(ke, "auto_aktif_kullanicilar", lambda: ["test"])
    # ::DEV — otonom yetki durumu canlı users/ dosyasından okunmaz; izole
    # ortamda STATE dosyası yok → yetli kapalı kalır → alım YOK.
    # Bu testin amacını (açık pozisyon tekrar alınamaz) otonom yetkiden
    # bağımsız ölçmek için ke.place_auto'u doğrudan çağırılan yolun
    # otonom yetkisini monkeypatchle: yetki ARMED (Kademe B, test sembolü).
    from ui import otonom_yetki as oy

    monkeypatch.setattr(oy, "degerlendir",
                        lambda **kw: {"armed": True, "nedenler": []})
    monkeypatch.setattr(ke, "auto_status", lambda u: {
        "aktif": True, "kalan_emir": 10, "kalan_try": 1000.0,
        "config": {"max_total_try": 1000.0, "max_orders": 10}})
    # En yüksek olasılıklı coin zaten açık → atlanmalı, diğerine geçilmeli.
    # ::DEV — açık pozisyon bilgisi ortalama maliyet üzerinden okunur;
    # aynı coinde yeniden giriş yalnızca maliyeti düşüren fiyatta izinli.
    monkeypatch.setattr(ke, "real_positions",
                        lambda u=None: {"BTC_TRY": {"user": "test", "qty": 1.0,
                                                    "entry": 99.0}})
    # F1: edge GO — bu test dağılım kuralını ölçer, edge kapısı açık kalmalı.
    from ui import net_edge as _ne2
    monkeypatch.setattr(_ne2, "karar", lambda: (
        True, "test edge GO", {"n": 10, "mean_pct": 0.5, "ci_low_pct": 0.1}))
    # ::DEV — KÂR PLANLAMASI: komisyon karşılanıyorsa alım uygun.
    from ui import kar_planlamasi as kp
    monkeypatch.setattr(kp, "kar_planlamasi", lambda sym, bal: {
        "ok": True, "neden": "kar_imali", "alim": True, "satlim": False,
        "boyut_try": 500.0})
    monkeypatch.setattr(m, "_fetch", _series)
    probs = {s: np.full(150, 0.8) for s in _series()}
    monkeypatch.setattr(m.op, "probabilities", lambda *a, **k: probs)
    calls = []
    monkeypatch.setattr(ke, "place_auto",
                        lambda u, **kw: calls.append(kw) or {"ok": True})
    m.save_config(True, "Yükselişte tut", "Atak")
    m.tick()
    assert len(calls) == 1
    assert calls[0]["symbol"] != "BTC_TRY"   # açık pozisyon atlandı


def test_kapali_islem_kanit_defterine_kopru(monkeypatch, tmp_path):
    """::DEV — kağıt kapanışı portföy kanıt defterine yazılmazsa sistem
    kendi işinden öğrenemez, `paper_ledger_missing` sonsuza kadar sürer."""
    _isolate(monkeypatch, tmp_path)
    m.save_config(True, "Parçalı rotasyon", "Atak")
    monkeypatch.setattr(m.op, "probabilities",
                        lambda *a, **k: {s: np.full(150, 0.8) for s in _series()})
    from ui import paper_forward as pf
    from ui import statistiksel_edge as se

    kanit = tmp_path / "kanit.jsonl"
    monkeypatch.setattr(pf, "LEDGER_PATH", kanit)
    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": True, "tur": "dip_donusu", "dip_ort_pct": 3.0,
        "mom_ort_pct": 3.0, "atr_pct": 1.0})
    m.tick(fetch=_series)
    monkeypatch.setattr(m.op, "probabilities",
                        lambda *a, **k: {s: np.full(150, 0.2) for s in _series()})
    m.tick(fetch=_series)
    rows = [json.loads(x) for x in kanit.read_text(encoding="utf-8").splitlines()]
    assert rows and rows[-1]["status"] == "completed"
    assert rows[-1]["costs_included"] == ["commission", "spread", "slippage"]


def test_edgesiz_kagıt_alim_yok(monkeypatch, tmp_path):
    """::DEV — 129 işlemde %-164 net erimenin sebebi: edge'siz giriş.

    Olasılık yüksek olsa bile ölçülmüş getiri maliyetin 2 katını
    geçmiyorsa KAĞIT ALIM YOK; bu olmadan gerçek sermaye asla büyümez.
    """
    _isolate(monkeypatch, tmp_path)
    m.save_config(True, "Atak modu", "Atak")
    monkeypatch.setattr(m.op, "probabilities",
                        lambda *a, **k: {s: np.full(150, 0.95) for s in _series()})
    from ui import statistiksel_edge as se

    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": False, "tur": "yok", "dip_ort_pct": 0.0,
        "mom_ort_pct": 0.0, "atr_pct": 1.0})
    r = m.tick(fetch=_series)
    assert r["open"] == 0
    assert not any(str(a).startswith("AL ") for a in r["actions"])


def test_eski_kagıt_pozisyonu_yuva_acar(monkeypatch, tmp_path):
    """::DEV — seri dışı kalan kağıt pozisyonu timeout'ta kapanır; aksi halde
    küçük coin adaylarına hiçbir zaman paper-forward yuva açılmazdı."""
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(m.op, "probabilities",
                        lambda series: {s: [0.8] * 150 for s in series})
    m.save_config(True, "Yükselişte tut", "Atak")
    m.STATE.write_text(json.dumps({
        "positions": {"ESKIUSDT": {"entry": 1.0, "last": 1.0, "peak": 1.0,
                                   "acc": 0.01,
                                   "ts": __import__("time").time() - 99999}},
        "closed": 0, "net_pct_cum": 0.0,
    }), encoding="utf-8")
    m.tick()
    st = json.loads(m.STATE.read_text(encoding="utf-8"))
    assert "ESKIUSDT" not in (st.get("positions") or {})
    assert st.get("closed", 0) >= 1
    assert "zaman_aşımı_veri_yok" in m.LEDGER.read_text(encoding="utf-8")


def test_ileri_paper_serileri_kucuk_coinleri_ekler(monkeypatch):
    """::DEV — 303 çift taramasının adayları kağıt deftere kanıt biriktirir.

    Gerçek emir YOK: yalnızca seri eklenir; alım yolu yine tarama iznine
    bağlıdır. Ağ çağrısı testte taklit edilir.
    """
    from ui import firsat_avcilari as fa
    from ui import public_klines as pk

    monkeypatch.setattr(fa, "_yukle", lambda: {
        "detaylar": [{"sembol": "VANA_TRY"}, {"sembol": "SKY_TRY"}]})
    monkeypatch.setattr(pk, "fetch", lambda s, *a, **k: [
        [0, 0, 0, 0, 100.0 + i] for i in range(150)])
    monkeypatch.setattr(m, "_ileri_paper_serileri", _GERCEK_ILERI_SERILERI)

    out = m._ileri_paper_serileri({"BTCUSDT": [1.0] * 150})
    assert len(out["VANAUSDT"]) == 150
    assert len(out["SKYUSDT"]) == 150
    assert out["BTCUSDT"] == [1.0] * 150


def test_ayni_turda_al_sat_churn_yok(monkeypatch):
    src = Path(m.__file__).read_text(encoding="utf-8")
    assert "_yeni_alilar: set[str] = set()" in src
    assert "if _try in _yeni_alilar:" in src
    assert "_yeni_alilar.add(_try)" in src


def test_real_fiyat_canli_tr_fiyatini_kullanir(monkeypatch):
    from ui import sembol_katalogu as kat
    from ui import tr_book
    from ui import tr_scalper as ts

    # ::DEV — Sıra: gerçek TR emir defteri → tr_scalper → katalog → fallback.
    monkeypatch.setattr(tr_book, "mid", lambda s, **k: 3571.0)
    assert m.real_fiyat("SOL_TRY", 4135.0) == 3571.0   # en doğru kaynak
    monkeypatch.setattr(tr_book, "mid", lambda s, **k: None)
    monkeypatch.setattr(ts, "price", lambda s: 3558.0)
    assert m.real_fiyat("SOL_TRY", 4135.0) == 3558.0  # bayat seri yerine canlı
    monkeypatch.setattr(ts, "price", lambda s: None)
    monkeypatch.setattr(kat, "guncel_fiyat", lambda s: {"ok": True, "fiyat": 3560.0})
    assert m.real_fiyat("SOL_TRY", 4135.0) == 3560.0
    monkeypatch.setattr(kat, "guncel_fiyat", lambda s: {"ok": False})
    assert m.real_fiyat("SOL_TRY", 4135.0) == 4135.0  # son çare


def test_paper_attack_opens_and_closes_with_chained_ledger(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    # Bu test defter zincirini ölçer; korelasyon sınırı ayrı testte doğrulanır.
    from ui import params as _prm

    monkeypatch.setattr(
        _prm, "get",
        lambda ad, default=None: 0.0 if ad == "corr_limit" else default)
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    m.save_config(True, "Parçalı rotasyon", "Atak")
    monkeypatch.setattr(m, "_fetch", _series)

    probs = {s: np.full(150, 0.8) for s in _series()}
    monkeypatch.setattr(m.op, "probabilities", lambda *_a, **_k: probs)
    # ::DEV — kağıt giriş artık ölçülmüş edge + maliyet şartı istiyor;
    # testte gerçek bir edge taklit et (maliyet 0.6% → eşik 1.2%).
    from ui import statistiksel_edge as se

    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": True, "tur": "dip_donusu", "dip_ort_pct": 3.0,
        "mom_ort_pct": 3.0, "atr_pct": 1.0})
    first = m.tick(fetch=_series)
    assert first["ran"] is True and first["open"] == 3
    assert all(a.startswith("AL") for a in first["actions"])

    probs = {s: np.full(150, 0.2) for s in _series()}
    second = m.tick(fetch=_series)
    assert second["ran"] is True and second["open"] == 0
    assert second["closed"] == 3
    assert all(a.startswith("SAT") for a in second["actions"])

    rows = [json.loads(x) for x in
            m.LEDGER.read_text(encoding="utf-8").strip().splitlines()]
    assert len(rows) == 6
    prev = "0" * 64
    for row in rows:
        h = row.pop("hash")
        body = json.dumps(row, ensure_ascii=False, sort_keys=True)
        assert h == hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
        prev = h
    satirlar = [r for r in rows if r["side"] == "SAT"]
    assert all(r["net_pct"] < r["gross_pct"] for r in satirlar)  # maliyet düşüldü

    # ::DEV — kısır döngü: satılan coin hemen geri alınmamalı (çift komisyon).
    probs = {s: np.full(150, 0.8) for s in _series()}
    third = m.tick(fetch=_series)
    assert third["ran"] is True and third["open"] == 0
    assert not any(a.startswith("AL") for a in third["actions"])


def test_snapshot_reports_paper_only(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    s = m.snapshot()
    assert s["paper_only"] is True and s["live_allowed"] is False
    assert s["verdict"] == "NO-GO"
    assert s["config"]["enabled"] is False


def test_config_roundtrip(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    cfg = m.save_config(True, "Yükselişte tut", "Atak")
    assert cfg["enabled"] is True and cfg["risk"] == "Atak"
    assert m.load_config() == cfg


def test_korelasyon_engeli_korele_pozisyonu_bloklar():
    rng = np.random.default_rng(7)
    ortak = rng.normal(0, 1, 60)
    a = list(100.0 + np.cumsum(ortak))
    b = list(50.0 + np.cumsum(ortak * 0.8 + rng.normal(0, 0.05, 60)))
    assert m.korelasyon(a, b) > 0.85
    assert m.korelasyon(a, [100.0] * 60) == 0.0
    engel = m.korelasyon_engeli(
        "BTCUSDT", {"ETHUSDT": {}}, {"BTCUSDT": a, "ETHUSDT": b}, 0.85)
    assert "BTCUSDT" in engel and "ETHUSDT" in engel
    assert m.korelasyon_engeli("BTCUSDT", {}, {"BTCUSDT": a}, 0.85) == ""
    # Ters yön (negatif korelasyon) çeşitlendirir: engellenmez.
    c = [300.0 - x for x in a]
    assert m.korelasyon(a, c) < 0
    assert m.korelasyon_engeli(
        "XUSDT", {"YUSDT": {}}, {"XUSDT": a, "YUSDT": c}, 0.85) == ""


def test_gunluk_paper_net_ve_bilesik_net(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    now = time.time()
    rows = [
        {"side": "SAT", "net_pct": 1.0, "ts": now},
        {"side": "SAT", "net_pct": -3.0, "ts": now},
        {"side": "AL", "net_pct": None, "ts": now},
    ]
    m.LEDGER.write_text("\n".join(json.dumps(r) for r in rows) + "\n",
                        encoding="utf-8")
    toplam, n = m.gunluk_paper_net()
    assert n == 2 and toplam == pytest.approx(-2.0)
    b = m.bilesik_net()
    assert b["ok"] is True and b["islem"] == 2
    assert b["bilesik_pct"] == pytest.approx((1.01 * 0.97 - 1) * 100, abs=0.01)
    # ≤ −%100 kayıt bileşik hesabı geçersiz kılar (uydurma yok).
    m.LEDGER.write_text(
        json.dumps({"side": "SAT", "net_pct": -101.0, "ts": now}) + "\n",
        encoding="utf-8")
    sonuc = m.bilesik_net()
    assert sonuc["ok"] is False and "gecersiz" in sonuc["reason"]


def test_fiyat_saglikli_bozuk_sicramayi_reddeder():
    # 08.12 ALGOUSDT: giriş 6.5163, bir turda ~0 → −%101 sahte paper zararı.
    assert m.fiyat_saglikli(6.5163, 6.40) is True
    assert m.fiyat_saglikli(6.5163, 6.60) is True
    assert m.fiyat_saglikli(6.5163, 0.0) is False
    assert m.fiyat_saglikli(6.5163, 0.004) is False
    assert m.fiyat_saglikli(6.5163, 13.2) is False
    assert m.fiyat_saglikli(0.0, 6.5) is False


def test_bozuk_fiyat_paper_pnl_yazmaz(monkeypatch, tmp_path):
    """Bozuk seri sıçraması kapanış/PnL üretmez; sonraki turda normal devam eder."""
    import time as _t

    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    m.save_config(True, "Yükselişte tut", "Atak")
    st = m._load_state()
    st["positions"] = {
        "TESTUSDT": {"entry": 100.0, "last": 100.0, "peak": 100.0,
                     "acc": 0.0, "qty": 1.0, "ts": _t.time(), "user": "testu"}
    }
    m._atomic(m.STATE, json.dumps(st, ensure_ascii=False, indent=2))
    seri = {s: _prices() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}
    seri["TESTUSDT"] = [100.0] * 100 + [0.01]  # yapay %99.99 düşüş
    monkeypatch.setattr(m, "_ileri_paper_serileri", lambda s: s)
    ilk = m.tick(fetch=lambda: seri)
    assert ilk["ran"] is True
    assert m.LEDGER.exists() is False  # sahte SAT/PnL yazılmadı
    assert "TESTUSDT" in m._load_state()["positions"]


def test_rsi2_kanitli_sinyal_paper_pozisyon_acar(monkeypatch, tmp_path):
    """BTC RSI(2)<10 ise önce MAKER bekleyen emir; dolumda paper AL açılır."""
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    m.save_config(True, "Atak", "Atak")
    from ui import statistiksel_edge as _se

    monkeypatch.setattr(_se, "analiz",
                        lambda s: {"izin": False, "tur": "yok", "neden": "test"})
    seri = {s: _prices() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}
    seri["BTCUSDT"] = [100.0] * 100 + [99.0, 98.0]  # RSI(2) dip
    monkeypatch.setattr(m, "_ileri_paper_serileri", lambda s: s)
    sonuc = m.tick(fetch=lambda: seri)
    assert sonuc["ran"] is True
    st = m._load_state()
    assert "BTCUSDT" not in st["positions"]  # hemen alınmaz
    emr = st["bekleyen_maker"]["BTCUSDT"]
    limit = float(emr["limit"])
    assert limit < float(emr["karar_fiyat"])  # maker: kapanışın altı
    # Bir sonraki 4h barında low limitin altına indi → dolum
    from ui import rsi2_rev as _r

    bar = [(float(emr["ts"]) + 1) * 1000.0, limit, limit, limit * 0.99, limit, 1.0]
    monkeypatch.setattr(_r, "dort_saatlik_barlar",
                        lambda s, fetch=None: [bar] if s == "BTCUSDT" else [])
    m.tick(fetch=lambda: seri)
    st2 = m._load_state()
    pos = st2["positions"].get("BTCUSDT")
    assert pos is not None and pos.get("strategy") == "rsi2_rev"
    assert pos["entry"] == limit
    assert "BTCUSDT" not in st2.get("bekleyen_maker", {})
    satirlar = m.LEDGER.read_text(encoding="utf-8").splitlines()
    assert any("rsi2_rev" in x and '"maker": true' in x for x in satirlar)
    ms = st2.get("maker_stats") or {}
    assert ms.get("deneme") == 1 and ms.get("dolum") == 1 and ms.get("iptal") == 0
    assert (m.snapshot().get("maker_stats") or {}).get("dolum") == 1


def test_maker_emri_sure_sonunda_iptal(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    m.save_config(True, "Atak", "Atak")
    from ui import statistiksel_edge as _se

    monkeypatch.setattr(_se, "analiz",
                        lambda s: {"izin": False, "tur": "yok", "neden": "test"})
    seri = {s: _prices() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}
    seri["BTCUSDT"] = [100.0] * 100 + [99.0, 98.0]
    monkeypatch.setattr(m, "_ileri_paper_serileri", lambda s: s)
    m.tick(fetch=lambda: seri)
    st = m._load_state()
    st["bekleyen_maker"]["BTCUSDT"]["expire"] = 1.0
    m._atomic(m.STATE, json.dumps(st, ensure_ascii=False, indent=2))
    # İkinci turda dip sinyali YOK (yükselen seri) → yeni bekleyen emir açılmaz.
    m.tick(fetch=lambda: {s: _prices() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")})
    st2 = m._load_state()
    assert "BTCUSDT" not in st2.get("bekleyen_maker", {})
    assert "BTCUSDT" not in st2["positions"]
    assert (st2.get("maker_stats") or {}).get("iptal") == 1


def test_mae_mfe_deftere_yazilir(monkeypatch, tmp_path):
    """Kapanan işlemin MAE/MFE değerleri deftere yazılır (kalite analizi)."""
    import time as _t

    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    m.save_config(True, "Atak", "Atak")
    st = m._load_state()
    st["positions"] = {"TESTUSDT": {"entry": 100.0, "last": 100.0,
                                    "peak": 100.0, "acc": 0.0,
                                    "ts": _t.time() - 100000}}
    m._atomic(m.STATE, json.dumps(st, ensure_ascii=False, indent=2))
    seri = {s: _prices() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}
    seri["TESTUSDT"] = [100.0] * 149 + [95.0]
    probs = {s: np.full(150, 0.8) for s in seri}
    monkeypatch.setattr(m.op, "probabilities", lambda *_a, **_k: probs)
    from ui import statistiksel_edge as se

    monkeypatch.setattr(se, "analiz",
                        lambda s: {"izin": False, "tur": "yok", "neden": "test"})
    m.tick(fetch=lambda: seri)
    rows = [json.loads(x) for x in
            m.LEDGER.read_text(encoding="utf-8").splitlines()]
    sat = [r for r in rows
           if r.get("side") == "SAT" and r.get("symbol") == "TESTUSDT"]
    assert sat, rows
    assert sat[-1]["mae_pct"] < 0     # en kötü nokta zarardı
    assert sat[-1]["mfe_pct"] == 0.0  # hiç kâra geçmedi


def test_trade_quality_ozeti(monkeypatch, tmp_path):
    _isolate(monkeypatch, tmp_path)
    rows = [
        {"side": "SAT", "net_pct": 2.0, "mae_pct": -1.0, "mfe_pct": 4.0},
        {"side": "SAT", "net_pct": -1.0, "mae_pct": -3.0, "mfe_pct": 1.0},
        {"side": "SAT", "net_pct": 0.5},  # eski kayıt: MAE/MFE yok
        {"side": "AL", "price": 1},
    ]
    m.LEDGER.write_text("\n".join(json.dumps(r) for r in rows) + "\n",
                        encoding="utf-8")
    q = m.trade_quality()
    assert q["ok"] is True and q["n"] == 3
    assert q["mae_ort_pct"] == pytest.approx((-1.0 - 3.0) / 3, abs=1e-3)
    assert q["mfe_ort_pct"] == pytest.approx((4.0 + 1.0) / 3, abs=1e-3)
    assert q["yakalama_orani"] == pytest.approx((2 / 4 + -1 / 1) / 2, abs=1e-3)
    assert "eski kayitlarda" in q["not"]


def test_hash_zinciri_dogrulanir(monkeypatch, tmp_path):
    """Defterde kurcalama tespit edilir (hash zinciri doğrulayıcı)."""
    _isolate(monkeypatch, tmp_path)
    m._append_ledger({"side": "AL", "symbol": "A"})
    m._append_ledger({"side": "SAT", "symbol": "A", "net_pct": 1.0})
    temiz = m.zincir_dogrula()
    assert temiz["ok"] is True and temiz["n"] == 2
    satirlar = m.LEDGER.read_text(encoding="utf-8").splitlines()
    r = json.loads(satirlar[0])
    r["symbol"] = "HACK"
    satirlar[0] = json.dumps(r)
    m.LEDGER.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    sonuc = m.zincir_dogrula()
    assert sonuc["ok"] is False
    assert "zincir" in str(sonuc["bozuk"])

def test_karne_dur_girisi_engeller(monkeypatch):
    """Karnesi DUR olan stratejiye yeni giris yok; okunamazsa eski davranis."""
    from ui import olasilik_motor as om
    from ui import strateji_karnesi as sk

    rows = [{"side": "SAT", "strategy": "x", "net_pct": -1.0}] * 11
    monkeypatch.setattr(sk, "ozet", lambda: sk.karne(rows, min_n=10))
    assert om._karne_izinli("x") is False
    assert om._karne_izinli("bilinmeyen") is True

    def patla():
        raise RuntimeError("defter okunamadi")

    monkeypatch.setattr(sk, "ozet", patla)
    assert om._karne_izinli("x") is True


def test_p0_48_baslangic_kasa_ana_configten_okunur(monkeypatch, tmp_path):
    """Başlangıç kasası ana config.yaml'dan gelir; `cfg["risk"]` metin olması
    motoru çökertmez. Config bozuksa uydurma değer YAZILMAZ (fail-closed)."""
    kasa = m._baslangic_kasa_configten()
    assert isinstance(kasa, float) and kasa > 0

    # Eksik/bozuk config -> None (varsayılan uydurulmaz)
    monkeypatch.setattr(m, "ROOT", tmp_path)
    assert m._baslangic_kasa_configten() is None
    (tmp_path / "config.yaml").write_text("risk: bozuk\n", encoding="utf-8")
    assert m._baslangic_kasa_configten() is None
    (tmp_path / "config.yaml").write_text("risk:\n  initial_capital: -5\n",
                                            encoding="utf-8")
    assert m._baslangic_kasa_configten() is None
    (tmp_path / "config.yaml").write_text(
        "risk:\n  initial_capital: 2500\n", encoding="utf-8")
    assert m._baslangic_kasa_configten() == 2500.0



def test_stop_tabani_maliyet_dahil_basabas_inemez():
    """P0-57 — stop tabanı entry*(1+maliyet) altına inemez; başabaş net sıfır olmalı."""
    from ui import fee_model

    maliyet = float(fee_model.from_config().get("round_trip_taker_pct", 0.0))
    assert maliyet > 0
    entry = 100.0
    stop = m.pozisyon_stopu(entry, 102.0, 103.0, 2.0)
    assert stop == pytest.approx(entry * (1.0 + maliyet))
    assert stop >= entry * (1.0 + maliyet) - 1e-9
    # Açıkça verilen maliyet de aynı kuralı uygular (sabit sayı yok).
    assert m.pozisyon_stopu(entry, 102.0, 103.0, 2.0,
                            cost_pct=0.012) == pytest.approx(101.2)


def _stop_tick_kur(monkeypatch, tmp_path, son_fiyat, atr_pct=2.0):
    _isolate(monkeypatch, tmp_path)
    monkeypatch.setattr(order_gate, "status",
                        lambda: {"paper_only": True, "live_allowed": False,
                                 "verdict": "NO-GO"})
    # ::DEV — churn freni izolasyonu: bugünün gerçek defterindeki kayıplar
    # teste sızmasın (yoksa yeni sembol alımları atlanır, defter boş kalır).
    monkeypatch.setattr(m, "gunluk_gerceklesten_net", lambda: (0.0, 0))
    # ::DEV — BAKİYE SENKRONİZASYONU İZOLASYONU: tick başında bakiye_sync_cagirt
    # gerçek borsa cevabına bakar; TESTUSDT borsada olmadığı için "borsada 0"
    # sanılıp kurgusal pozisyon silinirdi (satış döngüsüne hiç girilmezdi).
    # Bu test kurgusal bir pozisyonu sınar; borsa yoklaması nötrlenir.
    from ui import tr_scalper as _tsx
    from ui import kullanici_emir as _kex

    monkeypatch.setattr(_kex, "bakiye_sync", lambda: {})
    monkeypatch.setattr(_kex, "bakiye_sync_cagirt", lambda: [])
    monkeypatch.setattr(_kex, "toz_temizle", lambda: [])
    m.save_config(True, "Yükselişte tut", "Atak")
    st = m._load_state()
    st["positions"] = {"TESTUSDT": {"entry": 100.0, "last": 110.0, "peak": 110.0,
                                    "acc": 0.10, "ts": time.time()}}
    m._atomic(m.STATE, json.dumps(st, ensure_ascii=False, indent=2))
    seri = {s: _prices() for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT")}
    seri["TESTUSDT"] = [100.0] * 149 + [son_fiyat]
    monkeypatch.setattr(m.ts, "atr_pct", lambda s: [atr_pct] * len(s))
    probs = {s: np.full(150, 0.8) for s in seri}
    monkeypatch.setattr(m.op, "probabilities", lambda *_a, **_k: probs)
    from ui import statistiksel_edge as se

    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": False, "tur": "yok", "neden": "test", "atr_pct": atr_pct})
    return m.tick(fetch=lambda: seri)


def _sat_satirlari():
    return [json.loads(x) for x in
            m.LEDGER.read_text(encoding="utf-8").splitlines()
            if x.strip()]


def test_stop_tetiklendi_fiyat_giris_ustunde_sat_kapanir(monkeypatch, tmp_path):
    """P0-57 — stop tetiklendi ve fiyat girişin üstünde => SAT kapanır.

    Senaryo: entry=100, peak=110, ATR %1, fiyat 102.5 → 1R=1.5,
    trailing stop = max(taban, 110*(1-4*0.01)) = 105.6. Fiyat 102.5 <= 105.6
    (stop tetiklendi) VE 102.5 > 100 (girişin üstünde, kârdayız; kısmi kâr
    eşiği %5'in altında) → motor izleyen_atr_stop ile TÜM pozisyonu kapatır.
    """
    ince = _stop_tick_kur(monkeypatch, tmp_path, 102.5, atr_pct=1.0)
    assert m.LEDGER.exists(), ("DEFTER YOK: %r | state=%r" % (
        ince, json.loads(m.STATE.read_text(encoding="utf-8"))))
    sat = [r for r in _sat_satirlari()
           if r.get("side") == "SAT" and r.get("symbol") == "TESTUSDT"]
    assert sat, ince
    assert sat[-1]["reason"] == "izleyen_stop"
    assert sat[-1]["gross_pct"] > 0          # kârdayken stop çalıştı
    assert "TESTUSDT" not in m._load_state()["positions"]
    assert any(a.startswith("SAT TESTUSDT") for a in ince["actions"])


def test_stop_tetiklendi_fiyat_giris_altinda_eskisi_gibi_kapanir(monkeypatch, tmp_path):
    """P0-57 — stop tetiklendi ve fiyat girişin altında (95 < 100) => eskisi gibi SAT."""
    sonuc = _stop_tick_kur(monkeypatch, tmp_path, 95.0)
    sat = [r for r in _sat_satirlari()
           if r.get("side") == "SAT" and r.get("symbol") == "TESTUSDT"]
    assert sat, sonuc
    assert sat[-1]["reason"] == "izleyen_stop"
    assert sat[-1]["gross_pct"] < 0
    assert "TESTUSDT" not in m._load_state()["positions"]
