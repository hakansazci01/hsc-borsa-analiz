"""Meta GÖREV2 — kilitli holdout ve pek engeli testleri (fail-closed)."""

from __future__ import annotations

import pytest

from ui import locked_holdout as lh


def test_fingerprint_stable_and_fail_closed():
    a = lh.fingerprint([1, 2, 3])
    assert a == lh.fingerprint([1, 2, 3])
    assert a != lh.fingerprint([1, 2, 4])
    assert lh.fingerprint([]) is None
    assert lh.fingerprint(None) is None


def test_manifest_requires_distinct_fingerprints():
    m = lh.create_manifest(symbol="BTC_TRY", interval="4h",
                           scan_fp="a", holdout_fp="a", scan_rows=300, holdout_rows=200)
    assert m["ok"] is False
    m = lh.create_manifest(symbol="BTC_TRY", interval="4h",
                           scan_fp="a", holdout_fp="b", scan_rows=300, holdout_rows=200)
    assert m["ok"] is True
    assert m["locked"] is True and m["peeked"] is False
    assert m["live_allowed"] is False


def test_no_peek_before_test_phase():
    m = lh.create_manifest(symbol="BTC_TRY", interval="4h",
                           scan_fp="a", holdout_fp="b", scan_rows=300, holdout_rows=200)
    assert lh.request_test(m, "b", phase="scan")["reason"] == "holdout:scan_phase_no_peek"
    assert lh.request_test(m, "a", phase="test")["reason"] == "holdout:fingerprint_mismatch"
    assert lh.request_test(m, "b", phase="test")["ok"] is True


def test_holdout_single_use():
    m = lh.create_manifest(symbol="BTC_TRY", interval="4h",
                           scan_fp="a", holdout_fp="b", scan_rows=300, holdout_rows=200)
    assert lh.request_test(m, "b")["ok"] is True
    assert lh.mark_used(m)["ok"] is True
    assert lh.request_test(m, "b")["reason"] == "holdout:already_used"
    assert lh.request_test({}, "b")["reason"] == "holdout:not_locked"


def test_temporal_split_no_shuffle():
    s = lh.split_indices(100, 0.3)
    assert s["ok"] is True and s["cut"] == 70
    assert s["test"][0] == 70 and s["test"][-1] == 99
    assert lh.split_indices(5)["ok"] is False
    assert lh.split_indices(100, 0.9)["ok"] is False
