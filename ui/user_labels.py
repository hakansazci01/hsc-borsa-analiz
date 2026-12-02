# -*- coding: utf-8 -*-
"""KULLANICI ETİKETLERİ — Meta ::DEV53.

Arayüzde teknik dosya yolu GÖSTERİLMEZ; kullanıcıya Türkçe etiket verilir.
Teknik kanıt yalnızca denetim loglarında tutulur (bu eşleme audit() ile
sunulur). Salt metin dönüşümüdür — dosya/nav 등 hiçbir şey değiştirmez.
"""
from __future__ import annotations

import re
from typing import Any

LABELS: dict[str, str] = {
    "ui/fee_model.py": "Maliyet modeli",
    "ui/signal_quality.py": "Sinyal kalitesi analizi",
    "ui/execution_quality.py": "Gerçekleşme kalitesi",
    "ui/opportunity_cost.py": "Fırsat maliyeti analizi",
    "ui/meta_loop.py": "Meta karar döngüsü",
    "ui/meta_bridge.py": "Meta köprüsü",
    "ui/preregistration.py": "Ön kayıt denetimi",
    "ui/advanced_market.py": "Piyasa verisi doğrulama",
    "ui/financial_analytics.py": "Finansal analiz modülü",
    "reports/ADVERSE_SELECTION_ARASTIRMA.md": "Olumsuz seçim araştırması",
    "reports/META_OPENCODE_ORTAK_CALISMA_RAPORU.md": "Meta ortak çalışma raporu",
    "reports/META_ORTAK_DONGU_RAPORU.md": "Meta ortak döngü raporu",
    "reports/OTONOM_OZET.md": "Otonom özet raporu",
    "ui/order_gateway.py": "Emir kapısı",
    "ui/risk_brakes.py": "Risk frenleri",
    "risk_brakes.py": "Risk frenleri",
    "tests/test_live_guard.py": "Canlı işlem koruma testi",
    "tests/test_financial_analytics.py": "Finansal analiz testleri",
    "ui/mirror_sequence.py": "Cihaz ayna sırası",
    "ui/grid_research.py::research": "Grid araştırması",
    "tests/test_signal_quality.py": "Sinyal kalitesi testleri",
    "tests/test_opportunity_cost.py": "Fırsat maliyeti testleri",
    "streamlit_app.py": "Uygulama başlatıcı",
    "kar_merkezi.py": "Kâr Merkezi sayfası",
    "ui.autonomous_scheduler": "Otonom zamanlayıcı",
    "ui.autonomous": "Otonom izleme",
    "reports/META_ISBIRLIGI_PROTOKOLU.md": "Meta işbirliği protokolü",
    "META_TUR2_RECENTER.md": "Meta 2. tur yeniden deneme kanıtı",
    "META_TUR2_TEST_SONUCU.md": "Meta 2. tur test sonucu",
    "META_TUR3_H3_SONUCU.md": "Meta 3. tur hipotez sonucu",
    "META_TUR8_KONTROL.md": "Meta 8. tur kontrol raporu",
}

_GENERIC = (
    (re.compile(r"\bapp_pages/[a-z0-9_]+\.py\b"), "ilgili sayfa"),
    (re.compile(r"\btests/test_[a-z0-9_]+\.py\b"), "ilgili test"),
    (re.compile(r"\bui/[a-z0-9_]+\.py\b"), "iç bileşen"),
    (re.compile(r"\bui\.[a-z0-9_]+"), "ilgili bileşen"),
    (re.compile(r"\b[a-z0-9_]+\.py\b"), "ilgili dosya"),
)


def clean(text: Any) -> str:
    """Kullanıcıya gösterilecek metindeki teknik yolları etiketlerle değiştirir."""
    s = str(text)
    for key in sorted(LABELS, key=len, reverse=True):
        s = s.replace(key, LABELS[key])
    for pattern, label in _GENERIC:
        s = pattern.sub(label, s)
    return s


def audit() -> dict[str, Any]:
    """Teknik eşleme yalnızca denetim içindir; arayüze gösterilmez."""
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "mappings": dict(LABELS),
            "reason": ("teknik dosya adları denetimde saklanır, arayüzde "
                       "Türkçe etiketler gösterilir")}
