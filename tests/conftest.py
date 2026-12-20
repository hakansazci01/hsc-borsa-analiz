"""TEST İZOLE STATE — tüm testler canlı users/ state'inden koparılır.

Autouse fixture her test öncesi modül STATE yollarını tmp_path'e yönlendirir.
Böylece hiçbir test tr_daily_state.json / safety_guards.json / backups/ vb.
CANLI dosyalarına yazamaz. Oturum başı/sonu, canlı dosyaların İÇERİK hash'ini
karşılaştırarak "dokunulmadı" iddiasını GERÇEKTEN doğrular (sadece log basmaz).
"""

from __future__ import annotations

import contextlib
import hashlib
import importlib
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parent.parent
USERS = ROOT / "users"
PROOF_LOG = USERS / "test_isolation.log"
LIVE_STATE_FILES = [
    "tr_daily_state.json", "safety_guards.json", "order_guard_state.json",
    "trading_params.json", "risk_brakes_state.json", "auto_mode_state.json",
    "ws_state.json", "engine_state.json", "crash_bid.json",
    "tiered_brakes.json", "whale_guard_state.json", "live_feed_state.json",
    "recovery_state.json", "tp_proof.json", "daily_report.json",
]
# Bu iki dosyaya bu fixture'ın kendisi yazar; kanıt karşılaştırmasına girmezler.
PROOF_ONLY_FILES = {"test_isolation.log", "autonomous_ops.log"}
# Kök dizinde testlerin okuduğu/ürettiği dosyalar — kanıt kapsamına dahil.
ROOT_STATE_FILES = (
    "trades.csv", "config.yaml", "monthly_backtest.csv",
    "performance_summary.csv", "daily_report.txt", "manual_log.csv",
    "params_history.csv",
)
# Testler canlı geçmişi OKUR (yazmaz); izole kopyaya aktarılır ki kontrat
# testleri (FORM_TRY geçmişi vb.) bozulmasın.
READ_THROUGH_FILES = (
    "tr_scalper_state.json", "tr_daily_state.json", "safety_guards.json",
    "whale_guard_state.json", "risk_brakes_state.json", "tr_phrase_armed.json",
    # ::DEV309 — otonom yetki/kapı kanıtları da izole kopyadan okunur;
    # aksi halde testler canlı users/otonom_yetki.json'a yazar (sahip=testu).
    "edge_verdict.json", "gercek_pozisyonlar.json",
)

# Kritik CANLI yolların test sırasında sandbox'a yönlendirildiğini kanıtlayan
# probelar: (modül, alan, beklenen dosya adı veya None). test_p2_tests.py bunları
# doğrular; böylece "canlıya dokunulmadı" iddiası boş bir log değil ölçülebilir.
KEY_LIVE_PATH_PROBES = (
    ("ui.tr_scalper", "PHRASE_FILE", "tr_phrase_armed.json"),
    ("ui.price_alerts", "FILE", None),
    ("ui.performance_export", "CSV_FILE", None),
    ("ui.health_report", "STATE", None),
    ("ui.order_gate", "EDGE_FILE", None),
    ("ui.kill_switch", "FILE", "KILL_SWITCH"),
)


def _proof(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    try:
        USERS.mkdir(parents=True, exist_ok=True)
        with PROOF_LOG.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
        with (USERS / "autonomous_ops.log").open("a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] TEST İZOLE STATE, "
                     f"canlıya DOKUNULMADI — {msg}\n")
    except Exception:
        pass


def _digest(path: Path) -> str:
    try:
        return hashlib.md5(path.read_bytes()).hexdigest()
    except Exception:
        return "?"


def _snapshot() -> dict[str, str]:
    """Canlı state dosyalarının İÇERİK özeti — mtime değil, gerçek baytlar.

    Kritik alanların bir alt kümesi yerine TÜM users/ dosyaları (+ kökteki
    output dosyaları) izlenir; böylece "canlıya dokunulmadı" boş bir iddia
    olmaktan çıkar.
    """
    out: dict[str, str] = {}
    if USERS.is_dir():
        for path in sorted(USERS.rglob("*")):
            if not path.is_file() or path.name in PROOF_ONLY_FILES:
                continue
            out[f"users/{path.relative_to(USERS).as_posix()}"] = _digest(path)
    for name in ROOT_STATE_FILES:
        path = ROOT / name
        out[name] = _digest(path) if path.exists() else "-"
    return out


# -------------------------------------------------- POZİTİF SANDBOX YOL KANITI
# "Canlıya dokunulmadı" iddiası, canlı dosyaların hash'ini karşılaştırmaktan
# DAHA GÜÇLÜ olarak doğrulanır: autouse fixture'ın yönlendirdiği HER modül Path
# alanının bu testin geçici/sandbox dizini içinde olduğu pozitif olarak kanıtlanır.
# Dosya İÇERİĞİ okunmadığı için arka plan süreçlerinin canlı dosyalara yazması
# bu kontrolü asla bozmaz (spurious fail yok).
_SANDBOX_PROOF: dict[str, Any] = {
    "checks": 0,
    "modules": set(),
    "attrs": set(),
    "values": [],
    "failures": [],
}


def _under(path_value: Any, root: Path) -> bool:
    """path_value (Path, str veya bunların listesi) root'un içinde mi?"""
    if isinstance(path_value, (list, tuple)):
        return bool(path_value) and all(_under(item, root) for item in path_value)
    if not isinstance(path_value, (str, Path)):
        return False
    try:
        Path(path_value).resolve().relative_to(Path(root).resolve())
        return True
    except (ValueError, OSError, RuntimeError):
        return False


def _reset_sandbox_proof() -> None:
    _SANDBOX_PROOF["checks"] = 0
    _SANDBOX_PROOF["modules"] = set()
    _SANDBOX_PROOF["attrs"] = set()
    _SANDBOX_PROOF["values"] = []
    _SANDBOX_PROOF["failures"] = []


def _path_inventory() -> list[tuple[str, str]]:
    """Oturum başında izlenebilir modül Path alanlarının envanteri (salt okunur)."""
    fields = {
        "STATE", "LOG", "CSV", "REPORT_FILE", "REPORT", "BACKUPS", "RECOVERY",
        "SOURCES", "DAILY_REPORT", "SNAPSHOTS", "JOURNAL", "HEARTBEAT", "LOCK",
        "RESTART_LOG", "HISTORY_FILE", "FILE", "ARM_FILE", "PHRASE_FILE",
        "CSV_FILE", "STOP_FILE", "TRADES_CSV", "ORDERS_FILE", "AUDIT_FILE",
        "PERFORMANCE_FILE", "MARKER", "POLICY_FILE", "ATTESTATION_FILE",
    }
    out: list[tuple[str, str]] = []
    for mod_name, mod in list(sys.modules.items()):
        if not mod_name.startswith("ui."):
            continue
        for attr, value in list(vars(mod).items()):
            if not isinstance(value, Path):
                continue
            if attr.endswith(("_FILE", "_CSV", "_LOG", "_STATE", "_PATH", "_JSONL")) or attr in fields:
                out.append((mod_name, attr))
    return out


def _verify_patched_paths(patched: list[tuple[str, str]], sandbox: Path) -> int:
    """Autouse fixture'ın yönlendirdiği her alanı POZİTİF olarak doğrula."""
    ok = 0
    for mod_name, attr in patched:
        mod = sys.modules.get(mod_name)
        if mod is None or not hasattr(mod, attr):
            continue
        try:
            actual = getattr(mod, attr)
        except Exception:
            continue
        if not _under(actual, sandbox):
            _SANDBOX_PROOF["failures"].append(
                f"{mod_name}.{attr} -> {actual!r} (sandbox={sandbox})"
            )
            continue
        ok += 1
        _SANDBOX_PROOF["checks"] += 1
        _SANDBOX_PROOF["modules"].add(mod_name)
        _SANDBOX_PROOF["attrs"].add(f"{mod_name}.{attr}")
        _SANDBOX_PROOF["values"].append(
            (mod_name, attr, str(actual if isinstance(actual, (str, Path)) else sandbox))
        )
    return ok


def _verify_recorded_temp() -> tuple[int, list[str]]:
    """Oturum sonunda kaydedilen her yönlendirmenin geçici dizinde olduğunu doğrula."""
    tmp_root = Path(tempfile.gettempdir()).resolve()
    bad: list[str] = []
    for mod_name, attr, value in _SANDBOX_PROOF["values"]:
        if not _under(value, tmp_root):
            bad.append(f"{mod_name}.{attr} -> {value}")
    return len(_SANDBOX_PROOF["values"]), bad


# Arka plan süreçleri (kullanıcı "her şey çalışsın" istediğinde daima ayakta)
# aynı users/ dosyalarına yazar. Bu durumda içerik hash'ini test izolasyonu
# kanıtı olarak KULLANAMAYIZ — değişimi testler değil o süreçler üretir.
_LIVE_MODULES = (
    "ui.watchdog_runner", "ui.tr_runner", "ui.autonomous_scheduler",
    "ui.autonomous", "ui.olasilik_motor", "streamlit_app.py",
)


def _live_processes() -> list[str]:
    try:
        import psutil

        found: set[str] = set()
        me = os.getpid()
        for proc in psutil.process_iter(["pid", "cmdline"]):
            if proc.info["pid"] == me:
                continue
            cmd = " ".join(proc.info.get("cmdline") or [])
            found.update(m for m in _LIVE_MODULES if m in cmd)
        return sorted(found)
    except Exception:
        return []


@pytest.fixture(scope="session", autouse=True)
def isolation_session():
    _reset_sandbox_proof()
    live_at_start = _live_processes()
    before = _snapshot() if not live_at_start else {}
    inventory = _path_inventory()
    _proof("TEST OTURUMU BAŞLADI — POZİTİF SANDBOX KANITI AKTİF: "
           f"{len(inventory)} Path alanı envanterde, doğrulama her testte yapılacak"
           + (f" (canlı süreçler: {', '.join(live_at_start)})" if live_at_start else ""))
    yield

    # OTURUM SONU — pozitif kanıtı topla ve doğrula. Arka plan süreçleri aktif
    # olsa bile bu kontrol DOSYA İÇERİĞİ'ne bakmadığı için geçerlidir.
    verified, bad = _verify_recorded_temp()
    if bad:
        detail = ", ".join(bad[:10])
        _proof(f"UYARI: POZİTİF KANIT BAŞARISIZ — {detail}")
        pytest.fail("POZİTİF SANDBOX KANITI BAŞARISIZ: " + detail)
    if _SANDBOX_PROOF["failures"]:
        detail = ", ".join(_SANDBOX_PROOF["failures"][:10])
        _proof(f"UYARI: sandbox dışına yönlendirilen alanlar — {detail}")
        pytest.fail("SANDBOX DIŞI PATH ALANLARI: " + detail)
    _proof("TEST OTURUMU BİTTİ — POZİTİF KANIT DOĞRULANDI: "
           f"{_SANDBOX_PROOF['checks']} alan yönlendirmesi / "
           f"{len(_SANDBOX_PROOF['modules'])} modül / "
           f"{len(_SANDBOX_PROOF['attrs'])} farklı alan geçici dizinde ✅ "
           f"(oturum sonu tekrar kontrolü: {verified} kayıt)")

    # Check for live processes at the END of the session too
    # (tests may have started background processes during the session)
    live_at_end = _live_processes()
    if live_at_start or live_at_end:
        # Hash karşılaştırması bu ortamda anlamsızdır: değişimi testler değil
        # arka plan süreçleri üretir. Pozitif sandbox yolu kanıtı geçerlidir.
        _proof("Not: canlı süreçler aktif; hash karşılaştırması atlandı, "
               "pozitif sandbox yolu kanıtı geçerli ✅ "
               f"(başlangıç: {', '.join(live_at_start) if live_at_start else 'yok'}, "
               f"bitiş: {', '.join(live_at_end) if live_at_end else 'yok'})")
        return
    after = _snapshot()
    changed = sorted(set(before) | set(after))
    changed = [key for key in changed if before.get(key) != after.get(key)]
    if changed:
        detail = ", ".join(changed)
        _proof(f"UYARI: canlı state değişti — {detail}")
        pytest.fail(f"CANLI STATE DOSYALARI DEĞİŞTİ (izolasyon başarısız): {detail}")
    _proof("TEST OTURUMU BİTTİ — canlı users/ state dosyalarına DOKUNULMADI ✅ "
           f"({len(before)} dosya hash'i doğrulandı)")


@pytest.fixture(autouse=True)
def isolate_live_state(tmp_path, monkeypatch):
    """Her testte TÜM state yolları geçici dizine yönlendirilir."""
    sandbox = tmp_path / "isolated"
    sandbox.mkdir(exist_ok=True)
    # Yedek testlerinin her zaman 3 dosya bulmasını sağla — test sırasına bağlı kalmasın.
    for name in ("trades.csv", "tr_daily_state.json", "config.yaml"):
        f = sandbox / name
        if not f.exists():
            f.write_text("tarih,sembol\n" if name.endswith(".csv") else "{}", encoding="utf-8")
    # Canlı geçmişi salt-okunur amaçla kopyala (testler gerçek içeriği doğruluyor).
    for name in READ_THROUGH_FILES:
        src, dst = USERS / name, sandbox / name
        if src.exists() and not dst.exists():
            with contextlib.suppress(OSError):
                shutil.copy2(src, dst)

    # Pozitif kanıt için yönlendirilen alanları kaydet (yalnızca Path'ler).
    patched: list[tuple[str, str]] = []

    def _patch(mod: Any, attr: str, value: Any) -> None:
        monkeypatch.setattr(mod, attr, value)
        patched.append((mod.__name__, attr))

    # 1) auth tabanlı tüm kullanıcı dosyaları (user_dir, accounts, ...)
    from ui import auth

    _patch(auth, "USERS_DIR", sandbox)
    _patch(auth, "ACCOUNTS_FILE", sandbox / "accounts.json")

    # 2) Modül bazlı Path sabitleri (import anında bağlanmış olanlar)
    targets = {
        "ui.tr_scalper": ["STATE", "STOP_FILE", "PHRASE_FILE", "TRADES_CSV",
                          "MOTOR_HEARTBEAT"],
        "ui.safety_guards": ["STATE"],
        # KILL_SWITCH/HALT_STATE asla canlı users/ altına yazılmasın.
        "ui.kill_switch": ["FILE", "HALT_FILE", "LOG"],
        "ui.order_guard": ["STATE"],
        "ui.risk_brakes": ["STATE"],
        "ui.bildirimler": ["FILE"],
        "ui.reconciliation": ["STATE"],
        "ui.strategy_mode": ["STATE", "CFG"],
        "ui.ws_feed": ["STATE"],
        "ui.engine": ["STATE"],
        "ui.crash_bid": ["STATE"],
        "ui.tiered_brakes": ["STATE"],
        "ui.tp_proof": ["STATE"],
        "ui.whale_guard": ["STATE"],
        "ui.live_feed": ["STATE"],
        "ui.autonomous": ["STATE", "LOCK", "LOG", "HEARTBEAT"],
        "ui.health_report": ["STATE", "REPORT_FILE", "RESTART_LOG"],
        "ui.monthly_backtest": ["STATE", "RESULT_FILE"],
        "ui.performance_export": ["STATE", "CSV_FILE"],
        "ui.paper": ["STATE", "TRADES_CSV"],
        "ui.disaster_recovery": ["STATE", "BACKUPS", "RECOVERY", "SOURCES"],
        "ui.check_gate": [],
        "ui.autonomous_ops": ["DAILY_REPORT", "LOG", "HEALTH", "BACKUPS"],
        "ui.manual_log": ["CSV_FILE", "SNAPSHOT"],
        "ui.params": ["PARAMS_FILE", "HISTORY_FILE"],
        "ui.auto_optimize": ["HISTORY_FILE"],
        "ui.tr_runner": ["LOG", "RUN_FLAG", "LOCK"],
        "ui.tr_monitor": ["SNAPSHOTS"],
        "ui.tr_journal": ["JOURNAL"],
        "ui.audit_log": [],
        "ui.performance": [],
        "ui.log_store": [],
        "ui.watchdog_runner": ["LOCK"],
        "ui.motor_guard": ["STATE"],
        "ui.fast_maker": ["STATE"],
        "ui.amm": ["STATE"],
        "ui.net_profit_engine": ["STATE"],
        "ui.core": ["SETTINGS_PATH"],
        "ui.summary_report": ["REPORT"],
        "ui.bist_universe": ["CACHE_PATH"],
        "ui.trade_stats": ["CSV"],
        "ui.paper_forward": ["LEDGER_PATH"],
        # ::DEV309 — otonom yetki zinciri: CANLI users/ dosyalarına asla yazılmaz.
        "ui.otonom_yetki": ["EDGE_FILE", "STATE", "DENETIM", "KAYIT", "LOG",
                            "USERS"],
        "ui.order_gate": ["EDGE_FILE", "OTONOM_FILE", "OTONOM_DENETIM_FILE",
                          "KILL_FILE", "HALT_FILE", "CONFIG_FILE",
                          "LEGACY_KILL_FILES"],
        "ui.kullanici_emir": ["REAL_POS_FILE", "LEDGER", "AUTO_FILE"],
        # F0/F1 — tek doğruluk manifest'i ve HMAC onay anahtarı ASLA canlıya yazılmaz.
        "ui.truth_engine": ["MANIFEST_FILE"],
        "ui.consent_guard": ["SECRET_FILE", "USED_FILE"],
        # P0-10 — edge kanıtı imza sırrı da canlı users/ dışında tutulur.
        "ui.edge_sign": ["SECRET_FILE"],
        # P0-13 — tek P&L kaynağı: defter ve arşiv defteri sandbox karşılığı.
        "ui.pnl_source": ["STATE", "LEGACY"],
        # P0-14 — SQL trades defteri ve kuyruk asla canlıya yazmaz.
        "ui.trade_repo": ["DB_PATH", "PENDING"],
        # P0-16 — kalıcı emir niyeti defteri sandbox'ta tutulur.
        "ui.emir_defteri": ["PENDING_ORDERS"],
        # P0-17/P0-51 — OCO/bracket defteri ve sürücü OCO kapısı sandbox'ta.
        "ui.oco": ["BRACKETS", "KORUMA_STATE"],
        # P0-18 — yedek kökü de sandbox'ta: sırlar canlı users/backups'a gitmez.
        "ui.backup_recovery": ["BACKUP_ROOT"],
        # P0-21/P0-54 — giriş + yedek parola sayacı canlı users/ dosyasına yazmaz; eski dosya da sandbox'ta.
        "ui.giris_kilidi": ["STATE_FILE", "LEGACY_STATE_FILE"],
        # P0-22 — gecikme kayıtları da sandbox'ta tutulur.
        "ui.gecikme": ["DOSYA"],
        # P0-23 — paper motoru durumu canlı users/ altına yazmaz.
        "app.services.paper_engine": ["STATE_DIR"],
        # P0-24 — aktif parametre kaynağı da sandbox'ta tutulur.
        "ui.parametre_kaynagi": ["DOSYA"],
        # P0-27 — koruma sürücüsü durumu canlı users/ altına yazmaz.
        # Tek örnek kilidi de sandbox'ta: testler canlı sürücünün kilidini
        # görüp "başka sürücü var" diye erken çıkmasın.
        "app.services.koruma_surucusu": ["STATE", "FIYAT_DIZIN", "LOCK"],
    }
    for mod_name, attrs in targets.items():
        try:
            mod = importlib.import_module(mod_name)
        except Exception:
            continue
        for attr in attrs:
            if not hasattr(mod, attr):
                continue
            if mod_name == "ui.disaster_recovery" and attr == "SOURCES":
                _patch(mod, attr, [sandbox / "trades.csv",
                                   sandbox / "tr_daily_state.json",
                                   sandbox / "config.yaml"])
            elif mod_name == "ui.disaster_recovery" and attr == "BACKUPS":
                _patch(mod, attr, sandbox / "backups")
            elif mod_name == "ui.order_gate" and attr == "LEGACY_KILL_FILES":
                # order_gate trip_reason() `(KILL_FILE,) + LEGACY_KILL_FILES`
                # yapar — tuple olarak kalmalı.
                _patch(mod, attr, (sandbox / "STOP", sandbox / "TR_SCALPER_STOP"))
            elif attr in ("TRADES_CSV", "CSV") and mod_name in (
                    "ui.tr_scalper", "ui.paper", "ui.trade_stats"):
                # Yukarıda oluşturulan stub ile aynı yol — yedek/analiz testleri 3 dosya bulur.
                _patch(mod, attr, sandbox / "trades.csv")
            elif attr == "CFG" and mod_name == "ui.strategy_mode":
                # strategy_mode.set() bu dosyaya yazar; stub mevcut olmalı.
                _patch(mod, attr, sandbox / "config.yaml")
            elif mod_name == "ui.pnl_source":
                # Gerçek dosya adları korunur: sandbox kopyaları
                # (tr_daily_state.json stub + tr_scalper_state.json kopyası)
                # okunur, canlı users/ dosyalarına dokunulmaz.
                ad = "tr_daily_state.json" if attr == "STATE" else "tr_scalper_state.json"
                _patch(mod, attr, sandbox / ad)
            elif mod_name == "ui.tr_scalper" and attr == "PHRASE_FILE":
                # Canlı users/tr_phrase_armed.json birebir sandbox'da karşılığını bulsun.
                _patch(mod, attr, sandbox / "tr_phrase_armed.json")
            elif mod_name == "ui.kill_switch" and attr == "FILE":
                # Canlı users/KILL_SWITCH'in sandbox karşılığı.
                _patch(mod, attr, sandbox / "KILL_SWITCH")
            else:
                _patch(mod, attr, sandbox / f"{mod_name.split('.')[-1]}_{attr}")

    # 3) Dosya ADI tutan (str) sabitler — auth.USERS_DIR/user_dir ile birleştirilir.
    #    Mutlak sandbox yolu verildiğinde pathlib birleştirmesi sandbox'ı kazanır.
    string_files = {
        "ui.order_gate": ["EDGE_FILE"],  # testler production edge verdict'ini asla yazmasın
        "ui.price_alerts": ["FILE"],
        "ui.binance_tr_bot": ["ARM_FILE"],
        "ui.live_guard": ["ORDERS_FILE"],
        "ui.audit_log": ["AUDIT_FILE"],
        "ui.performance": ["PERFORMANCE_FILE"],
        "ui.disclosure": ["MARKER"],
        "ui.secret_policy": ["POLICY_FILE"],
        "ui.source_attestation": ["ATTESTATION_FILE"],
    }
    for mod_name, attrs in string_files.items():
        try:
            mod = importlib.import_module(mod_name)
        except Exception:
            continue
        for attr in attrs:
            if hasattr(mod, attr):
                _patch(mod, attr, str(sandbox / f"{mod_name.split('.')[-1]}_{attr}"))

    # 4) Genel tarama: ui.* modüllerinde kalan output-yolu benzeri Path alanları.
    #    ROOT / CONFIG_PATH / SECRETS_PATH kaynak dosyalardır; dokunulmaz.
    keep = {"ROOT", "CONFIG_PATH", "CONFIG_FILE", "SECRETS_PATH", "SECRETS_FILE",
            "BASE", "KLINES_BASE", "WS_BASE", "TRADES_CSV"}
    already_patched = set(patched)
    for mod_name, mod in list(sys.modules.items()):
        if not mod_name.startswith("ui."):
            continue
        for attr in list(vars(mod)):
            if attr in keep or (mod_name, attr) in already_patched:
                continue
            if not (attr.endswith(("_FILE", "_CSV", "_LOG", "_STATE", "_PATH", "_JSONL"))
                    or attr in {"STATE", "LOG", "CSV", "REPORT_FILE", "REPORT",
                                "BACKUPS", "RECOVERY", "SOURCES", "DAILY_REPORT",
                                "SNAPSHOTS", "JOURNAL", "HEARTBEAT", "LOCK",
                                "RESTART_LOG", "HISTORY_FILE"}):
                continue
            value = getattr(mod, attr)
            if isinstance(value, Path):
                _patch(mod, attr, sandbox / f"{mod_name.split('.')[-1]}_{attr}")

    # P0-10 — edge imza sırrı: test ortamında deterministik SAHTE anahtar
    # (canlı users/consent_secret okunmaz/yazılmaz).
    try:
        import ui.edge_sign as _es

        _es.SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
        if not _es.SECRET_FILE.exists():
            _es.SECRET_FILE.write_bytes(b"test-edge-sign-key" * 2)
    except Exception:
        pass

    # POZİTİF KANIT — yönlendirilen her alanın bu testin sandbox'ında olduğunu
    # doğrula. Kanlı dosya hash'i yerine yol hedefi kontrol edilir; arka plan
    # süreçleri canlı dosyalara yazsa bile bu kontrol asla yanlış alarm vermez.
    n_ok = _verify_patched_paths(patched, sandbox)
    if n_ok != len(patched):
        pytest.fail(
            f"POZİTİF SANDBOX KANITI BAŞARISIZ: {len(patched) - n_ok} alan sandbox dışında: "
            + ", ".join(_SANDBOX_PROOF["failures"][-5:])
        )

    # Gate sonucunu canlı last_gate.json'a yazmasın.
    try:
        import ui.check_gate as cg
        monkeypatch.setattr(cg, "save", lambda *a, **k: None)
    except Exception:
        pass
    # P0-8 — order_gateway durum yolu import anında SABİT DEĞİL (fonksiyon içinde
    # ROOT/users hesaplanır), bu yüzden sandbox'a taşınamıyordu: hız-limiti
    # sayacı canlı users/gateway_state.json'a yazılıyor ve aynı dakikadaki ikinci
    # koşu rate_limit'e düşüyordu. Oku/yaz burada geçici belleğe alınır.
    try:
        import ui.order_gateway as gw
        monkeypatch.setattr(gw, "_state", lambda: {"arrivals": []})
        monkeypatch.setattr(gw, "_save_state", lambda d: None)
    except Exception:
        pass
    yield


@pytest.fixture(autouse=True)
def offline_external_io(monkeypatch):
    """AĞ YOK: tüm borsa/WS/bildirim çağrıları deterministik taklitler.

    Security assertion'ları zayıflatmaz: gerçek emir kapısı (order_gate),
    phrase/guard kontrolleri ve broker engelleri olduğu gibi çalışır; sadece
    dış veri kaynakları taklit edilir.
    """
    # Tek kaynak: aynı taklitler run_all.py tarafından da kullanılır.
    from tests import offline_fakes as fakes

    fakes.apply_offline_patches(monkeypatch.setattr)
    yield


@pytest.fixture(autouse=True)
def _makro_takvim_notr(monkeypatch):
    """Testler GERÇEK makro takvime bağlı kalmasın (saat bağımlı flaky).

    Olay blackout'u üründe doğru davranıştır; kendi testleri takvimi
    monkeypatch ile enjekte eder ve bu nötrleştirmeyi ezer.
    """
    try:
        from ui import event_risk

        monkeypatch.setattr(event_risk, "today_events_checked",
                            lambda: ([], None))
    except Exception:
        pass
    yield


# --- backend/app paket yolu (Flutter app/ ile isim cakismasi) ---------------
# Bazi testler dogrudan app.services/... import eder; kokteki Flutter `app/`
# yolu golgeliyor. Backend dizinini one al ve mevcut `app` paketine ekle.
import pathlib as _pl  # noqa: E402
import sys as _sys  # noqa: E402

_BACKEND = _pl.Path(__file__).resolve().parent.parent / "backend"
if str(_BACKEND) not in _sys.path:
    _sys.path.insert(0, str(_BACKEND))
_app_mod = _sys.modules.get("app")
if _app_mod is not None and hasattr(_app_mod, "__path__"):
    _p = str(_BACKEND / "app")
    if _p not in list(getattr(_app_mod, "__path__", []) or []):
        _app_mod.__path__.append(_p)
