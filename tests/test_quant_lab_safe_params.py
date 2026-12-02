# -*- coding: utf-8 -*-
"""Meta + Gemini ::DEV79 — kayıtlı parametre çözümünde eval kaldırıldı (#28)."""
from __future__ import annotations

from pathlib import Path

from ui import quant_lab as ql

ROOT = Path(__file__).resolve().parent.parent


def test_safe_params_accepts_own_records():
    assert ql.safe_params("(1, 2)") == (1, 2)
    assert ql.safe_params("[3, 4]") == [3, 4]
    assert ql.safe_params("{'a': 1}") == {"a": 1}


def test_safe_params_rejects_malicious_or_broken():
    for bad in ("__import__('os').system('echo x')", "(1,", "None", "123", "", None):
        assert ql.safe_params(bad) is None


def test_source_has_no_eval_on_params():
    source = (ROOT / "ui" / "quant_lab.py").read_text(encoding="utf-8")
    assert "ast.literal_eval" in source
    assert 'eval(r["params"]' not in source
