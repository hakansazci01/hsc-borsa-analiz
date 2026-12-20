"""F0.4 / F4.1 / F4.2 — hata görünürlüğü kabul testleri (tamamı ÇEVRİMDIŞI).

HARD RULES: gerçek emir YOK, ağ çağrısı YOK, secret YOK, canlı dosyaya yazma YOK.
`log_path` fixture'ı `ui.error_log.LOG_PATH` her testte tmp_path'e yönlendirir;
conftest zaten tüm ui.* patlarını sandbox'a çeker. Ek olarak yeni modüllerin
kaynak kodu AST ile taranır: ağ/emir çağrısı veya finansal değer yok.
"""

from __future__ import annotations

import ast
import importlib
import json
import time
from pathlib import Path
from typing import Any

import pytest

from ui import error_dashboard, error_log

ROOT = Path(__file__).resolve().parent.parent
NEW_MODULES = (
    "ui/error_log.py",
    "ui/error_dashboard.py",
    "app_pages/hata_panosu.py",
)
ALL_CATEGORIES = error_log.CATEGORIES
EXISTING_PAGES = (
    "bot_durumu", "otonom_durum", "akilli_panel", "ajans", "anlik", "terminal",
    "hesabim", "performans", "ayarlar", "tarayici", "bot", "canli", "risk",
    "laboratuvar", "denetim", "piyasa", "hisse", "portfoy",
)


@pytest.fixture
def log_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    path = tmp_path / "error_events.jsonl"
    monkeypatch.setattr(error_log, "LOG_PATH", path)
    return path


def _row(days_ago: float, event_type: str, reason_code: str, now: float | None = None) -> dict[str, Any]:
    return {
        "at": "2026-01-01T00:00:00+00:00",
        "ts": (now if now is not None else time.time()) - days_ago * 86400.0,
        "event_type": event_type,
        "reason_code": reason_code,
        "what": "ne oldu",
        "why": "neden oldu",
        "action": "ne yapıldı",
    }


def _write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


# ---------------------------------------------------------------- F4.2 üçlü
@pytest.mark.parametrize("bad", [
    {"what": "", "why": "neden", "action": "yapıldı"},
    {"what": "ne oldu", "why": "   ", "action": "yapıldı"},
    {"what": "ne oldu", "why": "neden", "action": None},
])
def test_triplet_fields_required(log_path: Path, bad: dict[str, Any]) -> None:
    """Üçlünün her alanı zorunlu; boşsa ValueError ve dosyaya yazılmaz."""
    with pytest.raises(ValueError):
        error_log.record_error("RET", "WHITELIST", **bad)
    assert not log_path.exists()


def test_record_error_appends_triplet_and_timestamp(log_path: Path) -> None:
    """Kayıt what/why/action + zaman + kod taşır; ikinci çağrı EKLER."""
    saved = error_log.record_error(
        "RET", "WHITELIST",
        "Gateway reddetti", "Sembol listede yok", "Emir gönderilmedi",
        source="gateway",
    )
    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    first = json.loads(lines[0])
    for key in ("at", "ts", "event_type", "reason_code", "what", "why", "action", "context"):
        assert key in first, key
    assert first["what"] == saved["what"] == "Gateway reddetti"
    assert first["why"] == saved["why"] == "Sembol listede yok"
    assert first["action"] == saved["action"] == "Emir gönderilmedi"
    assert first["reason_code"] == "WHITELIST"
    assert first["context"]["source"] == "gateway"

    error_log.record_error("HALT", "DAILY_LOSS", "Bot durdu", "Günlük zarar", "Yeni emir yok")
    assert len(log_path.read_text(encoding="utf-8").splitlines()) == 2


def test_record_error_sanitizes_secrets_and_financial_values(log_path: Path) -> None:
    """state_store.audit kuralları: secret/bakiye/K-Z/emir no/adet yazılmaz."""
    saved = error_log.record_error(
        "RET", "LIMIT",
        "Gateway 12500.75 TL bakiye ile reddetti api_key=abc12345",
        "net_pnl -250 TL; order_id 987654; qty 0.5 BTC",
        "Yeni emir gönderilmedi",
        api_key="supersecrettoken", balance=12500.75, pnl=-250,
        order_id="ORD-987654", qty=0.5, price=123.45,
        detail="sipariş order_id 987654 qty 0.5",
    )
    text = log_path.read_text(encoding="utf-8")
    assert "[REDACTED]" in text
    for token in ("12500.75", "abc12345", "987654", "0.5 BTC",
                  "supersecrettoken", "ORD-987654", "123.45"):
        assert token not in text, token
    for key in ("api_key", "balance", "pnl", "order_id", "qty", "price"):
        assert saved["context"][key] == "[REDACTED]", key
    # Üçlü alanlar da aynı maskeleyiciden geçer.
    assert "12500.75" not in saved["what"]
    assert "987654" not in saved["why"]


# ---------------------------------------------------------------- F0.4 sıfırlar
def test_summary_zero_counts_present_on_empty_log(log_path: Path) -> None:
    """Boş (ama sağlam) kayıt: available=True, altı kategorinin hepsi 0."""
    log_path.write_text("", encoding="utf-8")
    summary = error_log.summary()
    assert summary["available"] is True
    assert set(summary["counts"]) == set(ALL_CATEGORIES)
    assert all(value == 0 for value in summary["counts"].values())
    for window in summary["windows"].values():
        assert set(window["counts"]) == set(ALL_CATEGORIES)
        assert all(value == 0 for value in window["counts"].values())
        assert all(window["reasons"][name] == {} for name in ALL_CATEGORIES)
        assert window["total"] == 0


def test_summary_filters_24h_and_7d_windows(log_path: Path) -> None:
    """Eski olaylar 24h penceresinden, çok eskiler 7g penceresinden düşer."""
    now = time.time()
    _write_rows(log_path, [
        _row(0.02, "RET", "WHITELIST", now),
        _row(3.0, "RET", "LIMIT", now),
        _row(6.0, "HALT", "DAILY_LOSS", now),
        _row(9.0, "UNKNOWN", "TIMEOUT", now),
    ])
    summary = error_log.summary()
    short = summary["windows"]["24h"]
    long = summary["windows"]["7d"]
    assert short["counts"]["RET"] == 1
    assert short["counts"]["HALT"] == 0
    assert short["total"] == 1
    assert long["counts"]["RET"] == 2
    assert long["counts"]["HALT"] == 1
    assert long["counts"]["UNKNOWN"] == 0  # 9 gün önce → 7g dışı
    assert long["total"] == 3
    assert long["reasons"]["RET"] == {"LIMIT": 1, "WHITELIST": 1}
    # Özel saat penceresi de aynı veriyi kullanır.
    assert error_log.summary(hours=96)["counts"]["RET"] == 2


def test_summary_reason_breakdown_counts_by_code(log_path: Path) -> None:
    """Aynı koddan iki olay tek satırda toplanır."""
    now = time.time()
    _write_rows(log_path, [
        _row(0.1, "HTTP_429", "RATE_LIMIT", now),
        _row(0.2, "HTTP_429", "RATE_LIMIT", now),
        _row(0.3, "RECONCILIATION_MISMATCH", "POSITION_DRIFT", now),
        _row(0.4, "HTTP_5XX", "GATEWAY_502", now),
    ])
    counts = error_log.summary()["counts"]
    assert counts["HTTP_429"] == 2
    assert counts["RECONCILIATION_MISMATCH"] == 1
    assert counts["HTTP_5XX"] == 1
    assert counts["UNKNOWN"] == 0
    reasons = error_log.summary()["reasons"]
    assert reasons["HTTP_429"] == {"RATE_LIMIT": 2}
    assert reasons["RECONCILIATION_MISMATCH"] == {"POSITION_DRIFT": 1}
    assert reasons["HALT"] == {}


# ---------------------------------------------------------------- fail-closed
def test_summary_fail_closed_on_corrupt_log(log_path: Path) -> None:
    """Geçerli satır + bozuk satır → kısmi veri YOK, boş özet + uyarı."""
    valid = json.dumps(_row(0.01, "RET", "WHITELIST")) + "\n"
    log_path.write_text(valid + "{bozuk json\n", encoding="utf-8")
    summary = error_log.summary()
    assert summary["available"] is False
    assert "bozuk" in summary["warning"]
    assert all(value == 0 for value in summary["counts"].values())
    assert all(window["total"] == 0 for window in summary["windows"].values())


def test_summary_fail_closed_on_missing_log(log_path: Path) -> None:
    """Dosya yoksa 'hata yok' denmez; available=False ve sıfır sayılar."""
    assert not log_path.exists()
    summary = error_log.summary()
    assert summary["available"] is False
    assert summary["warning"]
    assert all(value == 0 for value in summary["counts"].values())
    assert all(window["total"] == 0 for window in summary["windows"].values())


# ---------------------------------------------------------------- sunum katmanı
def test_build_summary_delegates_to_error_log(log_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """build_summary aynı saf veriyi üretir; zaman sabitlenirse birebir eşit."""
    monkeypatch.setattr(error_log.time, "time", lambda: 1_000_000.0)
    built = error_dashboard.build_summary(hours=12, days=3)
    assert built == error_log.summary(hours=12, days=3)
    assert built["hours"] == 12 and built["days"] == 3


def test_to_markdown_contains_all_categories_and_zero_rows(log_path: Path) -> None:
    """Metin raporu altı kategoriyi ve TÜM sıfır satırlarını içerir."""
    log_path.write_text("", encoding="utf-8")
    markdown = error_dashboard.to_markdown(error_dashboard.build_summary())
    for name in ALL_CATEGORIES:
        assert name in markdown, name
    assert "0 da bir bilgidir" in markdown
    assert markdown.count("| 0 |") >= len(ALL_CATEGORIES) * 2  # 2 pencere


def test_to_markdown_shows_reason_breakdown_and_fail_closed(log_path: Path) -> None:
    """Neden kodları yazılır; okunamayan kayıt fail-closed olarak belirtilir."""
    _write_rows(log_path, [_row(0.1, "RET", "WHITELIST")])
    markdown = error_dashboard.to_markdown(error_dashboard.build_summary())
    assert "WHITELIST" in markdown
    assert "RET (gateway/hata)" in markdown

    log_path.write_text("bozuk\n", encoding="utf-8")
    broken = error_dashboard.to_markdown(error_dashboard.build_summary())
    assert "fail-closed" in broken
    assert "UYARI" in broken
    assert "'hata yok' anlamına GELMEZ" in broken  # yanlış güven verilmez


# ---------------------------------------------------------------- sayfa / kayıt
def test_hata_panosu_page_module_imports() -> None:
    """Sayfa modülü çevrimdışı hatasız import edilir ve render sunar."""
    assert importlib.util.find_spec("app_pages.hata_panosu") is not None
    module = importlib.import_module("app_pages.hata_panosu")
    assert callable(module.render)


def test_streamlit_app_registers_hata_panosu_and_keeps_all_pages() -> None:
    """Yeni sayfa listeye ekli; hiçbir mevcut sayfa kaldırılmadı."""
    text = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    assert '"app_pages/hata_panosu.py"' in text
    assert 'title=i18n.m("Hata Panosu")' in text or 'title="Hata Panosu"' in text
    for name in EXISTING_PAGES:
        assert f'"app_pages/{name}.py"' in text, name
    assert text.count("st.Page(") >= len(EXISTING_PAGES) + 1


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parts: list[str] = []
        current: ast.AST = node
        while isinstance(current, ast.Attribute):
            parts.append(current.attr)
            current = current.value
        if isinstance(current, ast.Name):
            parts.append(current.id)
        return ".".join(reversed(parts))
    return ""


def test_new_modules_have_no_network_or_order_calls() -> None:
    """Yeni modüller ağa çıkmaz, emir göndermez, finansal sabit taşımaz."""
    forbidden_imports = {
        "requests", "urllib", "socket", "websocket", "http", "httpx", "aiohttp",
    }
    forbidden_calls = {
        "urlopen", "create_connection", "WebSocket",
        "send_order", "place_order", "submit_order", "new_order",
    }
    forbidden_strings = (
        "open/v1/orders", "/api/v3/order", "api.binance.com", "api.binance.me",
        "BTCUSDT", "newClientOrderId",
    )
    for relative in NEW_MODULES:
        source = (ROOT / relative).read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden_imports, (relative, node.lineno)
            if isinstance(node, ast.ImportFrom):
                assert (node.module or "").split(".")[0] not in forbidden_imports, (relative, node.lineno)
            if isinstance(node, ast.Call):
                assert _dotted(node.func) not in {
                    "requests.get", "requests.post", "urllib.request.urlopen",
                    "socket.create_connection",
                }, (relative, node.lineno)
                leaf = (node.func.attr if isinstance(node.func, ast.Attribute)
                        else getattr(node.func, "id", ""))
                assert leaf not in forbidden_calls, (relative, node.lineno, leaf)
        for needle in forbidden_strings:
            assert needle.lower() not in source.lower(), (relative, needle)


def test_ensure_store_creates_empty_log_and_summary_available(
    log_path: Path,
) -> None:
    """Sağlıklı sistemde kayıt dosyası var olur; özet fail-closed yerine
    güvenilir-sıfır döner. Dosya yine silinirse fail-closed geri gelir."""
    assert not log_path.exists()
    assert error_log.summary()["available"] is False
    error_log.ensure_store()
    assert log_path.exists()
    summary = error_log.summary()
    assert summary["available"] is True
    assert summary["counts"]["RET"] == 0
    log_path.unlink()
    assert error_log.summary()["available"] is False
