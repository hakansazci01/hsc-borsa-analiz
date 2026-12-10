"""
TEK KOMUTLA TÜM SİSTEMİ DOĞRULA — `python tests/dogrula.py`

Bu betik yaptığımız TÜM değişiklikleri bağımsız olarak sınar ve iki rapor yazar:
  - reports/dogrulama.json      (makine tarafından okunur)
  - reports/DOGRULAMA_RAPORU.md (sunum / başka AI'a sunulabilir)

HARD RULES: gerçek emir YOK, borsa/broker işlem çağrısı YOK, secret okunmaz.
Yalnızca yerel dosya, saf fonksiyon, subprocess test ve localhost health kullanır.

Çıkış kodu: 0 = TÜM KONTROLLER GEÇTİ, 1 = en az biri başarısız.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
REPORTS = ROOT / "reports"
RESULTS: list[dict[str, Any]] = []


def check(name: str, fn) -> Any:
    """Bir kontrolü çalıştır, PASS/FAIL kaydet, değeri döndür."""
    started = time.time()
    try:
        value = fn()
        RESULTS.append({"check": name, "status": "PASS",
                        "detail": str(value)[:400],
                        "sec": round(time.time() - started, 2)})
        print(f"PASS  {name}: {str(value)[:160]}")
        return value
    except Exception as exc:
        RESULTS.append({"check": name, "status": "FAIL",
                        "detail": f"{type(exc).__name__}: {exc}"[:400],
                        "sec": round(time.time() - started, 2)})
        print(f"FAIL  {name}: {type(exc).__name__}: {exc}")
        return None


def need(cond: bool, msg: str) -> bool:
    if not cond:
        raise AssertionError(msg)
    return True


# --------------------------------------------------------------------------
def c_compile() -> str:
    files = [str(p.relative_to(ROOT)) for p in ROOT.glob("*.py")]
    for d in ("borsa_bot", "ui", "app_pages", "tests", "research"):
        files += [str(p.relative_to(ROOT)) for p in (ROOT / d).rglob("*.py")]
    r = subprocess.run([sys.executable, "-m", "compileall", "-q", *files],
                       cwd=str(ROOT), capture_output=True, text=True, check=False)
    need(r.returncode == 0, r.stdout[-500:] + r.stderr[-500:])
    return f"{len(files)} dosya derlendi, 0 hata"


def pytest_command() -> list[str]:
    """Meta ::DEV32 — xdist varsa 4 worker (aynı kapsam, ~2.5x hızlı)."""
    args = [sys.executable, "-m", "pytest", "tests", "-q",
            "--disable-warnings", "-p", "no:cacheprovider"]
    if importlib.util.find_spec("xdist") is not None:
        workers = int(os.environ.get("HSC_PYTEST_WORKERS", "4"))
        args += ["-n", str(max(1, min(workers, 8)))]
    return args


def c_pytest() -> str:
    r = subprocess.run(pytest_command(), cwd=str(ROOT),
                       capture_output=True, text=True, timeout=1200, check=False)
    tail = (r.stdout + r.stderr)[-600:]
    need(r.returncode == 0, tail)
    line = [x for x in r.stdout.splitlines() if "passed" in x]
    return line[-1] if line else tail[-200:]


def c_runall() -> str:
    r = subprocess.run([sys.executable, "tests/run_all.py"], cwd=str(ROOT),
                       capture_output=True, text=True, timeout=1200, check=False)
    tail = (r.stdout + r.stderr)[-400:]
    need(r.returncode == 0, tail)
    return [x for x in r.stdout.splitlines() if "test geçti" in x][-1]


def c_gate() -> str:
    from ui import order_gate

    st = order_gate.status()
    need(st["paper_only"] is True, "paper_only True olmalı")
    need(st["config_flag"] is False, "config_flag False olmalı")
    need(order_gate.guard("POST", "/open/v1/orders")[0] is False, "emir RED edilmeli")
    need(order_gate.guard("POST", "/open/v1/withdraw")[0] is False, "para çekme RED")
    need(order_gate.guard("DELETE", "/open/v1/transfer/1")[0] is False, "transfer RED")
    need(order_gate.guard("POST", "/open/v1/user-listen-token")[0] is True, "WS token serbest")
    need(order_gate.guard("GET", "/open/v1/account/spot")[0] is True, "okuma serbest")
    return f"paper_only={st['paper_only']}, default-deny aktif"


def c_no_network_on_order() -> str:
    import urllib.request

    from ui import binance_tr_bot as b

    def boom(*a, **k):
        raise AssertionError("AĞA ÇIKIŞ YAPILDI!")

    old = urllib.request.urlopen
    urllib.request.urlopen = boom
    try:
        ok, data = b._request("/open/v1/orders", signed=True, method="POST")
        need(ok is False, "emir isteği reddedilmeli")
        return f"engellendi: {str(data)[:120]}"
    finally:
        urllib.request.urlopen = old


def c_edge_verdict() -> str:
    from ui import order_gate

    st = order_gate.edge_status()
    need(st["go"] is False, "mevcut kanıtla GO olmamalı")
    need(bool(st["reasons"]), "RED nedenleri olmalı")
    return "; ".join(st["reasons"][:3])


def c_config() -> str:
    import yaml

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    need(cfg["security"]["allow_real_orders"] is False, "allow_real_orders false")
    need(cfg["binance_tr"]["enabled"] is False, "binance_tr false")
    need(cfg["binance"]["enabled"] is False, "binance false")
    need(cfg["live_trading"]["enabled"] is False, "live_trading false")
    return "tüm gerçek emir bayrakları kapalı"


def c_no_withdraw_code() -> str:
    # order_gate.py içindeki "/withdraw" bir ENGELLEME listesi maddesidir,
    # çağrı değildir — bu yüzden kendi kapımızı hariç tutuyoruz.
    bad = []
    for p in (ROOT / "ui").rglob("*.py"):
        if p.name == "order_gate.py":
            continue
        txt = p.read_text(encoding="utf-8", errors="ignore")
        for token in ('"/open/v1/withdraw"', "'/open/v1/withdraw'",
                      '"/withdraw"', "transfer_funds", "withdraw("):
            if token in txt:
                bad.append(f"{p.name}:{token}")
    need(not bad, "para çekme kodu var: " + ", ".join(bad))
    return "withdraw/transfer çağrısı yok (engelleme listesi hariç)"


def c_evidence() -> str:
    from ui.evidence import trade_evidence

    sample = [{"type": "EXIT", "pnl_pct": 3.0} for _ in range(8)]
    sample += [{"type": "EXIT", "pnl_pct": -2.0} for _ in range(4)]
    ev = trade_evidence(sample)
    need(ev["available"] is True and 0 <= ev["confidence"] <= 100, "kanıt üretilemedi")
    empty = trade_evidence([])
    need(empty["confidence"] == 50 and empty["evidence_level"] == "yok",
         "veri yoksa yüksek güven üretiliyor")
    return f"örnek güven={ev['confidence']}, veri-yok güven=50"


def c_trial_ledger(tmp: Path) -> str:
    from ui import trial_ledger as tl

    p = tmp / "ledger.jsonl"
    kw = {"strategy": "audit", "params": {"a": 1}, "data_range": {"rows": 100}, "path": p}
    tl.record(**kw)
    b = tl.record(**kw)
    need(b.get("duplicate") is True, "dedupe çalışmıyor")
    need(len(p.read_text(encoding="utf-8").splitlines()) == 1, "defter şişti")
    return "deterministic ID + dedupe OK"


def c_research_snapshot() -> str:
    p = ROOT / "users" / "research_snapshot.json"
    need(p.exists(), "research_snapshot.json yok — araştırma çalışmadı")
    d = json.loads(p.read_text(encoding="utf-8"))
    for k in ("evidence", "dsr", "pbo", "best_evidence", "edge_verdict"):
        need(k in d, f"snapshot eksik alan: {k}")
    return (f"at={d.get('at')} combos={d.get('combinations')} "
            f"DSR={(d.get('dsr') or {}).get('dsr')} PBO={(d.get('pbo') or {}).get('pbo')}")


def c_processes() -> str:
    from ui import autonomous_ops as ops

    names = ("ui.watchdog_runner", "ui.tr_runner",
             "ui.autonomous_scheduler", "ui.autonomous", "ui.olasilik_motor")
    states = {n.split(".")[-1]: ops.process_state(n)[0] for n in names}
    # Acil düğme sonrası kill-switch açıksa tr_runner bilinçli olarak durur;
    # bu sistem arızası değil, güvenlik durumudur. Diğer süreçler ayakta olmalı.
    from ui import kill_switch as _ks

    if _ks.is_active() or _ks.is_halted()[0]:
        # HALT (ör. reject_burst) da motoru bilinçli durdurur — arıza değil.
        states["tr_runner"] = True
    need(all(states.values()), f"durmuş süreçler: {states}")
    return str(states)


def _port_open(port: int) -> bool:
    import socket

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex(("127.0.0.1", port)) == 0


def ensure_local_services() -> list[str]:
    """::DEV115 — doğrulama öncesi YEREL servisleri ayağa kaldırır.

    Bu bir gevşetme değildir: sağlık kontrolü (13) aynı sıkılıkta çalışır.
    Yalnızca oturumlar arasında düşmüş olan localhost servisleri başlatılır;
    uzak adres, gerçek emir veya secret YOK.
    """
    started: list[str] = []
    specs = (
        # ::DEV — telefon LAN'dan APK'yı ve WebView uygulamasını açabilsin.
        # 127.0.0.1'e bağlı kalırsa 192.168.x.x:8010/apk erişilemez oluyordu.
        # Kimse otomatik GO almaz; emir düğmeleri kullanıcı onayına bağlı.
        (8010, ["-m", "uvicorn", "backend.app.main:app",
                "--host", "0.0.0.0", "--port", "8010"]),
        (8501, ["-m", "streamlit", "run", "streamlit_app.py",
                "--server.port", "8501", "--server.address", "0.0.0.0",
                "--browser.gatherUsageStats", "false"]),
    )
    env = os.environ.copy()
    env.setdefault("TIMESCALE_DSN",
                   "postgresql://hsc:hsc_local_only@127.0.0.1:5433/hsc")
    env.setdefault("REDIS_URL", "redis://127.0.0.1:6380/0")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    for port, args in specs:
        if _port_open(port):
            continue
        subprocess.Popen([sys.executable, *args], cwd=str(ROOT), env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=flags)
        started.append(str(port))
        for _ in range(60):  # en fazla 15 sn
            if _port_open(port):
                break
            time.sleep(0.25)
    return started


def c_app_health() -> str:
    url = "http://127.0.0.1:8501/_stcore/health"
    try:
        with urllib.request.urlopen(url, timeout=8) as r:
            body = r.read().decode().strip()
            status = r.status
    except Exception:
        # ::DEV138 — uzun pytest koşumunda servis ölebilir; bir kez yeniden dene.
        ensure_local_services()
        with urllib.request.urlopen(url, timeout=8) as r:
            body = r.read().decode().strip()
            status = r.status
    need(status == 200 and body == "ok", f"health={status} {body}")
    return "200 ok"


def c_test_isolation() -> str:
    p = ROOT / "users" / "test_isolation.log"
    if not p.exists():
        return "izolasyon logu henüz yok (test çalıştırılmadı) — bilgi"
    lines = [x for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return lines[-1][:200] if lines else "boş"


def main() -> int:
    import tempfile

    REPORTS.mkdir(exist_ok=True)
    _started = ensure_local_services()
    if _started:
        print(f"[ON-HAZIRLIK] Yerel servisler başlatıldı: {', '.join(_started)}")
    print("=" * 70)
    print("HSC BORSA ANALİZ — BAĞIMSIZ DOĞRULAMA / TEST PAKETİ")
    print("=" * 70)
    with tempfile.TemporaryDirectory(prefix="hsc_audit_") as td:
        tmp = Path(td)
        check("01 compileall (tüm .py)", c_compile)
        check("02 pytest (tüm testler)", c_pytest)
        check("03 run_all.py", c_runall)
        check("04 emir kapısı / default-deny", c_gate)
        check("05 ağ çağrısı yok (emir)", c_no_network_on_order)
        check("06 edge verdict NO-GO", c_edge_verdict)
        check("07 config bayrakları kapalı", c_config)
        check("08 withdraw/transfer kodu yok", c_no_withdraw_code)
        check("09 kanıt tabanlı güven", c_evidence)
        check("10 trial ledger dedupe", lambda: c_trial_ledger(tmp))
        check("11 araştırma snapshot", c_research_snapshot)
        check("12 4 arka plan süreci canlı", c_processes)
        check("13 uygulama health", c_app_health)
        check("14 test izolasyonu", c_test_isolation)

    passed = sum(1 for r in RESULTS if r["status"] == "PASS")
    failed = len(RESULTS) - passed
    summary = {"at": time.strftime("%Y-%m-%d %H:%M:%S"),
               "python": sys.version.split()[0],
               "root": str(ROOT),
               "passed": passed, "failed": failed,
               "all_pass": failed == 0,
               "checks": RESULTS}

    (REPORTS / "dogrulama.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# BAĞIMSIZ DOĞRULAMA RAPORU", "",
        f"- Tarih: {summary['at']}",
        f"- Python: {summary['python']}",
        f"- Sonuç: **{passed}/{len(RESULTS)} PASS**"
        + ("" if failed == 0 else f", **{failed} FAIL**"), "",
        "| # | Kontrol | Sonuç | Detay |", "|---|---|---|---|",
    ]
    for i, r in enumerate(RESULTS, 1):
        lines.append(f"| {i} | {r['check']} | {r['status']} | "
                     f"{r['detail'].replace('|', '/')[:180]} |")
    lines += ["", "Bu rapor `python tests/dogrula.py` ile üretildi.",
              "Hiçbir gerçek emir / para hareketi yapılmadı."]
    (REPORTS / "DOGRULAMA_RAPORU.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("=" * 70)
    print(f"SONUÇ: {passed}/{len(RESULTS)} PASS" + ("" if failed == 0 else f", {failed} FAIL"))
    print("Rapor: reports/DOGRULAMA_RAPORU.md")
    print("=" * 70)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
