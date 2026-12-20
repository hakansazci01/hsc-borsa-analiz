"""
Hata görünürlüğü — eklemeli (append-only) hata olay kaydı (F0.4 / F4.1 / F4.2).

Kurallar:
  * Her kayıt "ne oldu / neden oldu / ne yapıldı" üçlüsünü (what / why / action)
    ZORUNLU olarak taşır. Boş üçlü alanı kesin reddedilir (ValueError).
  * Kayıt yalnızca users/error_events.jsonl dosyasına EKLENİR; geçmiş satırlar
    asla değiştirilmez. Yol, testlerin değiştirebilmesi için `LOG_PATH` değişkeni.
  * Maskeleme `ui.state_store.audit` ile AYNI kuralları kullanır: secret, bakiye,
    Kar/Zarar, emir no, adet, fiyat, komisyon ASLA yazılmaz.
  * `summary()` 24 saat ve 7 gün pencerelerini, altı neden kategorisinin
    SIFIR değerlerini de içererek döndürür. "0" bir bilgidir.
  * Dosya yoksa / okunamıyorsa / bozuksa fail-closed: boş özet + `available=False`.

HARD RULES: gerçek emir YOK, ağ çağrısı YOK, secret/finansal değer YOK.
Bu modül saf yerel dosya I/O'sudur; borsa/broker/API çağrısı içermez.
"""

from __future__ import annotations

import json
import math
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ui import auth, state_store

# Testler monkeypatch.setattr(error_log, "LOG_PATH", tmp_path/...) ile yönlendirir.
LOG_PATH: Path = auth.USERS_DIR / "error_events.jsonl"

# Sıfır değerleri BİLE raporlanması gereken kategoriler (sabit sıra).
CATEGORIES: tuple[str, ...] = (
    "RET",
    "HALT",
    "UNKNOWN",
    "RECONCILIATION_MISMATCH",
    "HTTP_429",
    "HTTP_5XX",
)

CATEGORY_LABELS: dict[str, str] = {
    "RET": "RET (gateway/hata)",
    "HALT": "HALT",
    "UNKNOWN": "UNKNOWN",
    "RECONCILIATION_MISMATCH": "RECONCILIATION_MISMATCH",
    "HTTP_429": "HTTP_429",
    "HTTP_5XX": "HTTP_5XX",
}

_UNCATEGORIZED = "(yok)"
_RE_REASON = re.compile(r"(?<!\d)429(?!\d)")
_RE_5XX = re.compile(r"(?<!\d)5\d\d(?!\d)")
_RE_RET = re.compile(
    r"(?<![A-Z])(RET|REJECT|REJECTION|RED|REDD|GATEWAY_ERROR|GATEWAY_HATA|HATA)(?![A-Z])"
)
# state_store.mask_payload ile aynı taban + serbest metinde etiketli sayısal
# finansal değerler (ör. "order_id 987654", "qty 0.5") için ek kalkan.
_RE_LABELED_NUMBER = re.compile(
    r"\b(api[_ -]?key|secret|token|password|passphrase|order[_ -]?id|emir[_ -]?no|"
    r"client[_ -]?order[_ -]?id|balance|bakiye|pnl|net[_ -]?pnl|kar|zarar|"
    r"qty|quantity|adet|miktar|price|fiyat|fee|commission|komisyon)\b"
    r"\s*[:=]?\s*[-+]?[\d][\d.,]*",
    re.IGNORECASE,
)


# ------------------------------------------------------------------ yardımcı
def _now() -> tuple[float, str]:
    moment = datetime.now(UTC)
    return moment.timestamp(), moment.isoformat(timespec="seconds")


def _scrub(value: Any) -> str:
    """Metni state_store.audit maskeleyicisinden geçir (control char dahil).

    Ek olarak serbest metindeki etiketli sayısal finansal değerleri maskeler;
    böylece "order_id 987654" / "qty 0.5" gibi değerler de kayda girmez.
    """
    text = _RE_LABELED_NUMBER.sub(state_store.REDACTED, str(value))
    return str(state_store.mask_payload(text))


def _mask_context(payload: dict[str, Any], depth: int = 0) -> dict[str, Any]:
    """Ek bağlamı da aynı kalkanla temizle, sonra state_store ile maskele."""
    if depth > 5:
        return {"value": "[depth-limit]"}

    def clean(value: Any) -> Any:
        if isinstance(value, str):
            return _scrub(value)
        if isinstance(value, dict):
            return {str(key): clean(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [clean(item) for item in value[:100]]
        return value

    return state_store.mask_payload(clean(payload))


def _triplet(field: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            f"{field} boş olamaz: 'ne oldu / neden oldu / ne yapıldı' üçlüsü zorunludur"
        )
    cleaned = _scrub(value.strip())
    if not cleaned.strip():
        raise ValueError(f"{field} maskelendikten sonra boş kaldı")
    return cleaned


def _row_ts(row: dict[str, Any]) -> float | None:
    """Satırın epoch saniyesi; `ts` yoksa ISO `at` alanından türet."""
    raw = row.get("ts")
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        value = float(raw)
        if math.isfinite(value):
            return value
    elif isinstance(raw, str):
        try:
            value = float(raw.strip())
        except (TypeError, ValueError):
            value = None
        if value is not None and math.isfinite(value):
            return value
    at = row.get("at")
    if isinstance(at, str) and at.strip():
        try:
            moment = datetime.fromisoformat(at.strip())
        except ValueError:
            return None
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=UTC)
        return moment.timestamp()
    return None


# ------------------------------------------------------------------ yazım
def ensure_store() -> Path:
    """Kayıt dosyasını yoksa boş olarak oluşturur (sağlıklı sistemde hep var).

    Dosya yokluğu ile 'okunamıyor' ayrımı korunur: dosya bir kez oluşunca
    silinmesi/bozulması fail-closed olarak görünür (sıfırlar 'hata yok'
    anlamına gelmez). Çağıran: tr_runner açılışı.
    """
    path = Path(LOG_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.touch()
    return path


def record_error(
    event_type: str,
    reason_code: str,
    what: str,
    why: str,
    action: str,
    **context: Any,
) -> dict[str, Any]:
    """Bir hatayı üçlüsüyle birlikte append-only kayda EKLER.

    `what` = ne oldu, `why` = neden oldu, `action` = ne yapıldı.
    Üç alanın tamamı dolu olmak ZORUNDADIR; aksi halde ValueError ve dosyaya
    hiçbir şey yazılmaz. `context` state_store.audit kurallarıyla maskelenir.
    Yazma hatası yutulmaz (hata görünür olmalı): OSError çağırana iletilir.
    """
    ts, at = _now()
    row: dict[str, Any] = {
        "at": at,
        "ts": ts,
        "event_type": _scrub(str(event_type).strip()) or _UNCATEGORIZED,
        "reason_code": _scrub(str(reason_code).strip()) or _UNCATEGORIZED,
        "what": _triplet("what", what),
        "why": _triplet("why", why),
        "action": _triplet("action", action),
        "context": _mask_context(context),
    }
    state_store.append_jsonl(LOG_PATH, row)
    return row


# ------------------------------------------------------------------ okuma
def _load_events() -> tuple[bool, list[dict[str, Any]], str]:
    """(kayıt güvenilir mi, satırlar, uyarı) döndürür. Bozukluk → fail-closed."""
    path = Path(LOG_PATH)
    if not path.exists():
        return False, [], f"Hata kaydı bulunamadı: {path.name} (fail-closed)"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return False, [], f"Hata kaydı okunamadı: {type(exc).__name__} (fail-closed)"

    rows: list[dict[str, Any]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            return False, [], f"Hata kaydı bozuk, satır {lineno} (fail-closed)"
        if not isinstance(item, dict):
            return False, [], f"Hata kaydı nesne değil, satır {lineno} (fail-closed)"
        if _row_ts(item) is None:
            return False, [], f"Hata kaydında zaman yok, satır {lineno} (fail-closed)"
        rows.append(item)
    return True, rows, ""


def _categorize(row: dict[str, Any]) -> str | None:
    """event_type + reason_code kombinasyonundan tek kategori türet."""
    token = " ".join(
        str(row.get(key) or "") for key in ("event_type", "reason_code", "reason")
    ).upper()
    if "RECONCILIATION" in token or "MUTABAKAT" in token:
        return "RECONCILIATION_MISMATCH"
    if "UNKNOWN" in token or "BELIRSIZ" in token:
        return "UNKNOWN"
    if "HTTP_429" in token or _RE_REASON.search(token):
        return "HTTP_429"
    if "HTTP_5XX" in token or "5XX" in token or _RE_5XX.search(token):
        return "HTTP_5XX"
    if "HALT" in token or "DURDUR" in token:
        return "HALT"
    if _RE_RET.search(token):
        return "RET"
    return None


def _window(rows: list[dict[str, Any]], seconds: float, now_ts: float) -> dict[str, Any]:
    since = now_ts - max(0.0, float(seconds))
    selected = [row for row in rows if (ts := _row_ts(row)) is not None and ts >= since]
    counts: dict[str, int] = {name: 0 for name in CATEGORIES}
    reasons: dict[str, dict[str, int]] = {name: {} for name in CATEGORIES}
    uncategorized = 0
    for row in selected:
        category = _categorize(row)
        if category is None:
            uncategorized += 1
            continue
        counts[category] += 1
        code = str(row.get("reason_code") or "").strip() or _UNCATEGORIZED
        reasons[category][code] = reasons[category].get(code, 0) + 1
    for name in CATEGORIES:
        reasons[name] = dict(
            sorted(reasons[name].items(), key=lambda pair: (-pair[1], pair[0]))
        )
    return {
        "since_ts": since,
        "total": len(selected),
        "counts": counts,
        "reasons": reasons,
        "uncategorized": uncategorized,
    }


def son_hata() -> dict[str, Any]:
    """Son hata kaydı: zaman + maskeli kısa mesaj (yoksa 'bilinmiyor')."""
    available, rows, _warning = _load_events()
    if not available or not rows:
        return {"var": False, "zaman": "bilinmiyor", "mesaj": "bilinmiyor",
                "available": bool(available)}
    row = rows[-1]
    parca = [str(row.get("event_type") or "").strip(),
             str(row.get("what") or "").strip()]
    mesaj = _scrub(" · ".join(x for x in parca if x))[:160]
    return {"var": True, "zaman": str(row.get("at") or "bilinmiyor"),
            "mesaj": mesaj or "bilinmiyor", "available": True}


def summary(hours: int = 24, days: int = 7) -> dict[str, Any]:
    """24 saat ve 7 günlük hata özeti (neden kırılımları + sıfır satırlar).

    Kısa pencere (hours) ayrıca doğrudan `total` / `counts` / `reasons`
    anahtarlarında da sunulur; uzun pencere `windows["7d"]` altındadır.
    Kayıt yoksa / bozuksa tüm sayılar 0, `available=False` ve `warning` dolu.
    """
    available, rows, warning = _load_events()
    now_ts = time.time()
    short = _window(rows, float(hours) * 3600.0, now_ts)
    long = _window(rows, float(days) * 86400.0, now_ts)
    return {
        "available": available,
        "warning": warning,
        "generated_at": datetime.fromtimestamp(now_ts, UTC).isoformat(
            timespec="seconds"
        ),
        "hours": hours,
        "days": days,
        "windows": {"24h": short, "7d": long},
        # Kısa pencere kolay erişim için tekrarlanır (tek kaynak: _window).
        "total": short["total"],
        "counts": short["counts"],
        "reasons": short["reasons"],
        "uncategorized": short["uncategorized"],
    }
