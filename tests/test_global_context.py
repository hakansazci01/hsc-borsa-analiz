"""Dünya İzleme bağlam katmanı — çevrimdışı, emir içermeyen kabul testleri.

Hiçbir test ağa çıkmaz; emir kapısı/broker import edilmez; gizli anahtar okunmaz.
Kaynak yardımcılar monkeypatch ile taklit edilir; ``conftest`` zaten dış I/O'yu
kapatır, burada ek olarak davranış sözleşmesi doğrulanır.
"""

from __future__ import annotations

import ast
import copy
import importlib
import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import pytest

ROOT = Path(__file__).resolve().parent.parent
NEW_MODULES = (
    ROOT / "ui" / "global_context.py",
    ROOT / "app_pages" / "dunya_izleme.py",
)
GLOBAL_BINANCE_MARKERS = (
    "api.binance.com", "api.binance.me", "www.binance.com",
    "binance.com/api", "binance.com/fapi", "data-api.binance",
)
NETWORK_MARKERS = ("urllib", "urlopen", "requests.", "websocket", "socket.", "http.client")
ORDER_MODULES = (
    "order_gateway", "order_gate", "broker", "binance_tr_bot",
    "live_bot", "trade_engine", "order_ticket", "paper",
)
SECRET_TOKENS = (
    "api_key", "apikey", "api_secret", "apisecret", "private_key",
    "client_secret", "os.environ", "getenv", "secret", "password",
)


def _patch_sources(
    monkeypatch: pytest.MonkeyPatch,
    events: list[dict[str, Any]] | None = None,
    market: list[dict[str, Any]] | None = None,
    *,
    fail_events: bool = False,
    fail_market: bool = False,
) -> dict[str, int]:
    """Yerel, salt-okunur kaynakları deterministik taklitlerle değiştirir."""
    from ui import economic_calendar, market_ticker

    calls = {"events": 0, "market": 0}

    def fake_events() -> list[dict[str, Any]]:
        calls["events"] += 1
        if fail_events:
            raise RuntimeError("offline: takvim alınamadı")
        return list(events or [])

    def fake_market() -> list[dict[str, Any]]:
        calls["market"] += 1
        if fail_market:
            raise RuntimeError("offline: piyasa alınamadı")
        return list(market or [])

    monkeypatch.setattr(economic_calendar, "today_events", fake_events)
    monkeypatch.setattr(market_ticker, "market_snapshot", fake_market)
    return calls


# ---------------------------------------------------------------- 1) SÖZLEŞME
def test_context_is_never_an_order_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bağlam verisiyle bile order_source False, relevance 'bağlam only'."""
    from ui.global_context import context

    _patch_sources(
        monkeypatch,
        [{"Time": "10:00", "Importance": "high", "Event": "CPI"}],
        [{"name": "USD/TRY", "value": 40.0, "change": 0.0, "source": "borsapy", "unit": ""}],
    )
    ctx = context()

    assert ctx["order_source"] is False
    assert ctx["trading_relevance"] == "bağlam only"
    # Emir tarafına ait anahtarlar hiç görünmez.
    forbidden_keys = {"order", "orders", "place_order", "send_order", "side", "qty", "quantity", "symbol"}
    assert not (set(ctx) & forbidden_keys)


def test_trading_relevance_and_single_rule_are_explicit(monkeypatch: pytest.MonkeyPatch) -> None:
    """TR tek kuralı ve bağlam-only niteliği açıkça beyan edilir."""
    from ui.global_context import context

    _patch_sources(monkeypatch)
    ctx = context()
    assert ctx["trading_relevance"] == "bağlam only"
    assert "Binance TR" in ctx["execution_rule"]
    assert "tek kural" in ctx["execution_rule"]


# ---------------------------------------------------------------- 2) KAYNAK / AĞ
def test_no_global_binance_url_or_network_client_in_new_modules() -> None:
    """Yeni modüllerde global Binance URL'si veya kendi ağ istemcisi yok."""
    for path in NEW_MODULES:
        text = path.read_text(encoding="utf-8")
        low = text.lower()
        hits = [marker for marker in GLOBAL_BINANCE_MARKERS if marker in low]
        assert not hits, f"{path.name}: global Binance URL -> {hits}"
        network = [marker for marker in NETWORK_MARKERS if marker in low]
        assert not network, f"{path.name}: kendi ağ çağrısı -> {network}"


def test_context_uses_only_readonly_local_helpers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Yalnızca iki yerel salt-okunur yardımcı çağrılır; ek ağ yok."""
    from ui.global_context import SOURCES, context

    calls = _patch_sources(monkeypatch, [{"Importance": "high", "Event": "CPI"}], [])
    ctx = context()
    context()

    assert calls == {"events": 2, "market": 2}
    assert list(ctx["sources"]) == list(SOURCES)
    assert "ui.economic_calendar.today_events" in ctx["sources"]
    assert "ui.market_ticker.market_snapshot" in ctx["sources"]


# ---------------------------------------------------------------- 3) FAIL-CLOSED
def test_context_is_honest_when_sources_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    """Kaynaklar hata verirse available=False, boş listeler, uydurma yok."""
    from ui.global_context import context

    _patch_sources(monkeypatch, fail_events=True, fail_market=True)
    ctx = context()

    assert ctx["available"] is False
    assert ctx["macro_events"] == [] and ctx["events"] == []
    assert ctx["market_snapshot"] == []
    assert ctx["data_age"] is None
    assert ctx["order_source"] is False
    assert ctx["limitations"]  # sınırlamalar yine de görünür


def test_context_is_honest_when_sources_are_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    """Veri yoksa da aynı dürüst boş yapı döner."""
    from ui.global_context import context

    _patch_sources(monkeypatch, [], [])
    ctx = context()

    assert ctx["available"] is False
    assert ctx["macro_events"] == []
    assert ctx["market_snapshot"] == []
    assert ctx["data_age"] is None


# ---------------------------------------------------------------- 4) VERİ AKIŞI
def test_high_and_mid_macro_events_pass_through_low_dropped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Yüksek/orta önem olayları geçer, düşük önem süzülür."""
    from ui.global_context import context

    high = {"Time": "10:00", "Country": "TÜRKİYE", "Importance": "high", "Event": "CPI"}
    mid = {"Time": "11:00", "Country": "ABD", "Importance": "mid", "Event": "Fed"}
    low = {"Time": "12:00", "Country": "ABD", "Importance": "low", "Event": "gürültü"}
    _patch_sources(monkeypatch, [high, mid, low], [])

    ctx = context()
    assert ctx["available"] is True
    assert ctx["macro_events"] == [high, mid]
    assert low not in ctx["macro_events"]
    assert ctx["events"] == ctx["macro_events"]


def test_context_does_not_mutate_source_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    """Salt okunur: kaynak satırları kopyalanır, dönen liste izole edilir."""
    from ui.global_context import context

    events = [{"Importance": "high", "Event": "CPI"}]
    market = [{"name": "USD/TRY", "value": 40.0}]
    events_before, market_before = copy.deepcopy(events), copy.deepcopy(market)
    _patch_sources(monkeypatch, events, market)

    ctx = context()
    ctx["macro_events"][0]["Event"] = "DEĞİŞTİRİLDİ"
    ctx["market_snapshot"][0]["value"] = 0.0

    assert events == events_before
    assert market == market_before


# ---------------------------------------------------------------- 5) SIRINLAMALAR
def test_limitations_present_even_when_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """15 dk gecikme + global fiyat emir kaynağı olamaz uyarıları daima var."""
    from ui.global_context import context

    _patch_sources(monkeypatch, fail_events=True, fail_market=True)
    limitations = context()["limitations"]

    assert isinstance(limitations, list) and len(limitations) >= 2
    joined = " ".join(limitations).lower()
    assert ("15 dk" in joined) or ("15 dakika" in joined)
    assert "emir kaynağı" in joined
    assert "global" in joined
    assert "binance tr" in joined


# ---------------------------------------------------------------- 6) SAYFA / İMPORT
def test_no_order_gateway_import_in_new_modules() -> None:
    """Yeni modüller order/broker kapısını modül düzeyinde de içeri aktarmaz."""
    for path in NEW_MODULES:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)

        bad = sorted(
            name for name in imported
            if any(token in name for token in ORDER_MODULES)
        )
        assert not bad, f"{path.name}: emir kapısı import edildi -> {bad}"
        assert imported <= {
            "__future__", "typing", "streamlit",
            "ui.global_context", "ui.economic_calendar", "ui.market_ticker",
            "ui.windows_safety",  # ::DEV64 ortak güvenlik şeridi
            "ui.i18n",  # G22 ortak çeviri katmanı
        }, f"{path.name}: beklenmeyen import -> {sorted(imported)}"


def test_page_module_imports_offline_and_exposes_render(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sayfa modülü çevrimdışı hatasız import edilir, render çağrılabilir."""
    _patch_sources(monkeypatch)  # import anındaki render() ağa çıkmasın
    module = importlib.import_module("app_pages.dunya_izleme")
    assert callable(module.render)
    source = NEW_MODULES[1].read_text(encoding="utf-8")
    assert "Dünya İzleme (salt okunur)" in source
    assert "render()" in source  # modül düzeyinde çağrı


def test_page_render_survives_unavailable_data(monkeypatch: pytest.MonkeyPatch) -> None:
    """Veri yokken de sayfa uyarı verir, patlamaz; emir uyarıları görünür."""
    _patch_sources(monkeypatch, fail_events=True, fail_market=True)
    module = importlib.import_module("app_pages.dunya_izleme")
    module.render()  # bare-mode Streamlit: istisna yok

    source = NEW_MODULES[1].read_text(encoding="utf-8").lower()
    assert "emir" in source
    assert "binance tr" in source
    assert "tek kural" in source
    assert "asla emir" in source


def test_no_secret_values_in_new_modules() -> None:
    """Yeni modüllerde gizli anahtar/değer veya ortam sırrı okuması yok."""
    for path in NEW_MODULES:
        text = path.read_text(encoding="utf-8")
        low = text.lower()
        found = [token for token in SECRET_TOKENS if token in low]
        assert not found, f"{path.name}: gizli/secret izi -> {found}"
        assert not re.search(r"[A-Fa-f0-9]{40,}", text), f"{path.name}: uzun hex literal"
        assert not re.search(r"sk-[A-Za-z0-9]{16,}", text), f"{path.name}: token literal"
