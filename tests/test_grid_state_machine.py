"""Meta tasarımı grid durum makinesi testleri — fail-closed, terminal KAPAT, live YOK."""

from __future__ import annotations

from ui import grid_state_machine as gsm


def _args(**over):
    base = {"balance_try": 506.0, "peak_balance_try": 506.0, "adx_4h": 18.0,
                "data_age_min": 15.0, "in_band": True, "open_orders_known": True,
                "now": 1000000.0}
    base.update(over)
    return base


def test_default_state_is_pause():
    s = gsm.new_state()
    assert s["state"] == gsm.PAUSE
    assert s["live_allowed"] is False


def test_close_conditions_are_terminal():
    for over in ({"balance_try": 460.0}, {"data_age_min": 130.0},
                 {"open_orders_known": False}, {"balance_try": 400.0, "peak_balance_try": 506.0}):
        s = gsm.new_state()
        r = gsm.evaluate(s, **_args(**over))
        assert r["state"] == gsm.CLOSE, over
        assert r["cancel_all_orders"] is True
        assert r["live_allowed"] is False
        # terminal: sonraki çağrıda da KAPAT
        assert gsm.evaluate(s, **_args())["state"] == gsm.CLOSE


def test_pause_conditions():
    for over in ({"adx_4h": 42.0}, {"data_age_min": 35.0},
                 {"in_band": False}, {"peak_balance_try": 525.0, "balance_try": 506.0}):
        s = gsm.new_state()
        r = gsm.evaluate(s, **_args(**over))
        assert r["state"] == gsm.PAUSE, over


def test_resume_after_cooldown_and_good_conditions():
    s = gsm.new_state()
    s["cooldown_until"] = 1_001_000.0  # now=1_000_000 -> soğuma devam ediyor
    assert gsm.evaluate(s, **_args())["state"] == gsm.PAUSE
    s["cooldown_until"] = 999000.0
    # Meta Tur-11: DEVAM için gölge net gerekir (gerçek döngü yok).
    assert gsm.evaluate(s, **_args())["state"] == gsm.PAUSE
    gsm.record_shadow_cycle(s, net_pct=0.9)  # 1 gölge yetmez (Meta Tur-12)
    assert gsm.evaluate(s, **_args())["state"] == gsm.PAUSE
    gsm.record_shadow_cycle(s, net_pct=0.8)
    gsm.record_shadow_cycle(s, net_pct=1.0)  # 3 ardışık pozitif -> DEVAM
    r = gsm.evaluate(s, **_args())
    assert r["state"] == gsm.RUN
    assert r["live_allowed"] is False


def test_loss_streak_escalation():
    s = gsm.new_state()
    gsm.record_cycle(s, net_profit_try=-1.0)
    gsm.record_cycle(s, net_profit_try=-1.0)
    assert s["consecutive_losses"] == 2
    assert s["cooldown_until"] > 0
    gsm.record_cycle(s, net_profit_try=-1.0)
    assert gsm.evaluate(s, **_args())["state"] == gsm.PAUSE
    gsm.record_cycle(s, net_profit_try=-1.0)
    gsm.record_cycle(s, net_profit_try=-1.0)
    assert gsm.evaluate(s, **_args())["state"] == gsm.CLOSE
    # Terminal durumda kayıt yapılamaz; önce manuel reset gerekir (Meta kuralı).
    gsm.manual_reset(s)
    gsm.record_cycle(s, net_profit_try=2.0)
    assert s["consecutive_losses"] == 0


def test_missing_data_is_fail_closed():
    s1 = gsm.new_state()
    assert gsm.evaluate(s1, **_args(data_age_min=None))["state"] == gsm.CLOSE
    s2 = gsm.new_state()
    assert gsm.evaluate(s2, **_args(adx_4h=None))["state"] == gsm.PAUSE


def test_manual_reset_only():
    s = gsm.new_state()
    gsm.evaluate(s, **_args(balance_try=400.0))
    assert s["state"] == gsm.CLOSE
    assert gsm.manual_reset(s)["ok"] is True
    assert s["state"] == gsm.PAUSE


def test_no_deadlock_shadow_cycle_fixes_pause():
    # Meta Tur-11: DURAKLAT'a negatif netle girildi; gerçek döngü olmadığı için
    # last_net hiç pozitif olmazdı -> sonsuz DURAKLAT. Gölge döngü bunu çözer.
    s = gsm.new_state()
    gsm.record_cycle(s, net_profit_try=-2.0)
    assert s["last_net_positive"] is False
    s["cooldown_until"] = 0.0
    assert gsm.evaluate(s, **_args())["state"] == gsm.PAUSE
    out = gsm.record_shadow_cycle(s, net_pct=1.1)
    assert out["orders_placed"] == 0 and out["live_allowed"] is False
    assert gsm.evaluate(s, **_args())["state"] == gsm.PAUSE  # 1 gölge gürültüdür
    gsm.record_shadow_cycle(s, net_pct=0.4)
    gsm.record_shadow_cycle(s, net_pct=0.6)
    assert gsm.evaluate(s, **_args())["state"] == gsm.RUN


def test_shadow_window_alternative():
    # 3 ardışık yok ama 10 gölge döngüde net > 0 -> DEVAM (Meta Tur-12)
    s = gsm.new_state()
    for value in (0.5, -0.4, 0.5, -0.4, 0.5, -0.4, 0.5, -0.4, 0.5, 0.6):
        gsm.record_shadow_cycle(s, net_pct=value)
    assert gsm.shadow_resume_ready(s) is True
    assert gsm.evaluate(s, **_args())["state"] == gsm.RUN


def test_gross_positive_net_negative_counts_as_loss():
    s = gsm.new_state()
    gsm.record_cycle(s, net_profit_try=-0.5)  # brüt kârlı olsa da NET zarar
    assert s["consecutive_losses"] == 1
    assert gsm.record_cycle(s, net_profit_try="x")["ok"] is False
