"""P0-58 kalanı: boyut kapısı defter alanları ve ret denetim izi."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import equity_egrisi as eq  # noqa: E402
from ui import islem_boyut_kapisi as ibk  # noqa: E402
from ui import olasilik_motor as om  # noqa: E402

GECEN = ibk.kontrol(qty=1, fiyat=100, stop=98, kasa=1000)
RED = ibk.kontrol(qty=3, fiyat=100, stop=99, kasa=1000)


def test_gecen_emir_alanlari_dolu():
    d = ibk.defter_alani(GECEN, qty=1, fiyat=100, stop=98, kasa=1000)
    assert d["boyut_kapidan_gecti"] is True and d["boyut_karar"] == "gecis"
    assert d["boyut_qty"] == 1.0 and d["boyut_nominal_tl"] == 100.0
    assert d["boyut_stop_risk_tl"] == 2.0 and d["boyut_stop_risk_pct"] == 0.002
    assert d["boyut_esik_max_nominal_pct"] == 0.25
    assert d["boyut_esik_max_risk_pct"] == 0.02
    assert d["boyut_esik_min_stop_pct"] == 0.001


def test_reddedilen_emir_nedenli_kayit():
    d = ibk.defter_alani(RED, qty=3, fiyat=100, stop=99, kasa=1000)
    assert d["boyut_kapidan_gecti"] is False and d["boyut_karar"] == "ret"
    assert d["boyut_neden"] == "azami_nominal_asildi"
    assert d["boyut_nominal_pct"] == 0.3


def test_denetim_yaz_jsonl_ve_esikler(tmp_path, monkeypatch):
    monkeypatch.setattr(ibk, "DENETIM", tmp_path / "denetim.jsonl")
    ibk.denetim_yaz(RED, sembol="BTC_TRY", qty=3, fiyat=100, stop=99,
                    kasa=1000, kaynak="test")
    ibk.denetim_yaz(GECEN, sembol="ETH_TRY", qty=1, fiyat=100, stop=98,
                    kasa=1000, kaynak="test")
    satirlar = [json.loads(x) for x in
                (tmp_path / "denetim.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(satirlar) == 2
    assert satirlar[0]["boyut_karar"] == "ret" and satirlar[0]["sembol"] == "BTC_TRY"
    assert satirlar[1]["boyut_karar"] == "gecis"
    for r in satirlar:
        assert r["boyut_esik_max_nominal_pct"] == 0.25
        # sır/anahtar alanı yok
        assert not any(k.lower() in ("key", "secret", "token", "password")
                       for k in r)


def test_eski_defter_satiri_bozulmadi():
    # Yeni alanlar yoksa mevcut okuma/atıf davranışı aynı kalır.
    eski = {"side": "SAT", "reason": "izleyen_stop", "strategy": None}
    assert eq.strateji_turet(eski) == "izleyen_stop"
    assert om.zincir_dogrula()["ok"] is True  # gerçek defter değişmedi


def test_pozisyon_kaydi_boyut_alanini_tasir():
    kayit = {"symbol": "BTC_TRY", "qty": 1.0,
             "boyut_kapisi": ibk.defter_alani(GECEN, qty=1, fiyat=100,
                                              stop=98, kasa=1000)}
    ham = json.dumps(kayit, ensure_ascii=False)
    geri = json.loads(ham)
    assert geri["boyut_kapisi"]["boyut_kapidan_gecti"] is True
    assert geri["boyut_kapisi"]["boyut_esik_max_risk_pct"] == 0.02
