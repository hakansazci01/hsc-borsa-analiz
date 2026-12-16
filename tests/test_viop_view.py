"""VİOP görünüm yardımcıları testleri (ağ yok)."""
from __future__ import annotations

import pandas as pd

from ui import viop_view as vv


def _df():
    return pd.DataFrame({
        "code": ["F_THYAO0127", "F_GARAN0127", "F_USDTRY0127"],
        "contract": ["THYAO Ocak 2027", "GARAN Ocak 2027", "USD/TRY Ocak 2027"],
        "price": ["343.55", "143.25", "41.10"],
        "change": ["-1.15", "0.42", "0.01"],
        "volume_tl": ["88759970", "14131295", "500000"],
        "volume_qty": ["100", "50", "10"],
        "category": ["stock", "stock", "currency"],
    })


def test_temizle_sayisal_donusum():
    df = _df()
    df.loc[0, "price"] = "bozuk"
    out = vv.temizle(df)
    assert out.loc[0, "price"] == 0.0
    assert out.loc[1, "price"] == 143.25


def test_temizle_bos():
    assert vv.temizle(None).empty
    assert vv.temizle(pd.DataFrame()).empty


def test_filtre_kategori():
    out = vv.filtre(_df(), kategori="stock")
    assert len(out) == 2
    assert set(out["category"]) == {"stock"}


def test_filtre_arama():
    out = vv.filtre(_df(), arama="garan")
    assert len(out) == 1
    assert out.iloc[0]["code"] == "F_GARAN0127"


def test_en_hacimli():
    out = vv.en_hacimli(_df(), n=2)
    assert list(out["code"]) == ["F_THYAO0127", "F_GARAN0127"]


def test_kategori_ozet():
    oz = vv.kategori_ozet(_df())
    assert oz["stock"]["adet"] == 2
    assert oz["stock"]["hacim"] == 150.0
    assert oz["currency"]["adet"] == 1


def _opsiyon_df():
    return pd.DataFrame({
        "code": ["O_GARANE1226C145.00", "O_GARANE1226P140.00",
                 "O_THYAOE1226C350.00"],
        "contract": ["GARAN Aralik 2026 Call 145.00 E",
                     "GARAN Aralik 2026 Put 140.00 E",
                     "THYAO Aralik 2026 Call 350.00 E"],
        "price": [1.92, 1.10, 10.61],
        "change": [-12.73, 5.0, 55.12],
        "volume_tl": [29000, 12000, 630000],
        "volume_qty": [29000.0, 12000.0, 630000.0],
        "category": ["stock", "stock", "stock"],
    })


def test_opsiyon_ayristir():
    o = vv.opsiyon_ayristir(_opsiyon_df())
    assert list(o["tur"]) == ["Call", "Put", "Call"]
    assert list(o["kullanim"]) == [145.0, 140.0, 350.0]
    assert list(o["dayanak"]) == ["GARAN", "GARAN", "THYAO"]


def test_opsiyon_ozet():
    oz = vv.opsiyon_ozet(_opsiyon_df())
    assert oz["adet"] == 3
    assert oz["call"] == 2 and oz["put"] == 1
    assert oz["kullanim_olan"] == 3
    assert oz["en_hacimli_dayanaklar"][0][0] == "THYAO"


def test_opsiyon_bos():
    assert vv.opsiyon_ozet(None) == {}
    assert vv.opsiyon_ayristir(pd.DataFrame()).empty
