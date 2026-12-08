"""P0-9 — DSR / PBO / OOS gerçekten hesaplanıyor (uydurma yok).

Sentetik defterler AÇIKÇA test verisidir: değerler elle hesapla doğrulanır.
"""
from __future__ import annotations

import json
import math
import statistics
from datetime import datetime, timedelta
from statistics import NormalDist

import pytest

from ui import edge_senkron as es
from ui import order_gate

SIMDI = datetime(2026, 12, 7, 12, 0, 0)


# --------------------------------------------------------------- yardımcılar
def _kayit(pnl: float, *, konfig: str | None = None, gun_once: float = 5.0,
           i: int = 0) -> dict:
    # zaman sırası = i sırası (aynı gün içinde dakika artışı)
    at = (SIMDI - timedelta(days=gun_once)
          + timedelta(minutes=i)).strftime("%Y-%m-%dT%H:%M:%S")
    row = {"trade_id": f"{konfig or 'x'}-{i}", "at": at, "status": "completed",
           "symbol": "BTCUSDT", "reason": "test", "net_pnl": float(pnl),
           "net_pnl_pct": float(pnl), "commission": 0.1,
           "basis": "net_of_costs"}
    if konfig is not None:
        row["konfig"] = konfig
    return row


def _yaz(yol, kayitlar) -> None:
    yol.write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in kayitlar),
                   encoding="utf-8")


def _dsr_el(pcts: list[float], n_deneme: int) -> float:
    """Bailey & López de Prado DSR — test için bağımsız yazılmış formül."""
    t = len(pcts)
    ort = statistics.fmean(pcts)
    sr = ort / statistics.stdev(pcts)
    m2 = sum((x - ort) ** 2 for x in pcts) / t
    m3 = sum((x - ort) ** 3 for x in pcts) / t
    m4 = sum((x - ort) ** 4 for x in pcts) / t
    y3, y4 = m3 / m2 ** 1.5, m4 / (m2 * m2)
    nd = NormalDist()
    g = 0.5772156649015329
    sr0 = math.sqrt(1 / (t - 1)) * (
        (1 - g) * nd.inv_cdf(1 - 1 / n_deneme)
        + g * nd.inv_cdf(1 - 1 / (n_deneme * math.e)))
    return nd.cdf((sr - sr0) * math.sqrt(t - 1)
                  / math.sqrt(1 - y3 * sr + (y4 - 1) / 4 * sr * sr))


def _a_serisi() -> list[float]:
    """36 işlem: 24 × +10, 12 × -5 (net +180 TL, OOS dilimi pozitif)."""
    seri: list[float] = [-5.0 if (i >= 18 and i % 3 == 0) else 10.0
                         for i in range(36)]
    assert seri.count(-5.0) == 6 and sum(seri) == 270.0
    return seri


@pytest.fixture()
def kazancli_defter(tmp_path):
    """2 konfig × 36 işlem: A kazançlı/istikârlı, B sürekli kayıp."""
    a = _a_serisi()
    # ilk 25 IS, son 11 OOS: OOS ortalaması pozitif kalsın
    assert statistics.fmean(a[25:]) > 0
    kayitlar = ([_kayit(x, konfig="A", i=i) for i, x in enumerate(a)]
                + [_kayit(-5.0, konfig="B", i=i) for i in range(len(a))])
    yol = tmp_path / "paper_forward_v2.jsonl"
    _yaz(yol, kayitlar)
    return yol


# (a) DSR el hesabıyla birebir
def test_dsr_el_hesabiyla_birebir():
    pcts = [2.0, -1.0, 3.0, -2.0, 1.5, 2.5, -0.5, 1.0]
    dsr, neden = es.deflated_sharpe(pcts, 3)
    assert neden is None
    assert dsr == pytest.approx(_dsr_el(pcts, 3), abs=1e-12)
    assert 0.0 <= dsr <= 1.0


def test_dsr_deneme_sayisi_arttikca_duser():
    pcts = [2.0, -1.0, 3.0, -2.0, 1.5, 2.5, -0.5, 1.0, 0.7, -0.3]
    az, _ = es.deflated_sharpe(pcts, 2)
    cok, _ = es.deflated_sharpe(pcts, 500)
    assert az > cok


def test_dsr_deneme_sayisi_yoksa_none_ve_gerekce():
    dsr, neden = es.deflated_sharpe([1.0, -1.0, 2.0], None)
    assert dsr is None and "deneme sayısı" in neden
    dsr1, neden1 = es.deflated_sharpe([1.0, -1.0, 2.0], 1)
    assert dsr1 is None and "deneme sayısı" in neden1


def test_defterde_konfig_yoksa_dsr_ve_pbo_none_nedenli(tmp_path):
    yol = tmp_path / "tek.jsonl"
    _yaz(yol, [_kayit(1.0, i=i) for i in range(36)])
    ist = es.gercek_istatistik(yol=yol, simdi=SIMDI)

    assert ist["n"] == 36 and ist["deneme_sayisi"] is None
    assert ist["dsr"] is None and ist["pbo"] is None
    assert "konfig" in ist["metrik_nedenleri"]["dsr"]
    assert "konfig" in ist["metrik_nedenleri"]["pbo"]
    assert ist["oos_expectancy"] is not None   # OOS tek defterde de hesaplanır


# (b) OOS bölmesi: %70/%30 sınırı + min 10 işlem şartı
def test_oos_bolme_siniri_ve_min_islem():
    seri = [float(i) for i in range(34)]          # %70 → 23 / 11
    oos, detay, neden = es.oos_bolme(seri)
    assert neden is None
    assert detay["is_n"] == 23 and detay["oos_n"] == 11
    assert oos == pytest.approx(statistics.fmean(seri[23:]))
    assert oos == pytest.approx(28.0)             # ort(23..33)

    az, detay2, neden2 = es.oos_bolme([1.0] * 30)  # 21 / 9 → OOS < 10
    assert az is None and detay2["oos_n"] == 9
    assert "≥10" in neden2 and "21/9" in neden2


def test_oos_bolme_istatistik_icinde_uygulanir(kazancli_defter):
    ist = es.gercek_istatistik(yol=kazancli_defter, simdi=SIMDI)
    assert ist["oos_bolme"]["is_n"] == 25 and ist["oos_bolme"]["oos_n"] == 11
    seri = _a_serisi()
    assert ist["oos_expectancy"] == pytest.approx(
        statistics.fmean(seri[25:]), abs=1e-6)


# (c) PBO: konfig yokken None + gerekçe, konfig varken bilinen değer
def test_pbo_konfig_yokken_none():
    pbo, detay, neden = es.cscv_pbo({})
    assert pbo is None and "konfig" in neden and detay["konfig_sayisi"] == 0


def test_pbo_baskin_konfigte_sifir(kazancli_defter):
    ist = es.gercek_istatistik(yol=kazancli_defter, simdi=SIMDI)
    # A her IS diliminde B'den iyi, OOS'ta da iyi → PBO 0
    assert ist["pbo"] == 0.0
    assert ist["pbo_detay"]["S"] == 10
    assert ist["pbo_detay"]["kombinasyon"] == 252       # C(10,5)
    assert ist["pbo_detay"]["konfig_sayisi"] == 2


def test_pbo_hizasiz_konfiklerde_none():
    pbo, _detay, neden = es.cscv_pbo({"A": [1.0, 2.0, 3.0, 4.0],
                                      "B": [1.0, 2.0, 3.0]})
    assert pbo is None and "hizalı" in neden


# (d) Tüm kriterler sağlanınca go=True; biri eksikse False + madde adı
def test_tum_kriterler_saglaninca_go_true(kazancli_defter):
    hedef = kazancli_defter.parent / "edge_verdict.json"
    r = es.senkronize(hedef, simdi=SIMDI, yol=kazancli_defter)
    yazilan = json.loads(hedef.read_text(encoding="utf-8"))

    assert r["go"] is True, r
    assert yazilan["go"] is True and yazilan["failed_criteria"] == []
    assert yazilan["trades"] == 36
    assert yazilan["dsr"] >= es.DSR_MIN
    assert yazilan["pbo"] < es.PBO_MAX
    assert yazilan["oos_expectancy"] > 0
    assert yazilan["stats"]["deneme_sayisi"] == 2
    assert yazilan["stats"]["konfig"] == "A"
    assert yazilan["stats"]["konfig_sayisi"] == 2


def test_oos_negatifse_go_false_ve_madde_adlandirilir(tmp_path):
    seri = [10.0] * 25 + [-10.0] * 11          # son 11 işlem (OOS) zarar
    kayitlar = ([_kayit(x, konfig="A", i=i) for i, x in enumerate(seri)]
                + [_kayit(-5.0, konfig="B", i=i) for i in range(len(seri))])
    yol = tmp_path / "oos_negatif.jsonl"
    _yaz(yol, kayitlar)

    hedef = tmp_path / "v.json"
    r = es.senkronize(hedef, simdi=SIMDI, yol=yol)
    yazilan = json.loads(hedef.read_text(encoding="utf-8"))
    assert r["go"] is False
    assert any("OOS net beklenti" in x for x in yazilan["failed_criteria"])


def test_dsr_esik_altindaysa_go_false(tmp_path):
    """Kazançlı ama gürültülü seri: DSR 0,95 altında kalır."""
    seri = [6.0 if i % 2 == 0 else -5.0 for i in range(36)]
    kayitlar = ([_kayit(x, konfig="A", i=i) for i, x in enumerate(seri)]
                + [_kayit(-5.0, konfig="B", i=i) for i in range(len(seri))])
    yol = tmp_path / "gurultulu.jsonl"
    _yaz(yol, kayitlar)
    ist = es.gercek_istatistik(yol=yol, simdi=SIMDI)
    assert ist["dsr"] is not None and ist["dsr"] < es.DSR_MIN

    hedef = tmp_path / "v.json"
    r = es.senkronize(hedef, simdi=SIMDI, yol=yol)
    yazilan = json.loads(hedef.read_text(encoding="utf-8"))
    assert r["go"] is False
    assert any("DSR" in x and "eşiği" in x for x in yazilan["failed_criteria"])


# (e) Determinizm
def test_ayni_girdi_ayni_cikti(kazancli_defter):
    a = es.gercek_istatistik(yol=kazancli_defter, simdi=SIMDI)
    b = es.gercek_istatistik(yol=kazancli_defter, simdi=SIMDI)
    assert a == b
    h1, h2 = kazancli_defter.parent / "a.json", kazancli_defter.parent / "b.json"
    assert es.senkronize(h1, simdi=SIMDI, yol=kazancli_defter) == \
        es.senkronize(h2, simdi=SIMDI, yol=kazancli_defter)
    assert json.loads(h1.read_text(encoding="utf-8")) == \
        json.loads(h2.read_text(encoding="utf-8"))


def test_esikler_order_gate_ile_ayni():
    assert es.DSR_MIN == order_gate.EDGE_THRESHOLDS["dsr_min"]
    assert es.PBO_MAX == order_gate.EDGE_THRESHOLDS["pbo_max"]
    assert es.OOS_MIN == order_gate.EDGE_THRESHOLDS["oos_expectancy_min"]
    assert es.MIN_TRADES == order_gate.EDGE_THRESHOLDS["min_trades"]
    assert es.MAX_DRAWDOWN_PCT == order_gate.EDGE_THRESHOLDS["max_drawdown_pct"]
