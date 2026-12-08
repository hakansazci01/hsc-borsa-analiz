"""Ön kayıt + kilitli holdout testleri — uyarlamalı overfit kontrolü, live YOK."""

from __future__ import annotations

from ui import preregistration as pr


def _fp(n=500):
    return pr.data_fingerprint("BTC_TRY", "4h", n, 100.0, 121.0)


def _reg(registry, hid="P1", fp=None, **kw):
    args = {"hid": hid, "hypothesis": "ADX gate 40 korur",
                "parameter": "regime_gate=40", "expected_net_pct": 0.3,
                "falsifier": "net<=0 veya 30 islem alti ise RED",
                "fingerprint": fp or _fp()}
    args.update(kw)
    return pr.preregister(registry, **args)


def test_fingerprint_is_stable_and_fail_closed():
    assert _fp() == _fp()
    assert _fp() != pr.data_fingerprint("BTC_TRY", "4h", 500, 100.0, 122.0)
    assert pr.data_fingerprint("BTC_TRY", "4h", 0, 100.0, 121.0) is None
    assert pr.data_fingerprint("BTC_TRY", "4h", 500, "x", 121.0) is None


def test_preregister_locks_and_rejects_reuse_of_same_data():
    r = pr.new_registry()
    assert _reg(r)["ok"] is True
    assert r["registrations"][0]["locked"] is True
    assert _reg(r, hid="P2")["reasons"] == ["holdout:data_already_used"]
    assert "prereg:duplicate_id" in _reg(r)["reasons"]
    assert r["live_allowed"] is False


def test_preregister_validation():
    r = pr.new_registry()
    assert _reg(r, hypothesis="")["reasons"] == ["prereg:hypothesis_missing"]
    assert _reg(r, falsifier="")["reasons"] == ["prereg:falsifier_missing"]
    assert _reg(r, fingerprint="short")["reasons"] == ["prereg:fingerprint_invalid"]
    assert _reg(r, expected_net_pct="x")["reasons"] == ["prereg:expected_invalid"]


def test_check_test_detects_spec_drift():
    r = pr.new_registry()
    _reg(r)
    fp = _fp()
    ok = pr.check_test(r, hid="P1", fingerprint=fp,
                       parameter_actual="regime_gate=40", expected_actual=0.3)
    assert ok["test_valid"] is True
    bad = pr.check_test(r, hid="P1", fingerprint=fp,
                        parameter_actual="regime_gate=20", expected_actual=0.3)
    assert bad["test_valid"] is False
    assert "prereg:spec_drift_parameter" in bad["reasons"]
    wrong_data = pr.check_test(r, hid="P1", fingerprint=_fp(499),
                               parameter_actual="regime_gate=40", expected_actual=0.3)
    assert "holdout:fingerprint_mismatch" in wrong_data["reasons"]


def test_finalize_applies_falsifier_without_leniency():
    r = pr.new_registry()
    _reg(r)
    out = pr.finalize(r, hid="P1", observed_net_pct=-1.7, observed_trades=3,
                      dsr=0.326, pbo=0.4, test_was_valid=True)
    assert out["verdict"] == "NO-GO"
    assert "falsifier:net_not_positive" in out["reasons"]
    assert "falsifier:trades_below_min" in out["reasons"]
    assert "falsifier:dsr_below_0.95" in out["reasons"]
    assert out["live_allowed"] is False
    assert r["used_fingerprints"]  # veri artık kullanılmış sayılır


def test_good_result_still_candidate_and_never_live():
    r = pr.new_registry()
    _reg(r)
    out = pr.finalize(r, hid="P1", observed_net_pct=0.5, observed_trades=35,
                      dsr=0.98, pbo=0.05, test_was_valid=True)
    assert out["verdict"] == "GO-ADAYI"
    assert out["reasons"] == []
    assert out["live_allowed"] is False


def test_invalid_test_always_no_go():
    r = pr.new_registry()
    _reg(r)
    out = pr.finalize(r, hid="P1", observed_net_pct=5.0, observed_trades=100,
                      dsr=0.99, pbo=0.01, test_was_valid=False)
    assert out["verdict"] == "NO-GO"
    assert "prereg:test_invalid_spec_drift" in out["reasons"]
