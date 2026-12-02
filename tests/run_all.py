"""pytest olmadan da çalışan bağımsız test koşucusu."""

from __future__ import annotations

import importlib
import inspect
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests import (  # noqa: E402
    test_bot_features, test_contracts, test_golden, test_invariants, test_live_guard,
)
from tests import offline_fakes  # noqa: E402


MODULES = (test_contracts, test_golden, test_invariants, test_bot_features, test_live_guard)
USERS = ROOT / "users"
READ_THROUGH_FILES = (
    "tr_scalper_state.json", "tr_daily_state.json", "safety_guards.json",
    "whale_guard_state.json", "risk_brakes_state.json", "tr_phrase_armed.json",
)


class _Monkeypatch:
    """pytest monkeypatch'inin setattr(parçası) — geri alma ile."""

    def __init__(self) -> None:
        self._undo: list[tuple[object, str, object]] = []

    def setattr(self, target: object, name: str, value: object) -> None:
        old = getattr(target, name, None)
        self._undo.append((target, name, old))
        setattr(target, name, value)

    def undo(self) -> None:
        for target, name, value in reversed(self._undo):
            setattr(target, name, value)
        self._undo.clear()


def _call(fn):
    """pytest fixture'larını (tmp_path, monkeypatch) bağımsız runner'da da sağla.

    Her test kendi sandbox'ı + offline taklitleri ile başlar; test bitince
    TÜM setattr'lar (izolasyon, ağ taklitleri ve testin kendi patch'leri)
    geri alınır. Sızdıran monkeypatch yok.
    """
    patch = _Monkeypatch()
    sandbox = Path(tempfile.mkdtemp(prefix="hsc_runall_"))
    try:
        _isolate_live_state(patch, sandbox)
        offline_fakes.apply_offline_patches(patch.setattr)
        params = inspect.signature(fn).parameters
        kwargs = {}
        if "tmp_path" in params:
            kwargs["tmp_path"] = Path(tempfile.mkdtemp(prefix="hsc_test_"))
        if "monkeypatch" in params:
            kwargs["monkeypatch"] = patch
        return fn(**kwargs)
    finally:
        patch.undo()


def _isolate_live_state(patch: _Monkeypatch, sandbox: Path) -> None:
    """Canlı users/ state dosyalarını asla değiştirme — tüm modülleri sandbox'a yönlendir."""
    for n in ("trades.csv", "tr_daily_state.json", "config.yaml"):
        f = sandbox / n
        if not f.exists():
            f.write_text("tarih,sembol\n" if n.endswith(".csv") else "{}", encoding="utf-8")
    for name in READ_THROUGH_FILES:
        src, dst = USERS / name, sandbox / name
        if src.exists() and not dst.exists():
            try:
                shutil.copy2(src, dst)
            except OSError:
                pass

    # auth tabanlı kullanıcı dosyaları
    auth = importlib.import_module("ui.auth")
    patch.setattr(auth, "USERS_DIR", sandbox)
    patch.setattr(auth, "ACCOUNTS_FILE", sandbox / "accounts.json")

    targets = {
        "ui.tr_scalper": ["STATE", "STOP_FILE", "PHRASE_FILE", "TRADES_CSV",
                          "MOTOR_HEARTBEAT"],
        "ui.safety_guards": ["STATE"], "ui.order_guard": ["STATE"],
        "ui.kill_switch": ["FILE", "HALT_FILE", "LOG"],
        "ui.risk_brakes": ["STATE"], "ui.strategy_mode": ["STATE", "CFG"],
        "ui.ws_feed": ["STATE"], "ui.engine": ["STATE"], "ui.crash_bid": ["STATE"],
        "ui.tiered_brakes": ["STATE"], "ui.tp_proof": ["STATE"],
        "ui.live_feed": ["STATE"], "ui.autonomous": ["STATE", "LOCK", "LOG", "HEARTBEAT"],
        "ui.health_report": ["STATE", "REPORT_FILE", "RESTART_LOG"],
        "ui.monthly_backtest": ["STATE", "RESULT_FILE"],
        "ui.performance_export": ["STATE", "CSV_FILE"],
        "ui.paper": ["STATE", "TRADES_CSV"],
        "ui.disaster_recovery": ["STATE", "BACKUPS", "RECOVERY", "SOURCES"],
        "ui.autonomous_ops": ["DAILY_REPORT", "LOG", "HEALTH", "BACKUPS"],
        "ui.manual_log": ["CSV_FILE", "SNAPSHOT"],
        "ui.params": ["PARAMS_FILE", "HISTORY_FILE"],
        "ui.auto_optimize": ["HISTORY_FILE"],
        "ui.tr_runner": ["LOG", "RUN_FLAG", "LOCK"],
        "ui.tr_monitor": ["SNAPSHOTS"], "ui.tr_journal": ["JOURNAL"],
        "ui.watchdog_runner": ["LOCK"], "ui.motor_guard": ["STATE"],
        "ui.fast_maker": ["STATE"], "ui.amm": ["STATE"],
        "ui.net_profit_engine": ["STATE"], "ui.core": ["SETTINGS_PATH"],
        "ui.summary_report": ["REPORT"], "ui.bist_universe": ["CACHE_PATH"],
        "ui.trade_stats": ["CSV"], "ui.check_gate": [],
    }
    for name, attrs in targets.items():
        try:
            mod = importlib.import_module(name)
        except Exception:
            continue
        for attr in attrs:
            if not hasattr(mod, attr):
                continue
            if name == "ui.disaster_recovery" and attr == "SOURCES":
                patch.setattr(mod, attr, [sandbox / "trades.csv",
                                          sandbox / "tr_daily_state.json",
                                          sandbox / "config.yaml"])
            elif name == "ui.disaster_recovery" and attr == "BACKUPS":
                patch.setattr(mod, attr, sandbox / "backups")
            elif attr in ("TRADES_CSV", "CSV") and name in (
                    "ui.tr_scalper", "ui.paper", "ui.trade_stats"):
                patch.setattr(mod, attr, sandbox / "trades.csv")
            elif attr == "CFG" and name == "ui.strategy_mode":
                patch.setattr(mod, attr, sandbox / "config.yaml")
            elif name == "ui.tr_scalper" and attr == "PHRASE_FILE":
                patch.setattr(mod, attr, sandbox / "tr_phrase_armed.json")
            elif name == "ui.kill_switch" and attr == "FILE":
                patch.setattr(mod, attr, sandbox / "KILL_SWITCH")
            else:
                patch.setattr(mod, attr, sandbox / f"{name.split('.')[-1]}_{attr}")

    string_files = {
        "ui.order_gate": ["EDGE_FILE"],
        "ui.price_alerts": ["FILE"],
        "ui.binance_tr_bot": ["ARM_FILE"],
        "ui.live_guard": ["ORDERS_FILE"],
        "ui.audit_log": ["AUDIT_FILE"],
        "ui.performance": ["PERFORMANCE_FILE"],
        "ui.disclosure": ["MARKER"],
        "ui.secret_policy": ["POLICY_FILE"],
        "ui.source_attestation": ["ATTESTATION_FILE"],
    }
    for name, attrs in string_files.items():
        try:
            mod = importlib.import_module(name)
        except Exception:
            continue
        for attr in attrs:
            if hasattr(mod, attr):
                patch.setattr(mod, attr, str(sandbox / f"{name.split('.')[-1]}_{attr}"))

    # Kalan output-yolu benzeri Path alanları (ROOT/kaynak yolları hariç)
    keep = {"ROOT", "CONFIG_PATH", "CONFIG_FILE", "SECRETS_PATH", "SECRETS_FILE",
            "BASE", "KLINES_BASE", "WS_BASE", "TRADES_CSV"}
    already_patched = {(getattr(m, "__name__", ""), a) for m, a, _ in patch._undo}
    for name, mod in list(sys.modules.items()):
        if not name.startswith("ui."):
            continue
        for attr in list(vars(mod)):
            if attr in keep or (name, attr) in already_patched:
                continue
            if not (attr.endswith(("_FILE", "_CSV", "_LOG", "_STATE", "_PATH", "_JSONL"))
                    or attr in {"STATE", "LOG", "CSV", "REPORT_FILE", "REPORT",
                                "BACKUPS", "RECOVERY", "SOURCES", "DAILY_REPORT",
                                "SNAPSHOTS", "JOURNAL", "HEARTBEAT", "LOCK",
                                "RESTART_LOG", "HISTORY_FILE"}):
                continue
            if isinstance(getattr(mod, attr), Path):
                patch.setattr(mod, attr, sandbox / f"{name.split('.')[-1]}_{attr}")

    try:
        cg = importlib.import_module("ui.check_gate")
        patch.setattr(cg, "save", lambda *a, **k: None)
    except Exception:
        pass


def main() -> int:
    total = failed = 0
    for module in MODULES:
        for name in sorted(dir(module)):
            if not name.startswith("test_"):
                continue
            fn = getattr(module, name)
            if not callable(fn):
                continue
            total += 1
            try:
                _call(fn)
                print(f"OK   {module.__name__}.{name}")
            except Exception as exc:
                failed += 1
                print(f"FAIL {module.__name__}.{name}: {type(exc).__name__}: {exc}")
    print(f"\n{total - failed}/{total} test geçti")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
