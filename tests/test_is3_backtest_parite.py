"""İş 3/8 — backtest–paper paritesi (sabit gerçek mum verisi, deterministik).

Veri: `results/THYAO_IS_2y_1d_yfinance.csv` (gerçek THYAO günlük mumları).
Karşılaştırma: symbol, taraf, giriş/çıkış zamanı, fiyat, komisyon; tolerans
yalnız kayan nokta için 1e-9. Fark varsa `karsilastir` alan + kaynak raporlar.
"""
from __future__ import annotations

import copy

import pytest

from ui import backtest_parite as bp
from ui import quant_lab, tr_scalper

TOL = 1e-9
FEE = quant_lab.FEE
SLIP = 0.001


@pytest.fixture(autouse=True)
def _izole(monkeypatch, tmp_path):
    from app.services import paper_engine as pe

    monkeypatch.setattr(pe, "STATE_DIR", tmp_path)
    return tmp_path


def _veri():
    df = bp.veri_yukle()
    assert len(df) >= 400 and {"Open", "High", "Low", "Close", "Volume"} <= set(df.columns)
    return df


def _kos(frame, *, username, **kw):
    kw.setdefault("slippage_pct", SLIP)
    kw.setdefault("commission_pct", FEE)
    plan = bp.hazirla(frame, **kw)
    b = bp.backtest_yolu(frame, plan)
    p = bp.paper_yolu(frame, plan, username=username)
    c = bp.karsilastir(b["trades"], p["trades"], tol=TOL)
    assert c["esit"] is True, c["farklar"]
    return b, p, c


def _ayni_mi(a, b):
    assert a == pytest.approx(b, rel=0.0, abs=TOL)


def test_tek_islem_backtest_paper_ayni():
    df = _veri()
    b, p, _ = _kos(df.iloc[:100], username="tek")
    assert len(b["trades"]) == 1 and len(p["trades"]) == 1
    t = b["trades"][0]
    q = p["trades"][0]
    assert t["symbol"] == q["symbol"] == bp.SEMBOL
    assert t["side"] == q["side"] == "BUY"
    assert t["entry_date"] == q["entry_date"]
    assert t["exit_date"] == q["exit_date"]
    assert t["reason"] == q["reason"] == "Son Gün"
    _ayni_mi(t["entry_price"], q["entry_price"])
    _ayni_mi(t["exit_price"], q["exit_price"])
    _ayni_mi(t["qty"], q["qty"])
    _ayni_mi(t["commission"], q["commission"])
    assert t["commission"] > 0 and q["commission"] > 0
    # Paper kasası ile backtest sermayesi komisyon/kayma sonrası aynı (tam).
    _ayni_mi(p["kasa"]["nakit_exact"], b["result"]["final_equity_exact"])


def test_art_arda_uc_islem_backtest_paper_ayni():
    df = _veri()
    b, p, _ = _kos(df.iloc[:250], username="uch")
    assert len(b["trades"]) == 3 and len(p["trades"]) == 3
    assert [t["reason"] for t in b["trades"]] == ["Sinyal", "MaxHold", "Sinyal"]
    assert [t["entry_date"] for t in b["trades"]] == [t["entry_date"] for t in p["trades"]]
    assert [t["exit_date"] for t in b["trades"]] == [t["exit_date"] for t in p["trades"]]
    # İşlemler art arda, çakışmasız ve zaman sıralı.
    for once, sonra in zip(b["trades"], b["trades"][1:]):
        assert once["exit_date"] <= sonra["entry_date"]
    for t, q in zip(b["trades"], p["trades"]):
        _ayni_mi(t["entry_price"], q["entry_price"])
        _ayni_mi(t["exit_price"], q["exit_price"])
        _ayni_mi(t["commission"], q["commission"])
        _ayni_mi(t["qty"], q["qty"])


def test_stop_ve_hedefle_kapanan_islemler_ayni():
    df = _veri()
    b, p, _ = _kos(df, username="stoptp", atr_stop=False,
                   stop_loss_pct=0.05, take_profit_pct=0.04)
    reasons = [t["reason"] for t in b["trades"]]
    assert "Stop-Loss" in reasons and "Take-Profit" in reasons
    assert len(b["trades"]) == len(p["trades"]) >= 5
    for t, q in zip(b["trades"], p["trades"]):
        assert t["reason"] == q["reason"]
        _ayni_mi(t["entry_price"], q["entry_price"])
        _ayni_mi(t["exit_price"], q["exit_price"])
        _ayni_mi(t["commission"], q["commission"])


def test_komisyonlu_islem_ayni_ve_komisyon_neti_dusurur():
    df = _veri()
    b, p, _ = _kos(df.iloc[:200], username="komisyon", commission_pct=FEE)
    assert len(b["trades"]) == 3
    assert sum(t["commission"] for t in b["trades"]) > 0
    # Paper dolumlarındaki komisyon toplamı işlem listesiyle aynı.
    paper_kom = sum(float(f.get("commission") or 0) for f in p["fills"])
    bt_kom = b["result"]["total_commission_exact"]
    _ayni_mi(paper_kom, bt_kom)
    _ayni_mi(sum(t["commission"] for t in b["trades"]), bt_kom)
    # Aynı veri, komisyon 0'a göre net getiriyi düşürür (iki yol da aynı).
    b_free, p_free, _ = _kos(df.iloc[:200], username="komfree",
                             commission_pct=0.0)
    assert b_free["result"]["total_net_pnl"] > b["result"]["total_net_pnl"]
    _ayni_mi(p_free["kasa"]["nakit_exact"], b_free["result"]["final_equity_exact"])


def test_sinyal_ve_paper_karar_yolu_ayni_fonksiyondan(monkeypatch):
    """tr_scalper.signal kararı = backtest sinyal serisi = quant_lab.signal_at."""
    df = _veri()
    monkeypatch.setattr(tr_scalper, "_audit_signal",
                        lambda symbol, result: result)
    for n, beklenen, token in ((99, "AL", "BUY"), (102, "SAT", "SELL")):
        frame = df.iloc[:n]
        monkeypatch.setattr(tr_scalper.quant_lab, "fetch",
                            lambda symbol, tf, limit=200, _f=frame: _f)
        canli = tr_scalper.signal(bp.SEMBOL)
        assert canli["decision"] == beklenen
        assert quant_lab.signal_at(frame, "pullback", (50,)) == beklenen
        plan = bp.hazirla(frame)
        assert plan["signals"][-1] == token
        assert canli["price"] == pytest.approx(float(frame["Close"].iloc[-1]), abs=TOL)
        assert canli["reason"]


def test_parite_bozulursa_fark_ve_kaynagi_raporlanir():
    df = _veri()
    b, p, _ = _kos(df.iloc[:100], username="boz")
    esit = copy.deepcopy(b["trades"])
    bozuk = copy.deepcopy(p["trades"])
    bozuk[0]["entry_price"] += 1e-6
    c = bp.karsilastir(esit, bozuk, tol=TOL)
    assert c["esit"] is False
    assert c["farklar"][0]["alan"] == "entry_price"
    assert c["farklar"][0]["kaynak"] == "emir fiyatı/yuvarlama"
    kom = copy.deepcopy(p["trades"])
    kom[0]["commission"] += 1e-6
    c2 = bp.karsilastir(esit, kom, tol=TOL)
    assert c2["esit"] is False
    assert c2["farklar"][0]["alan"] == "commission"
    assert c2["farklar"][0]["kaynak"] == "komisyon"
    # İşlem sayısı farkı da yakalanır.
    c3 = bp.karsilastir(esit, [], tol=TOL)
    assert c3["esit"] is False and c3["farklar"][0]["alan"] == "islem_sayisi"
