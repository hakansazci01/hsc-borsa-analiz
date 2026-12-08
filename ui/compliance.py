"""KESİN SİSTEM TANIMI — Bölüm 2 "başkasına muhtaç olmama" denetimi.

SALT OKUNUR: emir göndermez, ağa çıkmaz, sır okumaz veya basmaz.
``status()`` config.yaml'den yalnızca boolean bayrakları çıkarır;
``source_scan()`` yerel kaynak kodunda yasaklı emir/para/kaldıraç/abonelik
desenlerini arar. Dönen bulgularda dosya:line ve sabit sebep etiketi vardır,
satır içeriği veya API anahtarı DEĞİLDİR.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

if TYPE_CHECKING:
    from collections.abc import Iterator

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.yaml"

# config.yaml -> status() alan adı. Hepsi "true" olmak zorundadır (fail-closed).
_FLAGS: tuple[tuple[str, str], ...] = (
    ("own_account", "own_account"),
    ("own_keys", "own_keys"),
    ("no_signal_subscription", "no_signal_subscription"),
    ("no_cloud_api_keys", "no_cloud_api_keys"),
    ("binance_tr_only", "binance_tr_only"),
    ("no_leverage", "no_leverage"),
    ("no_withdraw_permission", "no_withdraw_permission"),
    ("no_third_party_exe", "no_third_party_exe"),
    ("human_approval_required", "human_approval_required"),
    ("weekly_human_review", "weekly_human_review"),
)

_SCAN_DIRS = ("ui", "app_pages", "research")

# Bu dosyalar YASAKLI desenleri engellemek/teşhis etmek için tutar; çağrı değildir.
_EXEMPT_ALL = frozenset({
    "ui/order_gate.py",   # merkezi emir kapısı — yasaklı path tabloları (blocklist)
    "ui/compliance.py",   # bu tarayıcının desen tablosu
})
# Herkese açık, anahtarsız GET time/ticker/probe — emir ve para hareketi yok.
_EXEMPT_MARKET_PROBE = frozenset({"ui/exchange_probe.py"})

_HOST = re.compile(r"api\.binance\.(?:com|me)", re.IGNORECASE)
_BTCUSDT = re.compile(r"\bBTCUSDT\b")
_ORDER_CTX = re.compile(
    r"/api/v3/order|/open/v1/order|/v3/order|/v2/order|/orders?\b|"
    r"newOrder|side\s*=\s*['\"]?(BUY|SELL)|\bPOST\b", re.IGNORECASE)
_BTC_ORDER = re.compile(
    r"\bBTCUSDT\b.*(?:side\s*=|order|qty\s*=|quantity\s*=)", re.IGNORECASE)
_FUND = re.compile(
    r"\.withdraw\s*\(|\.transfer\s*\(|\bwithdraw\s*\(|\btransfer\s*\(|"
    r"['\"]/(?:withdraw|withdrawal|transfer|payout|payment)['\"]", re.IGNORECASE)
_FUND_SAFE = re.compile(
    r"can_?withdraw|withdraw_permission|withdrawPermission|#|//", re.IGNORECASE)
_LEVERAGE = re.compile(
    r"/fapi/|/dapi/|/futures/|set_?leverage\s*\(|setLeverage\s*\(|"
    r"\bleverage\s*=|margin_?type\s*=|positionSide|cross_margin|"
    r"isolated_margin|hedge_mode", re.IGNORECASE)
_LEVERAGE_SAFE = re.compile(
    r"futures\s+YOK|spot\s+long.only|short/futures|gelecek futures|"
    r"kaldıraç\s+YOK|no leverage|leverage\s*[:=]\s*(?:false|0)", re.IGNORECASE)
_SIGNAL_SUB = re.compile(
    r"^\s*(?:from|import)\s+.*(?:telegram[_-]?signal|signal[_-]?sub|signalsub|"
    r"paid[_-]?signal|tradingview[_-]?signal|signal[_-]?provider)", re.IGNORECASE)

_REASONS = {
    "GLOBAL_BINANCE_ORDER": "global Binance emir yolu / BTCUSDT emir sembolü",
    "WITHDRAW_TRANSFER_API": "para çekme / transfer API çağrısı",
    "LEVERAGE_FUTURES": "kaldıraç / futures / marjin kullanımı",
    "SIGNAL_SUBSCRIPTION_IMPORT": "harici sinyal aboneliği importu",
}


def _read_cfg(path: Path | None = None) -> dict[str, Any]:
    """config.yaml'i güvenli oku; hata/bozuk dosyada {} (fail-closed)."""
    try:
        raw = (path or CONFIG_PATH).read_text(encoding="utf-8")
        data = yaml.safe_load(raw) or {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def status(path: Path | None = None) -> dict[str, Any]:
    """Bölüm 2 bayrakları + all_ok + kısa ihlal listesi (sır içermez)."""
    cfg = _read_cfg(path)

    def _section(name: str) -> dict[str, Any]:
        value = cfg.get(name) or {}
        return value if isinstance(value, dict) else {}

    comp = _section("compliance")
    sec = _section("security")
    trading = _section("trading")
    binance = _section("binance")

    flags = {name: bool(comp.get(key, False)) for name, key in _FLAGS}

    # Çapraz doğrulama: başka bir blok kuralı açıkça ihlal ederse bayrağı düşür.
    if bool(sec.get("withdraw_permission", False)):
        flags["no_withdraw_permission"] = False
    if (str(trading.get("data_source", "binance_tr")).lower() != "binance_tr"
            or bool(binance.get("enabled", False))):
        flags["binance_tr_only"] = False
    if any(bool(trading.get(key, False)) for key in ("leverage", "futures", "margin")):
        flags["no_leverage"] = False

    violations = [f"{name}=false" for name, ok in flags.items() if not ok]
    return {**flags, "all_ok": not violations, "violations": violations}


def _code_lines(text: str) -> Iterator[tuple[int, str]]:
    """Yorum/docstring dışındaki kod satırları (1-tabanlı satır no)."""
    docstring: str | None = None
    for no, raw in enumerate(text.splitlines(), 1):
        stripped = raw.strip()
        if docstring:
            if docstring in stripped:
                docstring = None
            continue
        quote = next((q for q in ('"""', "'''") if q in stripped), None)
        if quote:
            after = stripped.split(quote, 1)[1]
            if quote not in after:
                docstring = quote
            continue
        if not stripped or stripped.startswith("#"):
            continue
        yield no, raw


def _exempt(rel: str, pattern: str) -> bool:
    if rel in _EXEMPT_ALL:
        return True
    return bool(rel in _EXEMPT_MARKET_PROBE and pattern == "GLOBAL_BINANCE_ORDER")


def source_scan(root: Path | str | None = None) -> dict[str, Any]:
    """Yasaklı desenleri tara; bulgular ``file:line`` + sabit sebep taşır.

    Anahtar/host yalnızca emir bağlamıyla birlikteyse ihlal sayılır; salt
    market-data/klines/ticker GET'leri ve teşhis araçları izinlidir.
    ``root`` verilirse izole bir ağaç taranabilir (testler için).
    """
    base = Path(root).resolve() if root else ROOT
    files: list[Path] = []
    for name in _SCAN_DIRS:
        folder = base / name
        if folder.is_dir():
            files.extend(sorted(folder.rglob("*.py")))
    files.extend(sorted(base.glob("*.py")))

    findings: list[dict[str, Any]] = []
    for path in files:
        try:
            rel = path.relative_to(base).as_posix()
        except ValueError:
            rel = path.name
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for no, line in _code_lines(text):
            hits = (
                ("GLOBAL_BINANCE_ORDER",
                 bool((_HOST.search(line) or _BTCUSDT.search(line))
                      and (_ORDER_CTX.search(line) or _BTC_ORDER.search(line)))),
                ("WITHDRAW_TRANSFER_API",
                 bool(_FUND.search(line)) and not bool(_FUND_SAFE.search(line))),
                ("LEVERAGE_FUTURES",
                 bool(_LEVERAGE.search(line)) and not bool(_LEVERAGE_SAFE.search(line))),
                ("SIGNAL_SUBSCRIPTION_IMPORT", bool(_SIGNAL_SUB.match(line))),
            )
            for pattern, hit in hits:
                if hit and not _exempt(rel, pattern):
                    findings.append({
                        "where": f"{rel}:{no}",
                        "file": rel,
                        "line": no,
                        "pattern": pattern,
                        "reason": _REASONS[pattern],
                    })

    return {
        "ok": not findings,
        "count": len(findings),
        "files_scanned": len(files),
        "findings": findings[:200],
    }


def _log(msg: str) -> None:
    """Yalnızca durum mesajı; ihlal metni dışında veri/sır taşımaz."""
    try:
        from ui import autonomous_ops
        autonomous_ops._log(msg[:400])
    except Exception:
        pass


def halt_on_violation(
    violation: str | None = None,
    *,
    config_path: Path | None = None,
    live_requested: bool | None = None,
    halt: Any | None = None,
) -> dict[str, Any]:
    """F5: ihlal varsa ve canlı istenmişse HALT, paper'da yalnızca log.

    ``kill_switch`` modülü yalnızca gerçekten durdurma gerektiğinde içe
    aktarılır (lazy). Yazılı ihlal verilmezse mevcut uyumluluk ve geçiş
    kapılarının ihlal listeleri birleştirilir. Hiçbir dosyaya yazmaz;
    kill_switch.halt dışında hiçbir yan etki üretmez.
    """
    cfg = _read_cfg(config_path)
    trading = cfg.get("trading") or {}
    if live_requested is None:
        live_requested = bool(trading.get("live", False)) if isinstance(trading, dict) else False

    if violation is None:
        texts = [str(x) for x in (status(config_path).get("violations") or [])]
        try:
            from ui import live_transition
            texts += [str(x) for x in
                      (live_transition.status(config_path).get("violations") or [])]
        except Exception:
            pass
        text = "; ".join(t for t in texts if t)
    else:
        text = str(violation).strip()

    present = bool(text)
    result: dict[str, Any] = {
        "present": present,
        "violation": text[:200],
        "live_requested": bool(live_requested),
        "action": "none",
        "halted": False,
        "reason": "",
    }
    if not present:
        result["reason"] = "ihlal yok — işlem yapılmadı"
        return result

    if not live_requested:
        _log(f"UYUMLULUK İHLALİ (PAPER — canlı istenmedi): {text[:200]}")
        result.update(action="log_only", reason="paper modu: yalnızca log, HALT yok")
        return result

    # Lazy import: yalnızca gerçek bir ihlal + canlı talebi varsa durdurma çağrısı.
    if halt is None:
        from ui import kill_switch
        halt = kill_switch.halt
    outcome = halt("compliance_violation")
    halted = bool(outcome.get("halted", True)) if isinstance(outcome, dict) else True
    result.update(action="halt", halted=halted, reason="canlı talep + ihlal: compliance HALT")
    return result
