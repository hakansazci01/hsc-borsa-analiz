"""P0-35 — iki sayi tutarli: birim ve hesap."""
from __future__ import annotations

import json
from pathlib import Path

from ui import equity_egrisi as eq
from ui import net_hesabi as nh
from ui import panel_gerceklik as pg

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "olasilik_motor_ledger.jsonl"
STATE = ROOT / "users" / "olasilik_motor_state.json"


def _sat():
    rows = [json.loads(x) for x in LEDGER.read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if r.get("side") == "SAT"]


def test_ledger_ornek_ilk_son():
    sat = _sat()
    assert len(sat) >= 5
    # ilk 5 ve son 5 net_pct degerleri yuzde puani (kucuk sayilar)
    for r in sat[:5] + sat[-5:]:
        v = float(r.get("net_pct"))
        assert -200 < v < 200


def test_iki_hesap_ayni_sonuc():
    sat = _sat()
    # hesap 1: net_hesabi kumulatif_net
    nets = [r.get("net_pct") for r in sat]
    h1 = nh.kumulatif_net(nets)[-1]
    # hesap 2: equity_egrisi seri
    h2 = eq.seri(sat, 0)[-1][1]
    assert abs(h1 - h2) < 1e-6


def test_birim_karisirsa_yakalar():
    sat = _sat()
    # para biriminde (baslangic 100000) sonuc farkli olmali -> birim karisikligi
    yanlis = eq.seri(sat, 100000)[-1][1]
    dogru = eq.seri(sat, 0)[-1][1]
    assert yanlis != dogru


def test_gercek_dosya_toplam_esit():
    sat = _sat()
    toplam = sum(float(r.get("net_pct") or 0) for r in sat)
    seri_son = eq.seri(sat, 0)[-1][1]
    assert abs(toplam - seri_son) < 1e-6
    # state bir SNAPSHOT: defter büyürken state geride kalabilir. Karşılaştırma
    # state'in kendi "closed" sayısına kadar olan defter toplamıyla yapılır
    # (sabit 5.0 toleransı canlı defter büyüyünce yanlış kırılıyordu).
    st = json.loads(STATE.read_text(encoding="utf-8"))
    n = int(st.get("closed") or 0)
    # State (closed/net_pct_cum) DCA-dışı ana strateji kapanışlarını sayar;
    # DCA kapanışları ledger'da ayrı strateji olarak tutulur (bkz.
    # tests/test_strateji_teshis.py::test_state_mutabakat_ve_dca_farki).
    # Bu yüzden state'in kendi closed sayısıyla karşılaştırma DCA-dışı
    # SAT satırları üzerinden yapılır; eşik aynen 5.0 kalır.
    sat_state = [r for r in sat
                 if str(r.get("strategy") or "") != "dca"
                 and not str(r.get("reason") or "").startswith("dca:")]
    if n > 0 and n <= len(sat_state):
        toplam_state = sum(float(r.get("net_pct") or 0)
                           for r in sat_state[:n])
        assert abs(toplam_state - float(st.get("net_pct_cum"))) < 5.0
