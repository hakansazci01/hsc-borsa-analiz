"""P0-70d maliyet duyarlılığı: tur maliyeti ve rapor satırı."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import p0_70d_maliyet_duyarlilik as p70d  # noqa: E402


def test_tur_maliyetleri_015_ve_020():
    a = p70d.tur_maliyetleri({"commission_pct": 0.0015,
                              "maker_commission_pct": 0.0010})
    b = p70d.tur_maliyetleri({"commission_pct": 0.0020,
                              "maker_commission_pct": 0.0010})
    assert a == {"taker_puan": 0.6, "maker_puan": 0.4}
    assert b == {"taker_puan": 0.7, "maker_puan": 0.4}  # maker değişmedi


def test_satir_alanlari():
    b = {"ozet": {"oos": {"profit_factor": 0.5, "islem": 5,
                          "net_toplam_puan": -2.0, "ucret_toplam_puan": 1.0}},
         "dsr": {"dsr": 0.1}, "pbo": {"pbo": 0.4},
         "karar": {"karar": "doğrulanmadı"}, "fold_sayisi": 12}
    r = p70d.satir("trend_taker", "taker_0.20", 0.7, b, {"sembol": "BTCTRY"})
    assert r["maliyet_puan"] == 0.7 and r["oos_pf"] == 0.5
    assert r["fold"] == 12 and r["karar"] == "doğrulanmadı"
    assert r["ucret_payi"] == 0.3333


def test_iki_senaryo_var():
    assert set(p70d.SENARYOLAR) == {"taker_0.15", "taker_0.20"}
