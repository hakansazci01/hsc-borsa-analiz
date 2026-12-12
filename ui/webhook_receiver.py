"""TRADINGVIEW WEBHOOK ALICISI — sinyal kaydı, EMİR YOK (fail-closed).

TradingView alert'leri (veya herhangi bir HTTP istemcisi) POST ile buraya
düşer; sembol/yön/fiyat ayrıştırılır ve ``users/webhook_signals.jsonl``
defterine "sinyal" olarak yazılır. Bu modül emir GÖNDERMEZ: canlı emir yolu
merkezi kapıya (``ui.order_gate`` / ``ui.otonom_yetki``) aittir ve webhook
sinyali tek başına yetki üretmez (kayıt her zaman NO-GO).

Güvenlik:
- Varsayılan dinleme yalnızca 127.0.0.1; dış adres ``HSC_WEBHOOK_HOST``
  ortam değişkeniyle bilinçli olarak açılır (tünel/proxy: docs/WEBHOOK_KURULUM.md).
- Sır zorunlu: ortam değişkeni ``HSC_WEBHOOK_SECRET`` ya da
  ``users/webhook_secret`` dosyası. İkisi de yoksa tüm istekler 403 reddedilir.
- Sır asla loglanmaz/deftere yazılmaz; gövde boyutu 64 KB ile sınırlıdır.

TradingView alert mesajı örneği (JSON):
    {"secret": "<gizli>", "symbol": "{{ticker}}", "side": "buy",
     "price": {{close}}}

Alıcı, ``ui.tr_runner`` kalıcı motoru içinde bir thread olarak başlar
(ayrı süreç YOK — tek başlatıcı kuralı korunur). Kapatmak için:
``HSC_WEBHOOK_PORT=0`` ortam değişkeni.
"""
from __future__ import annotations

import hmac
import json
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

from ui import auth, state_store
from ui import webhook_idempotency as idem

HOST = "127.0.0.1"
DEFAULT_PORT = 8787
MAX_BODY_BYTES = 65_536
PATHS = {"/webhook", "/alert", "/tradingview"}
SECRET_ENV = "HSC_WEBHOOK_SECRET"
_PORT_ENV = "HSC_WEBHOOK_PORT"

_LOCK = threading.Lock()
_SERVER: ThreadingHTTPServer | None = None
_THREAD: threading.Thread | None = None
_PORT: int | None = None
_HOST: str = HOST
_OFFSET = 0


# --------------------------------------------------------------------- yollar
def _queue_path():
    return auth.USERS_DIR / "webhook_signals.jsonl"


def _state_path():
    return auth.USERS_DIR / "webhook_state.json"


def _secret_path():
    return auth.USERS_DIR / "webhook_secret"


def _expected_secret() -> str:
    env = str(os.environ.get(SECRET_ENV) or "").strip()
    if env:
        return env
    try:
        text = _secret_path().read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return text.splitlines()[0].strip() if text else ""


def secret_configured() -> bool:
    return bool(_expected_secret())


# --------------------------------------------------------------------- ayrıştırma
_SYMBOL_KEYS = ("symbol", "ticker", "pair", "t", "s")
_SIDE_KEYS = ("side", "action", "order", "signal", "direction", "type")
_PRICE_KEYS = ("price", "close", "p", "entry", "last")


def normalize_symbol(raw: Any) -> str:
    """TradingView sembolünü sistem sembolüne çevirir.

    ``BINANCE:BTCUSDT`` -> ``BTC_TRY`` · ``BTCUSDT`` -> ``BTC_TRY`` ·
    ``BTC_TRY`` korunur · düz BIST kodu (``THYAO``) olduğu gibi kalır.
    """
    s = str(raw or "").strip().upper()
    if ":" in s:
        s = s.split(":", 1)[1]
    s = s.replace("/", "").replace("-", "").replace(" ", "")
    if s.endswith("USDT") and len(s) > 4:
        return s[:-4] + "_TRY"
    if s.endswith("_TRY"):
        return s
    if s.endswith("TRY") and len(s) > 3:
        return s[:-3] + "_TRY"
    return s


def _norm_side(raw: Any) -> str:
    v = str(raw or "").strip().lower()
    if v in ("buy", "long", "b", "al", "alis", "alım", "longbuy") or "long" in v:
        return "LONG"
    if v in ("sell", "short", "s", "sat", "satis", "satış", "shortsell") or "short" in v:
        return "SHORT"
    if v.startswith("buy") or v.startswith("al"):
        return "LONG"
    if v.startswith("sell") or v.startswith("sat"):
        return "SHORT"
    return ""


def _norm_price(raw: Any) -> float | None:
    try:
        v = float(raw)
    except (TypeError, ValueError):
        return None
    return v if v == v and v > 0 and v != float("inf") else None


def _known_symbol(symbol: str) -> bool:
    try:
        from ui import tr_scalper

        return symbol in set(tr_scalper.SYMBOLS)
    except Exception:
        return False


def parse_payload(body: Any) -> dict[str, Any]:
    """JSON dict ya da düz metni {ok, symbol, side, price, reason} yapar."""
    data: dict[str, Any] = {}
    if isinstance(body, dict):
        data = body
    elif isinstance(body, (bytes, str)):
        text = body.decode("utf-8", "replace") if isinstance(body, bytes) else body
        text = text.strip()
        if text.startswith("{"):
            try:
                parsed = json.loads(text)
                data = parsed if isinstance(parsed, dict) else {}
            except (ValueError, TypeError):
                data = {}
        if not data:
            m_sym = re.search(r"\b([A-Z0-9]{2,15}(?:USDT|_TRY|TRY)?)\b", text.upper())
            m_side = re.search(r"\b(BUY|SELL|LONG|SHORT|AL|SAT)\b", text.upper())
            data = {
                "symbol": m_sym.group(1) if m_sym else "",
                "side": m_side.group(1) if m_side else "",
            }
    raw_symbol = next((data.get(k) for k in _SYMBOL_KEYS if data.get(k)), "")
    raw_side = next((data.get(k) for k in _SIDE_KEYS if data.get(k)), "")
    raw_price = next((data.get(k) for k in _PRICE_KEYS if data.get(k) is not None), None)
    symbol = normalize_symbol(raw_symbol)
    side = _norm_side(raw_side)
    price = _norm_price(raw_price)
    if not re.fullmatch(r"[A-Z0-9_]{2,20}", symbol or ""):
        return {"ok": False, "symbol": symbol, "side": side, "price": price,
                "reason": "sembol_okunamadi"}
    if side not in ("LONG", "SHORT"):
        return {"ok": False, "symbol": symbol, "side": side, "price": price,
                "reason": "yon_okunamadi"}
    return {"ok": True, "symbol": symbol, "side": side, "price": price,
            "reason": "", "kapsam_disi": not _known_symbol(symbol)}


def authorize(payload: Any, headers: Any = None, query: Any = None) -> bool:
    """Sır eşleşmesi (sabit zamanlı). Sır yapılandırılmamışsa False."""
    expected = _expected_secret()
    if not expected:
        return False
    provided = ""
    if headers is not None:
        try:
            provided = str(headers.get("X-Hsc-Secret") or headers.get("X-HSC-Secret") or "")
        except Exception:
            provided = ""
    if not provided and isinstance(query, dict):
        vals = query.get("secret") or []
        provided = str(vals[0]) if vals else ""
    if not provided and isinstance(payload, dict):
        for key in ("secret", "passphrase", "token"):
            if payload.get(key):
                provided = str(payload[key])
                break
    return bool(provided) and hmac.compare_digest(str(provided).strip(), expected)


# --------------------------------------------------------------------- kayıt
def _update_state(**changes: Any) -> dict[str, Any]:
    path = _state_path()
    cur = state_store.read_json(path, default={})
    if not isinstance(cur, dict):
        cur = {}
    cur.update(changes)
    cur["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    state_store.atomic_write_json(path, cur)
    return cur


def record_signal(parsed: dict[str, Any]) -> dict[str, Any]:
    """Sinyali deftere + duruma yazar. Emir YOK; kayıt her zaman NO-GO."""
    row = {
        "ts": time.time(),
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "source": "webhook",
        "symbol": parsed.get("symbol", ""),
        "side": parsed.get("side", ""),
        "price": parsed.get("price"),
        "kapsam_disi": bool(parsed.get("kapsam_disi")),
        "verdict": "NO-GO",
        "live_allowed": False,
        "note": "webhook sinyali kaydı; emir gönderilmez, yetki üretmez",
    }
    with _LOCK:
        state_store.append_jsonl(_queue_path(), row)
        cur = state_store.read_json(_state_path(), default={})
        if not isinstance(cur, dict):
            cur = {}
        _update_state(
            count=int(cur.get("count") or 0) + 1,
            accepted=int(cur.get("accepted") or 0) + 1,
            last_at=row["at"],
            last_signal={k: row[k] for k in ("symbol", "side", "price", "at")},
        )
    try:
        state_store.audit("WEBHOOK_SIGNAL", {
            "symbol": row["symbol"], "side": row["side"], "verdict": "NO-GO"})
    except Exception:
        pass
    return row


def _bump_rejected() -> None:
    with _LOCK:
        cur = state_store.read_json(_state_path(), default={})
        if not isinstance(cur, dict):
            cur = {}
        _update_state(rejected=int(cur.get("rejected") or 0) + 1)


def status() -> dict[str, Any]:
    cur = state_store.read_json(_state_path(), default={})
    if not isinstance(cur, dict):
        cur = {}
    return {
        "running": bool(_THREAD is not None and _THREAD.is_alive()),
        "host": _HOST,
        "external": _HOST not in ("127.0.0.1", "::1", "localhost"),
        "port": _PORT,
        "secret_configured": secret_configured(),
        "count": int(cur.get("count") or 0),
        "accepted": int(cur.get("accepted") or 0),
        "rejected": int(cur.get("rejected") or 0),
        "last_at": cur.get("last_at"),
        "last_signal": cur.get("last_signal"),
        "verdict": "NO-GO",
        "live_allowed": False,
    }


def poll_lines() -> list[str]:
    """Defterdeki yeni sinyalleri günlük satırlarına çevirir (tr_runner)."""
    global _OFFSET
    path = _queue_path()
    try:
        size = path.stat().st_size
    except OSError:
        return []
    with _LOCK:
        if size < _OFFSET:  # dosya sıfırlandı/döndü
            _OFFSET = 0
        if size == _OFFSET:
            return []
        start = _OFFSET
        _OFFSET = size
    try:
        with path.open("rb") as fh:
            fh.seek(start)
            chunk = fh.read(min(size - start, 1_048_576))
    except OSError:
        return []
    lines: list[str] = []
    for raw in chunk.decode("utf-8", "replace").splitlines():
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except (ValueError, TypeError):
            continue
        lines.append(
            f"WEBHOOK sinyal: {row.get('symbol', '?')} {row.get('side', '?')}"
            f" · kayıt (emir yok, NO-GO)")
        if len(lines) >= 10:
            break
    return lines


# --------------------------------------------------------------------- HTTP sunucu
class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003 - stdlib imzası
        return

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - stdlib imzası
        path = urlsplit(self.path).path
        if path == "/health":
            self._send_json(200, {"ok": True, **status()})
        elif path in PATHS:
            self._send_json(405, {"ok": False, "error": "POST gerekli"})
        else:
            self._send_json(404, {"ok": False, "error": "bulunamadı"})

    def do_POST(self) -> None:  # noqa: N802 - stdlib imzası
        parts = urlsplit(self.path)
        if parts.path not in PATHS:
            self._send_json(404, {"ok": False, "error": "bulunamadı"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length < 0 or length > MAX_BODY_BYTES:
            self._send_json(413, {"ok": False, "error": "govde_buyuk"})
            return
        body = self.rfile.read(length) if length else b""
        query = parse_qs(parts.query)
        payload_obj: Any = None
        try:
            payload_obj = json.loads(body.decode("utf-8", "replace")) if body else {}
        except (ValueError, TypeError):
            payload_obj = None
        if not authorize(payload_obj if isinstance(payload_obj, dict) else {},
                         headers=self.headers, query=query):
            _bump_rejected()
            self._send_json(403, {"ok": False, "error": "yetkisiz"})
            return
        parsed = parse_payload(payload_obj if isinstance(payload_obj, dict) else body)
        if not parsed.get("ok"):
            self._send_json(400, {"ok": False, "error": parsed.get("reason", "gecersiz")})
            return
        # Aynı alert iki kez işlenmesin (id ya da içerik hash'i).
        govde_anahtar: Any = payload_obj if isinstance(payload_obj, dict) else {
            "symbol": parsed.get("symbol"), "side": parsed.get("side"),
            "price": parsed.get("price")}
        alert_id = (govde_anahtar.get("id") or govde_anahtar.get("alert_id")
                    if isinstance(govde_anahtar, dict) else None)
        kontrol = idem.check(str(alert_id) if alert_id else None, govde_anahtar)
        if kontrol.get("duplicate"):
            self._send_json(200, {"ok": True, "duplicate": True, "verdict": "NO-GO",
                                  "live_allowed": False, "symbol": parsed.get("symbol"),
                                  "side": parsed.get("side")})
            return
        row = record_signal(parsed)
        self._send_json(200, {"ok": True, "verdict": "NO-GO", "live_allowed": False,
                              "symbol": row["symbol"], "side": row["side"],
                              "at": row["at"]})


def _resolve_host(host: str | None = None) -> str:
    """Dinleme adresi: parametre > HSC_WEBHOOK_HOST > 127.0.0.1 (yerel).

    Dış adres (örn. 0.0.0.0) yalnızca bilinçli ayarda kullanılır; sır yine
    zorunludur. Tünel/proxy kurulumu docs/WEBHOOK_KURULUM.md içindedir.
    """
    if host:
        return str(host).strip() or HOST
    env = str(os.environ.get("HSC_WEBHOOK_HOST") or "").strip()
    return env or HOST


def start(port: int | None = None, host: str | None = None) -> dict[str, Any]:
    """Alıcıyı thread olarak başlatır (idempotent). ``port=0`` ortamda kapalı."""
    global _SERVER, _THREAD, _PORT, _HOST
    if _THREAD is not None and _THREAD.is_alive():
        return status()
    resolved_host = _resolve_host(host)
    resolved: int
    if port is not None:
        resolved = int(port)
    else:
        raw = str(os.environ.get(_PORT_ENV) or "").strip()
        if raw == "0":
            return {"running": False, "disabled": True, "host": resolved_host,
                    "port": None,
                    "secret_configured": secret_configured(), "verdict": "NO-GO",
                    "live_allowed": False}
        try:
            resolved = int(raw) if raw else DEFAULT_PORT
        except ValueError:
            resolved = DEFAULT_PORT
    server = _Server((resolved_host, resolved), _Handler)
    _SERVER = server
    _HOST = resolved_host
    _PORT = int(server.server_address[1])
    thread = threading.Thread(target=server.serve_forever, name="webhook-receiver",
                              daemon=True)
    thread.start()
    _THREAD = thread
    return status()


def stop() -> None:
    global _SERVER, _THREAD, _PORT, _HOST
    if _SERVER is not None:
        try:
            _SERVER.shutdown()
            _SERVER.server_close()
        except Exception:
            pass
    _SERVER = None
    _THREAD = None
    _PORT = None
    _HOST = HOST


if __name__ == "__main__":
    sonuc = start()
    print(json.dumps(sonuc, ensure_ascii=False, indent=2))
