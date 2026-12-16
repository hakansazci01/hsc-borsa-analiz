"""1.5 — Aylık performans özeti: 30 gün, puanlar, kazanma, ücret payı, günlük, veri yok."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import aylik_ozet as ao  # noqa: E402

NOW = 2_000_000_000.0
ROWS = [
    {"side": "AL", "ts": NOW - 10, "net_pct": 99.0},
    {"side": "SAT", "ts": NOW - 100, "net_pct": 2.0, "gross_pct": 3.0, "cost_pct": 1.0},
    {"side": "SAT", "ts": NOW - 200, "net_pct": -1.0, "gross_pct": -0.5, "cost_pct": 0.5},
    {"side": "SELL", "ts": NOW - 40 * 86400, "net_pct": 50.0, "gross_pct": 50.0, "cost_pct": 0.0},
]


def test_ozet_hesaplari():
    o = ao.ozet(ROWS, simdi=NOW)
    assert o["veri_yok"] is False and o["islem"] == 2
    assert o["net_puan"] == 1.0 and o["ortalama_puan"] == 0.5
    assert o["kazanma_orani"] == 0.5 and o["en_iyi"] == 2.0 and o["en_kotu"] == -1.0
    assert o["ucret_payi"] == round(1.5 / 3.5, 4)
    assert len(o["gunluk"]) == 1 and o["gunluk"][0]["islem"] == 2


def test_veri_yok_ve_bos_defter(tmp_path):
    o = ao.ozet([], simdi=NOW)
    assert o["veri_yok"] is True and o["islem"] == 0 and o["gunluk"] == []
    o2 = ao.ozet(yol=tmp_path / "yok.jsonl", simdi=NOW)
    assert o2["veri_yok"] is True
    assert "veri yok" in ao.markdown(o).lower()


def test_markdown_ve_panel_apptest():
    md = ao.markdown(ao.ozet(ROWS, simdi=NOW))
    assert "Kapanan işlem: 2" in md and "| Gün |" in md
    from streamlit.testing.v1 import AppTest
    a = AppTest.from_file(str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Aylık özet" in str(x.value) for x in a.subheader)
