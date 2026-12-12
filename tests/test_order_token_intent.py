"""G1 — ONAY TOKEN'I NİYETE BAĞLI.

Bağımsız denetim bulgusu: `order_gate.guard()` niyet verilmeden çağrılırsa
token'ın sembol/yön/miktar alanları doğrulanmıyordu. Sonuç: bir SELL onayı
başka sembolde ALIM'ı yetkilendirebiliyordu (fail-open).

Bu testler kapının fail-closed davranışını kilitler; koruyucu SATIŞ yolu
(dogru niyetle) çalışmaya devam eder.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from ui import order_gate as og

ACK = {"phrase_ok": True, "ack_ok": True}


@pytest.fixture(autouse=True)
def _temiz_token():
    og.clear_user_order()
    yield
    og.clear_user_order()


def _arm(symbol: str = "BTC_TRY", side: str = "SELL", qty: float = 1.0) -> None:
    ok, why = og.arm_user_order(symbol=symbol, side=side, qty=qty,
                                notional_try=qty * 100.0, **ACK, user="u")
    assert ok, why


def test_niyetsiz_cagri_reddedilir():
    """Niyet yoksa token kullanılamaz; onay ayrıca temizlenir."""
    _arm(side="SELL")
    izin, neden = og.guard("POST", "/orders")
    assert izin is False
    assert "niyet" in neden.lower()
    assert og.user_order_context() is None


def test_sell_onayi_baska_sembolde_alim_yetkilendirmez():
    """ASIL AÇIK: BTC SAT onayı ETH ALIM'ı geçiremez."""
    _arm(symbol="BTC_TRY", side="SELL")
    izin, _ = og.guard("POST", "/orders",
                       intent={"symbol": "ETH_TRY", "side": 0, "qty": 1.0})
    assert izin is False
    assert og.user_order_context() is None


def test_farkli_miktar_reddedilir():
    _arm(side="SELL", qty=1.0)
    izin, _ = og.guard("POST", "/orders",
                       intent={"symbol": "BTC_TRY", "side": 1, "qty": 2.0})
    assert izin is False


def test_eksik_niyet_reddedilir():
    """Miktar alanı olmayan niyet de fail-closed'dur."""
    _arm(side="SELL")
    izin, _ = og.guard("POST", "/orders",
                       intent={"symbol": "BTC_TRY", "side": 1})
    assert izin is False


def test_dogru_niyet_gecer_ve_tek_kullanimliktir():
    """Koruyucu SATIŞ yolu niyetle çalışır; ikinci kullanım reddedilir."""
    _arm(side="SELL", qty=1.0)
    niyet = {"symbol": "BTC_TRY", "side": 1, "qty": 1.0}
    izin, _ = og.guard("POST", "/orders", intent=niyet)
    assert izin is True
    izin2, _ = og.guard("POST", "/orders", intent=niyet)
    assert izin2 is False


def test_arka_plan_kendini_yetkilendirmez():
    """maker_emir temizlik döngüsü arka planda onay token'ı üretmemeli."""
    kaynak = (Path(__file__).resolve().parent.parent / "ui" / "maker_emir.py"
              ).read_text(encoding="utf-8")
    assert "arm_user_order(" not in kaynak
