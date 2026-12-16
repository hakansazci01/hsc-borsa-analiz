"""B.4 — Sembol kuralları: min adet, adet/fiyat adımı, yuvarlama/ret, meta yok."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import emir_kurallari as ek  # noqa: E402

META = {"step": 0.001, "min_qty": 0.01, "tick": 0.01, "min_notional": 1.0}
ORDER = {"symbol": "BTC_TRY", "side": "BUY", "qty": 0.05, "price": 100.0}


def test_min_adet_alti_ret():
    r = ek.validate({**ORDER, "qty": 0.005}, META)
    assert r["ok"] is False and r["reason_code"] == "lot_adedi_gecersiz"


def test_adet_adimi_kat_degilse_ret():
    r = ek.validate({**ORDER, "qty": 0.0505}, META)
    assert r["ok"] is False and r["reason_code"] == "lot_adedi_gecersiz"
    assert ek.validate(ORDER, META)["ok"] is True


def test_fiyat_adimi_ret():
    r = ek.validate({**ORDER, "price": 100.005}, META)
    assert r["ok"] is False and r["reason_code"] == "fiyat_adimi_gecersiz"


def test_yuvarlama_asagi_ve_min_alti_ret():
    r = ek.yuvarla(0.0599, 100.009, META)
    assert r["ok"] is True and r["qty"] == 0.059 and r["price"] == 100.0
    r2 = ek.yuvarla(0.0099, 100.0, META)
    assert r2["ok"] is False and r2["reason_code"] == "lot_adedi_gecersiz"
    r3 = ek.yuvarla(0.05, 100.0, {"step": 0.001, "min_qty": 0.01})
    assert r3["ok"] is False and r3["reason_code"] == "fiyat_adimi_gecersiz"


def test_meta_yokken_mevcut_davranis_fail_closed():
    r = ek.validate(ORDER, None)
    assert r["ok"] is False and r["reason_code"] == "metadata_yok"
    r2 = ek.validate(ORDER, {})
    assert r2["reason_code"] == "metadata_yok"
    assert ek.yuvarla(0.05, 100.0, None)["reason_code"] == "metadata_yok"


def test_panel_apptest_kural_tablosu():
    from streamlit.testing.v1 import AppTest

    a = AppTest.from_file(
        str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Sembol kuralları" in str(x.value) for x in a.subheader)
