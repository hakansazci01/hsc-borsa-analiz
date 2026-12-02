"""
MERKEZİ STATE / LOG / DENETİM KATMANI — MUST-HAVE Bölüm 11.

Tek kaynak kuralları:
  * Tüm kritik `users/*.json` yazımları atomiktir (mkstemp + fsync + os.replace).
    Yarım yazılmış JSON, çökme sonrası bozuk state veya "eski dosya + yeni dosya"
    ikilisi olmaz.
  * Eklemeli kayıtlar (audit, olay logları) yalnızca APPEND + FSYNC ile yazılır;
    geçmiş satırlar asla değiştirilmez.
  * `locked_json` süreçler ARASI dosya kilidiyle okuma-değiştirme-yazma sağlar
    (fcntl → msvcrt → O_EXCL fallback).
  * `central_position_count` / `reserve_position` / `release_position` TÜM
    motorlar için TEK pozisyon sayacıdır; motor başına ayrı sayaç yoktur.
  * `audit` gizli ve finansal alanları maskeler. HARD RULES: emir YOK,
    ağ çağrısı YOK, secret/bakiye/K-Z/emir no/adet log'a YAZILMAZ.

Bu modül saf yerel dosya I/O'sudur; borsa/broker/API çağrısı içermez.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Iterator

from ui import auth

# ------------------------------------------------------------------ sabitler
COUNTER_FILE = "central_position_counter.json"   # auth.USERS_DIR altında, tek sayaç
AUDIT_FILE = "hsc_audit.jsonl"                   # eklemeli denetim kaydı
MAX_OPEN_POSITIONS = 2                           # smart_basket.MAX_POSITIONS ile aynı

REDACTED = "[REDACTED]"

# Anahtar adına göre maskelenecek alanlar (Türkçe + İngilizce, büyük/küçük duyarsız).
_SENSITIVE_KEYS = frozenset({
    # gizli / kimlik bilgisi
    "api_key", "apikey", "api_keys", "api_secret", "secret", "secrets",
    "secret_key", "token", "access_token", "refresh_token", "password",
    "passwd", "pwd", "passphrase", "private_key", "authorization", "auth",
    "credential", "credentials", "mnemonic", "seed", "cookie", "session",
    "otp", "2fa", "pin", "signature", "hmac", "anahtar", "api_anahtari",
    "sifre", "şifre", "parola", "gizli", "kimlik_bilgisi",
    # finansal / emir detayı
    "balance", "available_balance", "portfolio_balance", "balance_try",
    "pnl", "p_l", "net_pnl", "gross_pnl", "profit", "loss", "net", "net_kar_zarar",
    "order_id", "orderid", "order_no", "client_order_id", "emir_no", "emir_id",
    "qty", "quantity", "amount", "size", "notional", "volume", "adet", "tutar",
    "price", "entry", "exit", "avg_entry", "cost", "fee", "commission",
    "fiyat", "maliyet", "komisyon", "bakiye", "kar", "zarar", "sermaye",
    "equity", "wallet", "cash", "capital", "try_amount", "usdt_amount",
    "target", "stop", "stop_price", "take_profit", "stop_loss",
})

# Alt dizilere göre maskeleme (ör. "binance_api_key_main", "order_123_id").
_SENSITIVE_FRAGMENTS = (
    "api_key", "apikey", "secret", "token", "password", "passphrase",
    "private_key", "credential", "authorization", "mnemonic",
    "order_id", "orderid", "emir_no", "net_pnl", "net_kar_zarar",
    "balance", "bakiye", "sifre", "şifre", "anahtar", "commission",
    "komisyon", "quantity", "qty", "adet",
)

# Değer içinde görülen gizli desenleri de yakala (anahtar adı-neutral olsa bile).
_SHAPE_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9_-]{6,}", re.IGNORECASE),
    re.compile(r"Bearer\s+\S+", re.IGNORECASE),
    re.compile(r"(?i)\b(api[_ -]?key|secret|token|password|passphrase)\s*[:=]\s*\S+"),
)
# Serbest metinde para/ifade sızıntısı (ör. "1234.56 TL", "₺1.234,56").
_MONEY_PATTERNS = (
    re.compile(r"₺\s*[\d.,]+"),
    re.compile(r"\b[\d][\d.,]*\s*(?:TL|TRY|USDT|BTC|ETH)\b", re.IGNORECASE),
)

_CONTROL = re.compile(r"[\x00-\x1f\x7f]+")

_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


# ------------------------------------------------------------------ yardımcı
def _thread_lock_for(path: Path) -> threading.RLock:
    key = str(path.resolve())
    with _LOCKS_GUARD:
        if key not in _LOCKS:
            _LOCKS[key] = threading.RLock()
        return _LOCKS[key]


def _counter_path() -> Path:
    """Sayaç yolu HER ÇAĞRIDA auth.USERS_DIR'den türetilir (test sandbox'u)."""
    return auth.USERS_DIR / COUNTER_FILE


def _audit_path() -> Path:
    return auth.USERS_DIR / AUDIT_FILE


def _fsync_dir(directory: Path) -> None:
    """Dizin girişini de senkronize et (Windows'ta desteklenmiyorsa yok say)."""
    try:
        fd = os.open(str(directory), os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(fd)
    except OSError:
        pass
    finally:
        os.close(fd)


# ------------------------------------------------------------- atomik yazım
def atomic_write_json(path: Path, data: Any) -> Path:
    """JSON'u geçici dosyaya yazıp fsync + os.replace ile atomik olarak değiştirir.

    Var olan dosya hiçbir zaman kısmen yazılmaz; okuyucu ya eski ya yeni
    sürümü görür. Hata durumunda geçici dosya temizlenir, orijinal dokunulmaz.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.",
                               suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2, default=str)
            fh.flush()
            os.fsync(fh.fileno())
        # Windows'ta başka bir süreç dosyayı kısa süre açık tutuyorsa
        # os.replace geçici PermissionError verir — kayıpsız retry.
        for attempt in range(20):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == 19:
                    raise
                time.sleep(0.01)
        _fsync_dir(path.parent)
        return path
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def read_json(path: Path, default: Any = None) -> Any:
    """JSON oku; dosya yoksa/bozuksa `default` döner (istisna fırlatmaz)."""
    try:
        parsed = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default
    return parsed if parsed is not None else default


# --------------------------------------------------------------- dosya kilidi
@contextlib.contextmanager
def _exclusive_lock(path: Path, timeout: float = 10.0) -> Iterator[None]:
    """O_EXCL tabanlı atomik kilit (fcntl/msvcrt yoksa son çare)."""
    deadline = time.monotonic() + timeout
    fd: int | None = None
    while fd is None:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            try:
                stale = time.time() - path.stat().st_mtime > 60.0
            except OSError:
                stale = False
            if stale:
                try:
                    path.unlink()
                except OSError:
                    pass
            if time.monotonic() >= deadline:
                raise TimeoutError(f"kilit alınamadı: {path}")
            time.sleep(0.01)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(str(os.getpid()))
        yield
    finally:
        try:
            path.unlink()
        except OSError:
            pass


@contextlib.contextmanager
def _file_lock(path: Path, timeout: float = 10.0) -> Iterator[None]:
    """Süreçler arası kilit: fcntl.flock → msvcrt.locking → O_EXCL."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _thread_lock_for(path):
        if os.name != "nt":
            try:
                import fcntl  # type: ignore[import-not-found]
            except ImportError:
                pass
            else:
                with path.open("a+b") as fh:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                    try:
                        yield
                    finally:
                        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                return
        else:
            try:
                import msvcrt  # type: ignore[import-not-found]
            except ImportError:
                pass
            else:
                with path.open("a+b") as fh:
                    if fh.tell() == 0:
                        fh.write(b"0")
                        fh.flush()
                    fh.seek(0)
                    deadline = time.monotonic() + timeout
                    while True:
                        try:
                            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                            break
                        except OSError:
                            if time.monotonic() >= deadline:
                                raise TimeoutError(f"kilit alınamadı: {path}")
                            time.sleep(0.01)
                    try:
                        yield
                    finally:
                        try:
                            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                        except OSError:
                            pass
                return
        with _exclusive_lock(path, timeout):
            yield


@contextlib.contextmanager
def locked_json(path: Path) -> Iterator[dict[str, Any]]:
    """Kilit altında `dict` oku/değiştir; blok çıkışında atomik yaz.

        with locked_json(p) as d:
            d["sayac"] = d.get("sayac", 0) + 1

    Kilit dosyası `<path>.lock`'tır. Çoklu süreç/thread kaybı olmaz.
    """
    path = Path(path)
    with _file_lock(path.with_name(path.name + ".lock")):
        data = read_json(path, default={})
        if not isinstance(data, dict):
            data = {}
        yield data
        atomic_write_json(path, data)


# ------------------------------------------------------------- append-only
def _clean(value: Any, depth: int = 0) -> Any:
    """Satır enjeksiyonunu engelle, derinliği sınırla (append_jsonl/audit ortak)."""
    if depth > 5:
        return "[depth-limit]"
    if isinstance(value, str):
        return _CONTROL.sub(" ", value)[:2000]
    if isinstance(value, dict):
        return {str(k)[:100]: _clean(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v, depth + 1) for v in value[:100]]
    return value


def append_jsonl(path: Path, row: dict[str, Any]) -> Path:
    """Tek JSON satırı EKLE (asla overwrite) + flush + fsync.

    Satır sonu `\n` garantidir; okuyucu eksik/yarım satır görmez.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(_clean(row), ensure_ascii=False, default=str) + "\n"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(line)
        fh.flush()
        os.fsync(fh.fileno())
    return path


# ------------------------------------------------------------------- maskele
def _is_sensitive_key(key: Any) -> bool:
    k = str(key).strip().lower().replace("-", "_").replace(" ", "_")
    if k in _SENSITIVE_KEYS:
        return True
    return any(frag in k for frag in _SENSITIVE_FRAGMENTS)


def _scrub_text(value: str) -> str:
    for pattern in _SHAPE_PATTERNS:
        value = pattern.sub(REDACTED, value)
    for pattern in _MONEY_PATTERNS:
        value = pattern.sub(REDACTED, value)
    return value


def mask_payload(payload: Any, depth: int = 0) -> Any:
    """Gizli/finansal alanları ve metin içi sızıntıları maskeler.

    Denetim kaydında yalnızca durum bilgisi kalır: sembol, karar, gerekçe,
    kaynak, olay türü. Bakiye / K-Z / emir no / adet / API anahtarı ASLA kalmaz.
    """
    if depth > 5:
        return "[depth-limit]"
    if isinstance(payload, dict):
        out: dict[str, Any] = {}
        for key, value in payload.items():
            if _is_sensitive_key(key):
                out[str(key)[:100]] = REDACTED
            else:
                out[str(key)[:100]] = mask_payload(value, depth + 1)
        return out
    if isinstance(payload, (list, tuple)):
        return [mask_payload(v, depth + 1) for v in payload[:100]]
    if isinstance(payload, str):
        return _scrub_text(_CONTROL.sub(" ", payload))
    return payload


def audit(event: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Olayı maskelenmiş olarak merkezi JSONL denetim kaydına EKLER.

    Kullanım: audit("SIGNAL", {"symbol": "BTC_TRY", "decision": "AL"})
    Dönen satır, çağrıcının test/edilebilmesidir; dosya her zaman append-only'dir.
    """
    row = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "event": _scrub_text(str(event)[:100]),
        "payload": mask_payload(payload or {}),
    }
    try:
        append_jsonl(_audit_path(), row)
    except OSError:
        # Denetim hatası iş mantığını ASLA durdurmaz (best-effort).
        pass
    return row


# ---------------------------------------------------- TEK merkezi pozisyon sayacı
def central_position_count() -> int:
    """TÜM motorların açık pozisyon sayısı (tek kaynak)."""
    path = _counter_path()
    with _file_lock(path.with_name(path.name + ".lock")):
        data = read_json(path, default={})
        try:
            count = int(data.get("count", 0)) if isinstance(data, dict) else 0
        except (TypeError, ValueError):
            count = 0
        return max(0, count)


def reserve_position(symbol: str) -> bool:
    """Pozisyon rezerve et. Limit doluysa False, aynı sembol tekrarı True.

    Sembol bazlı tutar ki satışta `release_position(symbol)` kesin düşüş sağlar;
    `count` her zaman `symbols` uzunluğundan türetilir (sayaç kayması olmaz).
    """
    path = _counter_path()
    sym = str(symbol).strip().upper()
    ok = False
    new_count = 0
    with locked_json(path) as data:
        symbols = [str(s).strip().upper() for s in data.get("symbols", []) if str(s).strip()]
        if sym in symbols:
            ok, new_count = True, len(symbols)
        elif len(symbols) >= MAX_OPEN_POSITIONS:
            ok, new_count = False, len(symbols)
        else:
            symbols.append(sym)
            data["symbols"] = symbols
            data["count"] = len(symbols)
            data["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            ok, new_count = True, len(symbols)
    audit("POSITION_RESERVE", {"symbol": sym, "granted": ok, "source": "state_store",
                               "count": new_count})
    return ok


def release_position(symbol: str) -> bool:
    """Pozisyonu merkezi sayaçtan düş. Bulunamazsa False (idempotent)."""
    path = _counter_path()
    sym = str(symbol).strip().upper()
    removed = False
    new_count = 0
    with locked_json(path) as data:
        symbols = [str(s).strip().upper() for s in data.get("symbols", []) if str(s).strip()]
        if sym in symbols:
            symbols = [s for s in symbols if s != sym]
            removed = True
        data["symbols"] = symbols
        data["count"] = len(symbols)
        data["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        new_count = len(symbols)
    audit("POSITION_RELEASE", {"symbol": sym, "removed": removed,
                               "source": "state_store", "count": new_count})
    return removed
