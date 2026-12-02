# -*- coding: utf-8 -*-
"""::DEV — kâr odaklı taktik: geniş evren, maliyet, kâr kilidi, rotasyon."""
from __future__ import annotations

from pathlib import Path

from ui import kar_odakli_strateji as kos


def test_taktik_tum_kurallari_tasiyor():
    for k in ("evren", "secim", "giris", "kar", "zarar",
              "rotasyon", "komisyon", "hedef"):
        assert k in kos.TAKTIK and len(kos.TAKTIK[k]) > 20
    assert "sabit" in kos.TAKTIK["evren"].lower()
    assert "maliyet" in kos.TAKTIK["rotasyon"].lower()


def test_kar_kilidi_ve_fail_closed():
    # ATR %2 → 1R = 3.0 (taban %0,5 = 0,5'ten büyük).
    assert kos.kar_kilidi(100, 106, 106, 2.0) == 103.0
    assert kos.kar_kilidi(100, 103, 103, 2.0) == 0.0   # +2R altında kilit yok
    assert kos.kar_kilidi(0, 100, 110, 2.0) == 0.0


def test_ayni_coin_ortalama_izinli(monkeypatch, tmp_path):
    from ui import kullanici_emir as _ke

    monkeypatch.setattr(_ke, "REAL_POS_FILE", tmp_path / "pos.json")
    # 1) Pozisyon yoksa yeni girişe izin ver.
    (tmp_path / "pos.json").write_text("{}", encoding="utf-8")
    assert kos.ayni_coin_ortalama_izinli("XRP_TRY", 47.0)[0] is True
    # 2) Aynı coin açıkken yeniden giriş yok.
    (tmp_path / "pos.json").write_text(
        '{"XRP_TRY": {"user": "u", "qty": 2.0, "entry": 47.5}}',
        encoding="utf-8")
    assert kos.ayni_coin_ortalama_izinli("XRP_TRY", 47.8, giris_cap_pct=1.0)[0] is False
    # 3) Ortalama maliyeti düşüren girişte izin ver (yeni coin senaryosu).
    (tmp_path / "pos.json").write_text("{}", encoding="utf-8")
    assert kos.ayni_coin_ortalama_izinli("XRP_TRY", 47.0)[0] is True


def test_rotasyon_maliyeti_asiyor_mu():
    ok, neden = kos.rotasyon_gerekli(0.60, 0.61)   # %1 < %1,25
    assert ok is False and "maliyet" in neden
    ok2, neden2 = kos.rotasyon_gerekli(0.60, 0.65)  # %5 > %1,25
    assert ok2 is True and "uygun" in neden2
    assert kos.rotasyon_gerekli("x", 0.6)[0] is False


def test_gunluk_ozet_ve_sayfa():
    o = kos.gunluk_ozet()
    assert o["ok"] is True and o["verdict"] == "NO-GO"
    assert isinstance(o["onayli"], list) and o["rotasyon_limiti"] >= 1
    root = Path(__file__).resolve().parent.parent
    src = (root / "app_pages" / "kar_stratejisi.py").read_text(encoding="utf-8")
    for token in ("kar_odakli_strateji", "TAKTIK", "rotasyon", "NO-GO"):
        assert token in src
    nav = (root / "streamlit_app.py").read_text(encoding="utf-8")
    assert "app_pages/kar_stratejisi.py" in nav
