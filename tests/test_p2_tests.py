"""BÖLÜM 10 — TEST GÜVENİLİRLİĞİ kabul testleri (tamamı ÇEVRİMDIŞI).

HARD RULES: gerçek emir YOK, ağ çağrısı YOK, secret YOK. Bu dosya yalnızca
statik tarama, mevcut fixture/kanıt ve deterministik yeniden üretim kullanır;
hiçbir canlı dosyaya yazmaz (conftest autouse fixture'ları zaten sandbox'tadır).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pandas as pd

from tests import conftest as test_conftest
from tests import synthetic_fixture

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
GOLDEN = TESTS / "golden" / "THYAO_golden.csv"
CI = ROOT / ".github" / "workflows" / "ci.yml"


# --------------------------------------------------------------------------
# Ağ çağrısı tarayıcısı (AST) — yalnızca gerçek, taklit edilmemiş çağrıları bulur.
# --------------------------------------------------------------------------
_NETWORK_DOTTED = {
    "urllib.request.urlopen", "websocket.create_connection",
    "requests.get", "requests.post", "requests.request",
    "socket.create_connection",
}
_NETWORK_LEAVES = {"urlopen", "WebSocket", "create_connection"}
_FAKE_PREFIXES = ("fake", "stub", "mock", "no_network", "boom")


def _dotted(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parts: list[str] = []
        cur: ast.AST = node
        while isinstance(cur, ast.Attribute):
            parts.append(cur.attr)
            cur = cur.value
        if isinstance(cur, ast.Name):
            parts.append(cur.id)
        return ".".join(reversed(parts))
    return ""


def _network_violations(source: str) -> list[tuple[str, int]]:
    """Kaynak koddaki gerçek ağ çağrılarını (satır no ile) döndürür.

    Yerel olarak tanımlı taklitler (``fake_urlopen`` vb.), ``monkeypatch.setattr``
    ile değiştirilen hedefler ve bilinen offline fake adları MUAFTIR.
    """
    tree = ast.parse(source)
    local_defs = {
        node.name for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    patched: set[str] = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr == "setattr" and len(node.args) >= 2
                and isinstance(node.args[1], ast.Constant)
                and isinstance(node.args[1].value, str)):
            patched.add(node.args[1].value)

    bad: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        dotted = _dotted(node.func)
        leaf = (node.func.attr if isinstance(node.func, ast.Attribute)
                else getattr(node.func, "id", ""))
        if dotted not in _NETWORK_DOTTED and leaf not in _NETWORK_LEAVES:
            continue
        if leaf in local_defs or dotted in local_defs:
            continue
        if leaf.startswith(_FAKE_PREFIXES):
            continue
        if leaf in patched or dotted in patched:
            continue
        bad.append((dotted or leaf, node.lineno))
    return bad


def test_no_real_network_calls_in_test_files() -> None:
    """Hiçbir test dosyasında taklit edilmemiş urlopen/WS çağrısı olmasın."""
    files = sorted(TESTS.glob("test_*.py"))
    assert len(files) >= 10, "test dosyaları bulunamadı — tarama boşa çıkmaz mı?"
    bad: list[str] = []
    for path in files:
        for target, lineno in _network_violations(path.read_text(encoding="utf-8")):
            bad.append(f"{path.name}:{lineno}: {target}")
    assert not bad, "taklit edilmemiş ağ çağrısı: " + ", ".join(bad)

    # Taramanın gerçekten canlı olduğunu kanıtla: bilinen offline taklitler var.
    mocked = [
        p.name for p in files
        if 'setattr(urllib.request, "urlopen"' in p.read_text(encoding="utf-8")
    ]
    assert len(mocked) >= 3, f"beklenen urlopen taklitleri eksik: {mocked}"


def test_network_scanner_flags_real_calls_and_allows_offline_fakes() -> None:
    """Tarayıcının kendisi: gerçek çağrıyı yakalar, fakes'e izin verir."""
    real = (
        "import urllib.request\n"
        "def go():\n"
        "    with urllib.request.urlopen('https://example.test/x', timeout=5) as r:\n"
        "        return r.read()\n"
    )
    assert _network_violations(real), "gerçek urlopen tespit edilemedi"
    assert _network_violations("WebSocket('wss://example.test')\n"), "WS kaçtı"

    offline = (
        "class WebSocket:  # offline fake\n"
        "    def __init__(self, url): pass\n"
        "def fake_urlopen(url, timeout=None):\n"
        "    return b'[]'\n"
        "def go(monkeypatch):\n"
        "    monkeypatch.setattr(urllib.request, 'urlopen', fake_urlopen)\n"
        "    assert fake_urlopen('https://example.test') == b'[]'\n"
        "    return WebSocket('wss://example.test')\n"
    )
    assert _network_violations(offline) == [], "offline fake yanlışlıkla reddedildi"


# --------------------------------------------------------------------------
# İZOLASYON KANITI
# --------------------------------------------------------------------------
def test_sandbox_proof_reports_positive_count() -> None:
    """Conftest'ın POZİTİF sandbox kanıtı bu testte gerçekten dolu olmalı."""
    proof = test_conftest._SANDBOX_PROOF
    assert proof["checks"] > 0, "yönlendirilen Path alanı sayısı sıfır — kanıt yok"
    assert proof["values"], "hiçbir yol kaydedilmedi"
    assert not proof["failures"], f"sandbox dışı alanlar: {proof['failures'][:3]}"
    assert len(proof["modules"]) >= 5, "çok az modül doğrulandı"
    assert len(proof["attrs"]) >= 10, "çok az alan doğrulandı"


def test_key_live_paths_are_sandboxed_during_tests(tmp_path) -> None:
    """Kritik canlı yollar bir test sırasında tmp içine çözümlenmeli."""
    import importlib

    live_users = (ROOT / "users").resolve()
    for mod_name, attr, expected_name in test_conftest.KEY_LIVE_PATH_PROBES:
        value = getattr(importlib.import_module(mod_name), attr)
        resolved = Path(value).resolve()
        assert resolved.is_relative_to(tmp_path.resolve()), \
            f"{mod_name}.{attr} sandbox dışında: {resolved}"
        assert not resolved.is_relative_to(live_users), \
            f"{mod_name}.{attr} hâlâ canlı users/ altında: {resolved}"
        if expected_name:
            assert resolved.name == expected_name, \
                f"{mod_name}.{attr} beklenen dosya adı değil: {resolved.name}"

    from ui import auth

    assert Path(auth.USERS_DIR).resolve().is_relative_to(tmp_path.resolve())


def test_offline_fakes_applied_in_both_runners() -> None:
    """pytest ve bağımsız runner aynı ağ taklitlerini/izolasyonu kullanır."""
    conftest_src = (TESTS / "conftest.py").read_text(encoding="utf-8")
    runner_src = (TESTS / "run_all.py").read_text(encoding="utf-8")
    for label, src in (("conftest", conftest_src), ("run_all", runner_src)):
        assert "apply_offline_patches" in src, f"{label}: ağ taklitleri uygulanmıyor"
        assert '"ui.kill_switch"' in src, f"{label}: KILL_SWITCH izole edilmemiş"
        assert "tr_phrase_armed.json" in src, f"{label}: phrase yolu izole edilmemiş"

    from tests import offline_fakes

    assert callable(offline_fakes.apply_offline_patches)
    assert offline_fakes.clean_read("not-used", None)[0] is True  # ağa çıkmaz


# --------------------------------------------------------------------------
# P0/P1 KAPSAMA HARİTASI
# --------------------------------------------------------------------------
def _test_names(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and n.name.startswith("test_")]


def test_p0_items_have_tests() -> None:
    """P0 maddelerinin her biri test_p0_musthave.py'de en az bir teste sahip."""
    path = TESTS / "test_p0_musthave.py"
    assert path.exists(), "P0 kabul test dosyası yok"
    names = _test_names(path)
    assert names
    for item in range(1, 6):
        assert any(f"p0_{item}" in name for name in names), \
            f"P0-{item} için test yok (test_p0_musthave.py)"


def test_p1_items_have_tests() -> None:
    """P1 maddelerinin her biri ilgili P1 dosyasında en az bir teste sahip."""
    mapping = {
        "test_p1_risk.py": (
            "day_open_balance_does_not_rise_intraday",
            "new_day_resets_day_peak_balance",
            "unreadable_or_zero_limit_fails_closed",
            "daily_loss_breach_calls_kill_switch_halt",
            "full_history_used_no_50_truncation",
            "crash_detected_with_no_data_is_blocked",
            "net_pnl_used_gross_winner_not_counted",
            "klines_uses_binance_tr_bot_constant",
        ),
        "test_p1_privacy.py": (
            "disabled_channel_no_send_on_both_ui_paths",
            "notification_text_has_no_financial_keywords",
            "privacy_status_flags_from_config",
            "no_secret_values_in_module_logs",
        ),
        "test_p1_data.py": (
            "no_global_binance_market_url",
            "data_freshness_blocks_missing_and_stale",
            "429_halts_and_never_retries",
            "1021_without_clock_sync_blocks",
            "feeds_expose_is_fresh_and_report_stale",
        ),
    }
    for filename, tokens in mapping.items():
        path = TESTS / filename
        assert path.exists(), f"P1 kabul test dosyası yok: {filename}"
        names = _test_names(path)
        assert names, f"{filename}: hiç test yok"
        for token in tokens:
            assert any(token in name for name in names), \
                f"{filename}: '{token}' için test yok"


# --------------------------------------------------------------------------
# GOLDEN FİXTURE — GERÇEK İŞLEM TİPLERİ + DETERMİNİZM
# --------------------------------------------------------------------------
def test_golden_fixture_regenerates_deterministically_and_emits_all_trades(tmp_path) -> None:
    """CSV birebir yeniden üretilir ve gerçek backtest TÜM yolları üretir."""
    from borsa_bot.backtest import run_backtest
    from borsa_bot.config import Config
    from borsa_bot.indicators import add_cross_flags, compute_indicators

    out = tmp_path / "THYAO_golden.csv"
    regenerated = synthetic_fixture.write_golden(out)
    # Windows'ta CRLF, Linux'ta LF — byte karşılaştırması platforma göre değişir.
    # İçerik eşitliği için satır bazlı karşılaştır:
    out_lines = out.read_text(encoding="utf-8").splitlines()
    golden_lines = GOLDEN.read_text(encoding="utf-8").splitlines()
    assert out_lines == golden_lines, "golden deterministik değil"

    frame = pd.read_csv(GOLDEN, index_col=0, parse_dates=True)
    pd.testing.assert_frame_equal(frame, regenerated)
    assert len(frame) >= 220
    assert int((frame.index.day_of_week >= 5).sum()) == 0  # hafta sonu YOK

    c = Config()
    enriched = add_cross_flags(compute_indicators(frame, c.indicators))
    assert pd.notna(enriched["SMA_200"].iloc[-1])
    cfg = {
        "backtest": c.backtest, "risk": c.risk,
        "signal_thresholds": c.signal_thresholds,
        "signal_weights": c.signal_weights, "guards": None,
    }
    trades = run_backtest(enriched, cfg)["trades"]
    kinds = {t["type"] for t in trades}
    reasons = {t.get("reason") for t in trades if t["type"] == "EXIT"}
    assert "ENTRY" in kinds, "AL yolu yok"                       # AL
    assert "Sinyal" in reasons, "SAT yolu yok"                   # SAT
    assert "Stop-Loss" in reasons, "stop yolu yok"               # stop
    assert "Take-Profit" in reasons, "TP yolu yok"               # take-profit
    assert "Son Gün" in reasons, "zorunlu kapanış yolu yok"      # forced close


# --------------------------------------------------------------------------
# CI KONTROLLERİ (statik, çevrimdışı)
# --------------------------------------------------------------------------
def test_ci_has_critical_pages_import_resolution_and_full_secret_scan() -> None:
    """CI kırılgan sayfa sayısı kullanmaz; kritik sayfaları ve taramayı içerir."""
    src = CI.read_text(encoding="utf-8")
    for page in ("bot_durumu", "otonom_durum"):
        assert page in src, f"CI kritik sayfayı atlıyor: {page}"
    assert "len(pages) !=" not in src, "CI kırılgan sayfa sayısına sabitlenmiş"
    assert "critical = {'bot_durumu', 'otonom_durum'}" in src, \
        "CI kritik sayfa kümesini açıkça tanımlamıyor"
    assert "importlib.util" in src, "i\xc3\xa7e aktarma \xc3\xa7\xc3\xb6z\xc3\xbcmlemesi yok"
    assert "compileall" in src, "derleme kontrolü kaldırılmış"
    assert "grep -r" in src and "git grep" not in src, \
        "gizli anahtar taraması yalnızca izlenen dosyaları tarıyor"
    assert "pytest tests/ -q" in src, "tüm pytest suite CIıda çalışmıyor"
    assert "run_all.py" in src, "bağımsız runner CI'da çalışmıyor"
