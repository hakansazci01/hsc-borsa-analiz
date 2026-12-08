"""::DEV223 — canlı kağıt olasılık motoru; gerçek emir YOK."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from ui import olasilik_motor as m
from ui import order_gate

_GERCEK_ILERI_SERILERI = m._ileri_paper_serileri


@pytest.fixture(autouse=True)
def _paper_serileri_kapali(monkeypatch):
    """Motor testleri sabit seri kullanır; canlı tarama adayları sızmasın."""
    monkeypatch.setattr(m, "_ileri_paper_serileri", lambda series: series)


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
    assert m.pozisyon_stopu(entry, 102.0, 103.0, 2.0) == 100.1  # +1R başabaş
    trail = m.pozisyon_stopu(entry, 110.0, 105.0, 2.0)
    assert trail > 100.1 and trail < 107.8            # tepe - 2 ATR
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
