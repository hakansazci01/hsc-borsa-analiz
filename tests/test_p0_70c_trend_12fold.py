"""P0-70c: 12 fold geometrisi, ikinci veri sembolü ve özet satırı."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import p0_70_trend_dogrulama as p70  # noqa: E402
from scripts import p0_70c_trend_12fold as p70c  # noqa: E402


def test_foldlari_12_ve_cakismaz():
    folds = p70.foldlari(12000, windows=12)
    assert len(folds) == 12
    for tr_s, tr_e, te_s, te_e in folds:
        assert 0 <= tr_s < tr_e <= te_s < te_e <= 12000
    for a, b in zip(folds, folds[1:]):
        assert a[3] <= b[2]


def test_ozet_satiri_ic_ice_oos_okur():
    b = {"ozet": {"egitim": {"islem": 1},
                  "oos": {"islem": 11, "profit_factor": 0.404,
                          "net_toplam_puan": -13.7, "ucret_toplam_puan": 6.6}},
         "dsr": {"dsr": 0.016}, "pbo": {"pbo": 0.377},
         "karar": {"karar": "doğrulanmadı", "neden": "DSR düşük"},
         "fold_sayisi": 12}
    r = p70c.ozet_satiri("BTC-taker", b, {"sembol": "BTCTRY", "bar": 10000})
    assert r["islem"] == 11 and r["oos_pf"] == 0.404
    assert r["fold"] == 12 and r["karar"] == "doğrulanmadı"
    assert r["ucret_payi"] is not None and 0 < r["ucret_payi"] < 1


def test_ikinci_veri_borsa_sembolu_alt_cizgisiz(monkeypatch):
    url = []

    def _json(u, timeout=25):
        url.append(u)
        return [[1700000000000, "1", "2", "0.5", "1.5", "10",
                 1700003599999, "0", 1, "0", "0", "0"]]

    monkeypatch.setattr(p70, "_json", _json)
    df = p70.veri_cek(parca=1, sembol="ETH_TRY")
    assert len(df) == 1
    assert "symbol=ETHTRY" in url[0]
    assert "ETH_TRY" not in url[0]
