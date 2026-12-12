"""GELİŞMİŞ EMİR TİPLERİ (P0) — doğrulama ve maker planı; emir göndermez."""
from __future__ import annotations

from ui import order_types as ot


def test_validate_flags_temel():
    r = ot.validate_flags(post_only=True, side="BUY")
    assert r["ok"] is True and r["go"] is False and r["live_allowed"] is False
    assert r["flags"]["post_only"] is True


def test_post_only_ve_reduce_only_cakisamaz():
    r = ot.validate_flags(post_only=True, reduce_only=True)
    assert r["ok"] is False and "cakisma" in r["reason"]


def test_reduce_only_pozisyon_kontrolleri():
    assert ot.validate_flags(reduce_only=True, qty=1, position_qty=0)["ok"] is False
    assert ot.validate_flags(reduce_only=True, qty=0, position_qty=2)["ok"] is False
    assert ot.validate_flags(reduce_only=True, side="SELL", qty=3,
                             position_qty=2)["ok"] is False
    assert ot.validate_flags(reduce_only=True, side="SELL", qty=2,
                             position_qty=2)["ok"] is True


def test_chase_price_maker_tarafinda_kalir():
    al = ot.chase_price(100.0, 100.5, "BUY", offset_bps=5)
    assert al["ok"] is True and 100.0 < al["price"] < 100.5
    sat = ot.chase_price(100.0, 100.5, "SELL", offset_bps=5)
    assert sat["ok"] is True and 100.0 < sat["price"] < 100.5
    assert ot.chase_price(100.0, 100.0, "BUY")["ok"] is False
    assert ot.chase_price(0, 1, "BUY")["ok"] is False
    assert ot.chase_price(1, 2, "HOLD")["ok"] is False


def test_post_only_check():
    assert ot.post_only_check(99.0, 100.0, 101.0, "BUY")["ok"] is True
    assert ot.post_only_check(101.0, 100.0, 101.0, "BUY")["ok"] is False
    assert ot.post_only_check(101.0, 100.0, 101.0, "SELL")["ok"] is True
    assert ot.post_only_check(99.0, 100.0, 101.0, "SELL")["ok"] is False
    assert ot.post_only_check(99.0, 100.0, 101.0, "X")["ok"] is False
