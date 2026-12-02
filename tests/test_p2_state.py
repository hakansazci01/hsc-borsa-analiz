"""MUST-HAVE Bölüm 11 — state, log ve audit (tamamen çevrimdışı).

HARD RULES: emir YOK, ağ/trade çağrısı YOK, secret/finansal değer log'a YOK.
Tüm yazımlar conftest sandbox'ındadır; canlı users/ dosyalarına dokunulmaz.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from ui import auth, strategy_mode
from ui import state_store as ss

ROOT = Path(__file__).resolve().parent.parent


def _users(tmp_path: Path, monkeypatch) -> Path:
    """Merkezi state/log yazımlarını bu testin geçici dizinine bağla."""
    users = tmp_path / "users"
    users.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(auth, "USERS_DIR", users)
    return users


# --------------------------------------------------------------- 1) atomik yazım
def test_atomic_write_json_writes_valid_json_and_cleans_temp(tmp_path) -> None:
    p = tmp_path / "state.json"
    assert ss.atomic_write_json(p, {"a": 1, "name": "Türkçe ✓"}) == p
    assert ss.read_json(p) == {"a": 1, "name": "Türkçe ✓"}
    assert ss.read_json(tmp_path / "missing.json", default={"fallback": True}) == {"fallback": True}

    ss.atomic_write_json(p, {"a": 2})
    assert ss.read_json(p) == {"a": 2}
    assert sorted(x.name for x in tmp_path.glob("*.tmp")) == []
    assert sorted(x.name for x in tmp_path.glob(".*.tmp")) == []

    p.write_text("{bozuk", encoding="utf-8")
    assert ss.read_json(p, default={}) == {}


# ------------------------------------------------- 2) eşzamanlı atomik yazım
def test_atomic_write_json_under_concurrency_is_never_partial(tmp_path) -> None:
    p = tmp_path / "race.json"
    ss.atomic_write_json(p, {"writer": -1, "blob": "x" * 800})

    failures: list[str] = []
    barrier = threading.Barrier(8)

    def writer(index: int) -> None:
        try:
            barrier.wait()
            for n in range(12):
                ss.atomic_write_json(p, {"writer": index, "blob": "y" * (400 + n)})
        except Exception as exc:  # pragma: no cover - hata raporu testte görünür
            failures.append(f"{type(exc).__name__}: {exc}")

    threads = [threading.Thread(target=writer, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
        assert not t.is_alive(), "yazıcı thread timeout"

    assert failures == [], failures
    final = ss.read_json(p)
    # Son dosya TEK bir yazıcının bütün payload'ıdır; karışık/yarım olamaz.
    assert isinstance(final, dict) and set(final) == {"writer", "blob"}
    assert 0 <= final["writer"] < 8
    assert 400 <= len(final["blob"]) <= 411
    assert set(final["blob"]) == {"y"}


# ------------------------------------------------------------ 3) dosya kilidi
def test_locked_json_serializes_concurrent_read_modify_write(tmp_path) -> None:
    p = tmp_path / "counter.json"
    ss.atomic_write_json(p, {"n": 0})
    barrier = threading.Barrier(12)

    def increment() -> None:
        barrier.wait()
        for _ in range(25):
            with ss.locked_json(p) as data:
                value = int(data.get("n", 0))
                data["n"] = value + 1

    threads = [threading.Thread(target=increment) for _ in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
        assert not t.is_alive(), "kilitli thread timeout"

    assert ss.read_json(p)["n"] == 12 * 25


def test_locked_json_works_across_processes(tmp_path) -> None:
    """fcntl/msvcrt kilidi SüREÇLER ARASI da geçerli (tek dosya, kayıpsız)."""
    counter = tmp_path / "proc_counter.json"
    users = tmp_path / "proc_users"
    users.mkdir()
    ss.atomic_write_json(counter, {"n": 0})

    script = (
        "import os\n"
        "from pathlib import Path\n"
        "from ui import auth\n"
        "auth.USERS_DIR = Path(os.environ['P2_USERS'])\n"
        "from ui import state_store as ss\n"
        "p = Path(os.environ['P2_COUNTER'])\n"
        "for _ in range(20):\n"
        "    with ss.locked_json(p) as d:\n"
        "        d['n'] = int(d.get('n', 0)) + 1\n"
    )
    env = {**os.environ, "P2_USERS": str(users), "P2_COUNTER": str(counter)}
    procs = [subprocess.Popen([sys.executable, "-c", script], cwd=str(ROOT), env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
             for _ in range(2)]
    for proc in procs:
        _out, err = proc.communicate(timeout=60)
        assert proc.returncode == 0, err.decode("utf-8", "replace")

    assert ss.read_json(counter)["n"] == 40


# ------------------------------------------------------------ 4) append-only
def test_append_jsonl_is_append_only_ordered_and_fsynced(tmp_path) -> None:
    p = tmp_path / "events.jsonl"
    ss.append_jsonl(p, {"n": 1, "msg": "ilk"})
    ss.append_jsonl(p, {"n": 2, "msg": "ikinci"})
    ss.append_jsonl(p, {"n": 3, "msg": "üçüncü"})

    raw = p.read_text(encoding="utf-8")
    assert raw.endswith("\n")
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    assert [r["n"] for r in rows] == [1, 2, 3]
    assert rows[1]["msg"] == "ikinci"
    # Yeni satır eklemek önceki baytları asla değiştirmez.
    assert raw.startswith(json.dumps({"n": 1, "msg": "ilk"}, ensure_ascii=False) + "\n")


# --------------------------------------------------------------- 5) audit maske
def test_audit_masks_secret_and_financial_fields(tmp_path, monkeypatch) -> None:
    users = _users(tmp_path, monkeypatch)
    row = ss.audit("ORDER_INTENT", {
        "symbol": "BTC_TRY", "side": "BUY", "decision": "ALLOW",
        "balance": 12345.67, "pnl": -42.5, "order_id": "ORD-987654",
        "qty": 0.75, "api_key": "sk-SECRET123456789",
        "note": "Bakiye 999.50 TL, api_key=abc123xyz",
        "nested": {"password": "hunter2", "safe": "ok"},
    })
    text = (users / ss.AUDIT_FILE).read_text(encoding="utf-8")
    for needle in ("12345.67", "-42.5", "ORD-987654", "0.75",
                   "sk-SECRET123456789", "hunter2", "abc123xyz", "999.50"):
        assert needle not in text, f"sızdı: {needle}"

    payload = row["payload"]
    assert row["event"] == "ORDER_INTENT"
    assert payload["symbol"] == "BTC_TRY"
    assert payload["side"] == "BUY"
    assert payload["balance"] == ss.REDACTED
    assert payload["pnl"] == ss.REDACTED
    assert payload["order_id"] == ss.REDACTED
    assert payload["qty"] == ss.REDACTED
    assert payload["api_key"] == ss.REDACTED
    assert payload["nested"]["password"] == ss.REDACTED
    assert payload["nested"]["safe"] == "ok"


# ------------------------------------------------- 6) merkezi pozisyon sayacı
def test_central_position_counter_is_single_source(tmp_path, monkeypatch) -> None:
    users = _users(tmp_path, monkeypatch)
    assert ss.central_position_count() == 0
    assert ss.reserve_position("btc_try") is True        # normalize upper
    assert ss.central_position_count() == 1
    assert ss.reserve_position("BTC_TRY") is True        # idempotent
    assert ss.central_position_count() == 1
    assert ss.reserve_position("ETH_TRY") is True
    assert ss.central_position_count() == ss.MAX_OPEN_POSITIONS
    assert ss.reserve_position("SOL_TRY") is False       # limit dolu
    assert ss.central_position_count() == ss.MAX_OPEN_POSITIONS

    assert ss.release_position("BTC_TRY") is True
    assert ss.release_position("BTC_TRY") is False       # idempotent
    assert ss.central_position_count() == 1
    data = ss.read_json(users / ss.COUNTER_FILE)
    assert data["symbols"] == ["ETH_TRY"] and data["count"] == 1

    audit_text = (users / ss.AUDIT_FILE).read_text(encoding="utf-8")
    assert "POSITION_RESERVE" in audit_text and "POSITION_RELEASE" in audit_text


# ------------------------------------------- 7) audit kullanımı izinli modüllerde
def test_audit_is_wired_into_allowed_modules() -> None:
    modules = ("state_store", "tr_scalper", "autonomous", "autonomous_ops",
               "autonomous_scheduler", "safety_guards", "risk_brakes", "check_gate")
    for name in modules:
        source = (ROOT / "ui" / f"{name}.py").read_text(encoding="utf-8")
        if name == "state_store":
            assert "def audit(" in source, name
        else:
            assert "state_store.audit(" in source, name


def test_approval_and_signal_produce_masked_audit_rows(tmp_path, monkeypatch) -> None:
    from ui import tr_scalper

    users = _users(tmp_path, monkeypatch)
    expected = str(tr_scalper.cfg().get("confirmation_phrase", "HSC-BINANCE-TR-ARM"))
    ok, _msg = tr_scalper.set_confirmed_phrase(expected)
    assert ok is True

    # Ağ YOK: sinyal verisini boş yap; BEKLE kararı yine denetlenmelidir.
    monkeypatch.setattr(tr_scalper.quant_lab, "fetch", lambda *a, **k: None)
    assert tr_scalper.signal("BTC_TRY")["decision"] == "BEKLE"

    text = (users / ss.AUDIT_FILE).read_text(encoding="utf-8")
    events = [json.loads(line)["event"] for line in text.splitlines() if line.strip()]
    assert "APPROVAL" in events and "SIGNAL" in events
    assert expected not in text


# ------------------------------------------------ 8) log rotasyon sırası (yeni son)
def test_log_store_rotation_reads_oldest_to_newest(tmp_path) -> None:
    from ui import log_store

    p = tmp_path / "events.jsonl"
    for i in range(14):
        assert log_store.append(p, {"n": i, "pad": "x" * 30}, max_bytes=200, keep=3)
    rows = log_store.read(p, limit=100)
    ns = [r["n"] for r in rows]
    assert ns == sorted(ns), f"rotasyon sırası bozuk: {ns}"
    assert ns[-1] == 13, f"en yeni kayıt sonda olmalı: {ns}"
    assert "13" in p.read_text(encoding="utf-8").splitlines()[-1]
    # _backup_files en eskiden en yeniye: .3, .2, .1
    backups = log_store._backup_files(p, 3)
    assert [x.name for x in backups] == [
        "events.jsonl.3", "events.jsonl.2", "events.jsonl.1"]


# ------------------------------------------- 9) config okuma hatası yazmaz
def test_config_read_error_does_not_overwrite_config_yaml(tmp_path, monkeypatch) -> None:
    cfg = tmp_path / "config.yaml"
    original = "strategy:\n  mode: EMA50_PULLBACK\n"
    cfg.write_text(original, encoding="utf-8")
    monkeypatch.setattr(strategy_mode, "CFG", cfg)

    def broken_read() -> dict:
        raise OSError("config.yaml okunamadi")

    monkeypatch.setattr(strategy_mode, "_read_cfg_strict", broken_read)
    result = strategy_mode.set(strategy_mode.QUICK)
    assert cfg.read_text(encoding="utf-8") == original
    assert result == strategy_mode.EMA50


# --------------------------------------- 10) yedek temizliği + geri yükleme
def _dr_sandbox(tmp_path: Path, monkeypatch):
    from ui import disaster_recovery as dr

    base = tmp_path / "dr"
    base.mkdir(parents=True, exist_ok=True)
    backups = base / "backups"
    backups.mkdir(parents=True, exist_ok=True)
    state = base / "tr_daily_state.json"
    trades = base / "trades.csv"
    cfg = base / "config.yaml"
    recovery = base / "recovery_state.json"
    trades.write_text("tarih,sembol\n", encoding="utf-8")
    state.write_text('{"position": {"symbol": "BTC_TRY"}}', encoding="utf-8")
    cfg.write_text("strategy: {}\n", encoding="utf-8")
    monkeypatch.setattr(dr, "BACKUPS", backups)
    monkeypatch.setattr(dr, "STATE", state)
    monkeypatch.setattr(dr, "RECOVERY", recovery)
    monkeypatch.setattr(dr, "SOURCES", [trades, state, cfg])
    return dr, backups, state, recovery


def test_backup_30_day_cleanup_and_restore(tmp_path, monkeypatch) -> None:
    dr, backups, state, recovery = _dr_sandbox(tmp_path, monkeypatch)

    rec = dr.backup("p2 test")
    assert rec["ok"] is True and len(rec["files"]) == 3

    # 30 günden eski `_trades.csv` yedeği temizlenmelidir (mevcut kapsam).
    old = backups / "20200101_trades.csv"
    old.write_text("eski", encoding="utf-8")
    dr.backup("p2 test 2")
    assert not old.exists(), "30 günden eski yedek silinmedi"
    assert recovery.exists()

    # Geri yükleme: bozuk ana state + geçerli tarihli yedek.
    state.write_text("{bozuk", encoding="utf-8")
    good = backups / f"{time.strftime('%Y%m%d')}_tr_daily_state.json"
    good.write_text('{"position": {"symbol": "ETH_TRY"}}', encoding="utf-8")
    os.utime(good, (time.time() + 5, time.time() + 5))  # en yeni yedek

    result = dr.recover()
    assert result["ok"] is True
    assert result["restored_from"] == good.name
    assert json.loads(state.read_text(encoding="utf-8"))["position"]["symbol"] == "ETH_TRY"
    assert result["open_position"] == "ETH_TRY"


def test_all_old_backup_kinds_are_pruned_after_30_days(tmp_path, monkeypatch) -> None:
    dr, backups, _state, _recovery = _dr_sandbox(tmp_path, monkeypatch)
    old_files = [
        backups / "20200101_trades.csv",
        backups / "20200101_tr_daily_state.json",
        backups / "20200101_config.yaml",
    ]
    for f in old_files:
        f.write_text("eski", encoding="utf-8")
    dr.backup("p2 cleanup")
    still_there = [f.name for f in old_files if f.exists()]
    assert still_there == [], f"30 günden eski yedekler kaldı: {still_there}"
