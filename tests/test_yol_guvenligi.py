"""2.1 — Yol geçişi doğrulaması."""
from __future__ import annotations

import pytest

from ui.yol_guvenligi import guvenli_yol


def test_normal_ad_kabul(tmp_path):
    assert guvenli_yol(tmp_path, "rapor.md") == (tmp_path / "rapor.md").resolve()


def test_ust_dizin_red(tmp_path):
    for ad in ("../x", "a..b", "..", ".", ""):
        with pytest.raises(ValueError):
            guvenli_yol(tmp_path, ad)


def test_ayirici_ve_mutlak_yol_red(tmp_path):
    for ad in ("a/b", "a"+chr(92)+"b", "/etc/passwd", "C:secret.txt", "c:"+chr(92)+"x"):
        with pytest.raises(ValueError):
            guvenli_yol(tmp_path, ad)


def test_surucu_harfi_ve_null_red(tmp_path):
    with pytest.raises(ValueError):
        guvenli_yol(tmp_path, "C:foo")
    with pytest.raises(ValueError):
        guvenli_yol(tmp_path, "a"+chr(0)+"b")


def test_uzanti_ve_kok_disina_cikis_yok(tmp_path):
    with pytest.raises(ValueError):
        guvenli_yol(tmp_path, "x.exe", izinli_uzantilar=(".md",))
    p = guvenli_yol(tmp_path, "rapor.MD", izinli_uzantilar=(".md",))
    assert p.parent == tmp_path.resolve()
