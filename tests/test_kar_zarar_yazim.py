"""Kar/Zarar yazım tutarlılığı: panel, rapor, locale ve mobil etiketler."""
from __future__ import annotations

import json
import pathlib
import re

from ui import i18n

ROOT = pathlib.Path(__file__).resolve().parent.parent
BANNED = re.compile(
    r"(K/Z|Kâr/Zarar|KÂR\s*/\s*ZARAR|kâr/zarar|kar/zarar|kâr-zarar|"
    r"kar-zarar|KarZarar|Kâr Zarar|\bP/L\b|\bP&L\b)"
)


def _tara(yol: pathlib.Path) -> list[str]:
    return [f"{yol.relative_to(ROOT)}:{i}: {satir.strip()[:120]}"
            for i, satir in enumerate(yol.read_text(encoding="utf-8").splitlines(), 1)
            if BANNED.search(satir)]


def test_turkce_ve_ingilizce_kanonik_terim():
    assert i18n.cevir("para.kar", dil_="tr") == "Kar/Zarar"
    assert i18n.cevir("para.kar", dil_="en") == "Profit/Loss"
    gl = (ROOT / "locales" / "GLOSSARY.md").read_text(encoding="utf-8")
    assert "| Kar/Zarar | Profit/Loss |" in gl


def test_python_panel_ve_rapor_kaynaklarinda_yasak_varyant_yok():
    files = list((ROOT / "app_pages").glob("*.py"))
    files += list((ROOT / "ui").glob("*.py"))
    files += [ROOT / "streamlit_app.py"]
    hatalar = []
    for p in files:
        hatalar.extend(_tara(p))
    assert hatalar == [], hatalar


def test_kanonik_etiketler_mevcut():
    beklenen = {
        "app_pages/bot_durumu.py": "Açık Pozisyon Kar/Zarar",
        "app_pages/acil_denetim.py": "Acil Denetim ve Kar/Zarar Panosu",
        "app_pages/hesabim.py": "Açık Kar/Zarar",
        "ui/summary_report.py": "| Net Kar/Zarar |",
        "ui/health_report.py": "Bugün Kar/Zarar",
        "ui/telegram_feed.py": "Açık Kar/Zarar:",
        "ui/paper_report.py": "| Net Kar/Zarar |",
        "ui/pnl_tracker.py": "Net Kar/Zarar",
        "app/lib/main.dart": "Açık Kar/Zarar",
    }
    for rel, metin in beklenen.items():
        icerik = (ROOT / rel).read_text(encoding="utf-8")
        assert metin in icerik, f"{rel}: {metin!r} yok"


def test_locale_dosyalarinda_yasak_varyant_yok_ve_ingilizce_kanonik():
    for dil in ("en", "de", "ar"):
        p = ROOT / "locales" / f"{dil}.json"
        veri = json.loads(p.read_text(encoding="utf-8"))
        for k, v in veri.items():
            assert not BANNED.search(k), f"{dil} anahtar: {k!r}"
            assert not BANNED.search(str(v)), f"{dil} değer: {k!r} -> {v!r}"
        if dil == "en":
            for k, v in veri.items():
                if "Kar/Zarar" in k and k.startswith(("Açık ", "Net ")):
                    assert "Profit/Loss" in str(v), (k, v)


def test_flutter_mobil_etiketler_kanonik():
    tr = (ROOT / "app/lib/l10n/app_tr.arb").read_text(encoding="utf-8")
    en = (ROOT / "app/lib/l10n/app_en.arb").read_text(encoding="utf-8")
    assert '"paraKar": "Kar/Zarar"' in tr
    assert '"paraKar": "Profit/Loss"' in en
    tr_dart = (ROOT / "app/lib/l10n/app_localizations_tr.dart").read_text(encoding="utf-8")
    assert "String get paraKar => 'Kar/Zarar';" in tr_dart
    hatalar = []
    for rel in ("app/lib/main.dart", "app/lib/l10n/app_tr.arb",
                "app/lib/l10n/app_en.arb", "app/lib/l10n/app_de.arb",
                "app/lib/l10n/app_ar.arb", "app/lib/l10n/app_localizations.dart",
                "app/lib/l10n/app_localizations_tr.dart",
                "app/lib/l10n/app_localizations_en.dart"):
        p = ROOT / rel
        if p.exists():
            hatalar.extend(_tara(p))
    assert hatalar == [], hatalar
