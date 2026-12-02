# -*- coding: utf-8 -*-
"""::DEV — net edge kapısı ve kesirli Kelly (maliyet sonrası kâr odaklılık)."""
from __future__ import annotations

import json
from pathlib import Path

from ui import kar_tahmini as kt, net_edge as ne


def _yaz(path: Path, net_pctleri: list[float]) -> None:
    rows = []
    for i, net in enumerate(net_pctleri):
        rows.append({"kind": "ORDER", "date": "29.11.2026", "side": "BUY",
                     "symbol": "XRP_TRY", "qty": 1.0, "ts": i * 2, "user": "u",
                     "result": {"ok": True, "data": {"data": {
                         "executedPrice": "50", "executedQty": "1"}}}})
        rows.append({"kind": "ORDER", "date": "29.11.2026", "side": "SELL",
                     "symbol": "XRP_TRY", "qty": 1.0, "ts": i * 2 + 1, "user": "u",
                     "result": {"ok": True, "exit": str(50 * (1 + net / 100)),
                                "entry": "50", "net": net}})
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


def test_negatif_edge_emri_kapatir(monkeypatch, tmp_path):
    led = tmp_path / "ledger.jsonl"
    _yaz(led, [-1.0] * 12)
    monkeypatch.setattr(kt, "LEDGER", led)
    kt._CACHE["data"] = None
    izin, gerekce, s = ne.karar()
    assert izin is False
    assert "negatif" in gerekce
    assert ne.kelly_orani() == 0.0 and ne.pozisyon_try(1000) == 0.0


def test_yetersiz_orneklem_emri_kapatir(monkeypatch, tmp_path):
    led = tmp_path / "ledger.jsonl"
    _yaz(led, [2.0] * 3)
    monkeypatch.setattr(kt, "LEDGER", led)
    kt._CACHE["data"] = None
    izin, gerekce, _ = ne.karar()
    assert izin is False and "örneklem" in gerekce


def test_pozitif_edge_kesirli_kelly_ile_acilir(monkeypatch, tmp_path):
    led = tmp_path / "ledger.jsonl"
    # 20 işlem: %6 kazanç / %1 zarar → net beklenti pozitif ve güven aralığı > 0
    _yaz(led, [6.0 if i % 2 == 0 else -1.0 for i in range(20)])
    monkeypatch.setattr(kt, "LEDGER", led)
    kt._CACHE["data"] = None
    monkeypatch.setattr(ne.fee_guard, "live_fees", lambda: {
        "ok": True, "maker_pct": 0.001, "taker_pct": 0.002})
    izin, gerekce, s = ne.karar()
    assert izin is True, gerekce
    assert s["mean_pct"] > 0 and s["ci_low_pct"] > 0
    oran = ne.kelly_orani()
    assert 0 < oran <= ne.MAX_FRACTION
    assert ne.pozisyon_try(1000) == round(1000 * oran, 2)


def test_motor_ve_panel_baglantisi():
    root = Path(__file__).resolve().parent.parent
    m = (root / "ui" / "olasilik_motor.py").read_text(encoding="utf-8")
    assert "net_edge as _ne" in m and "_ne.karar()" in m
    # Mutlak edge artık girişi ENGELLEMEZ; bilgi amaçlı ölçülür.
    assert "_ne2.pozisyon_try" not in m
    p = (root / "app_pages" / "bot_durumu.py").read_text(encoding="utf-8")
    assert "NET EDGE KAPISI" in p and "net_edge as _ne" in p
