"""
Güvenli, dönebilen JSONL günlük katmanı.

- Kullanıcıdan gelen alanlardaki satır/control karakterlerini temizler
  (log injection -> sahte kayıt engellenir)
- Her kaydı `json.dumps` ile yazar (asla f-string ile JSON kurulmaz)
- Boyut tabanlı rotasyon ve saklama sınırı uygular
- Aynı dosya için yazma kilidi kullanır (Streamlit çoklu rerun / thread)
"""

from __future__ import annotations

import json
import math
import re
import threading
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

DEFAULT_MAX_BYTES = 2_000_000   # 2 MB
DEFAULT_KEEP = 3
_MAX_FIELD = 500
_CONTROL = re.compile(r"[\x00-\x1f\x7f]+")

_LOCKS: dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(path: Path) -> threading.Lock:
    key = str(path.resolve())
    with _LOCKS_GUARD:
        if key not in _LOCKS:
            _LOCKS[key] = threading.Lock()
        return _LOCKS[key]


def sanitize(value: Any, depth: int = 0) -> Any:
    """Kaydedilecek değeri güvenli hale getirir."""
    if depth > 4:
        return "[derinlik sınırı]"
    if isinstance(value, str):
        cleaned = _CONTROL.sub(" ", value)
        cleaned = " ".join(cleaned.split())
        return cleaned[:_MAX_FIELD]
    if isinstance(value, dict):
        return {str(k)[:80]: sanitize(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize(v, depth + 1) for v in value[:50]]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def append(path: Path, record: dict[str, Any], *, max_bytes: int = DEFAULT_MAX_BYTES,
           keep: int = DEFAULT_KEEP) -> bool:
    """Tek bir JSON satırı ekler; gerekirse dosyayı döndürür.

    Disk dolu / kilitli dosya gibi OSError durumunda ÇÖKMEZ, ``False`` döner
    (çağıran karar verir; yarım satır kalırsa okuyucu onu atlar).
    """
    line = json.dumps(sanitize(record), ensure_ascii=False, default=str) + "\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with _lock_for(path):
            if path.exists() and path.stat().st_size + len(line.encode("utf-8")) > max_bytes:
                _rotate(path, keep)
            with path.open("a", encoding="utf-8") as handle:
                handle.write(line)
        return True
    except OSError:
        return False


def _rotate(path: Path, keep: int) -> None:
    for index in range(keep - 1, 0, -1):
        source = path.with_suffix(path.suffix + f".{index}")
        target = path.with_suffix(path.suffix + f".{index + 1}")
        if source.exists():
            if target.exists():
                target.unlink()
            source.rename(target)
    first = path.with_suffix(path.suffix + ".1")
    if first.exists():
        first.unlink()
    path.rename(first)


def _backup_files(path: Path, keep: int = DEFAULT_KEEP) -> list[Path]:
    """Yedekleri EN ESKİDEN EN YENİYE doğru döndürür (.3, .2, .1).

    _rotate() aktif dosyayı .1'e, .1'i .2'ye, .2'yi .3'e taşır; yani
    .1 en yeni yedek, .3 en eski yedektir.
    """
    return [path.with_suffix(path.suffix + f".{i}") for i in range(keep, 0, -1)]


MAX_SATIR_BAYT = 1_000_000  # A.4: 1 MB üstü dev satır belleğe alınmadan atlanır


def _oku_dosya(path: Path) -> tuple[list[str], int, bool]:
    """(geçerli satırlar, atlanan, kilitli). Bozuk/dev satır yalnız kendini kaybettirir."""
    try:
        ham = path.read_bytes()
    except FileNotFoundError:
        return [], 0, False
    except OSError:
        return [], 0, True          # Windows paylaşım ihlali / kilit
    iyi: list[str] = []
    atlanan = 0
    for x in ham.splitlines():
        if not x.strip():
            continue
        if len(x) > MAX_SATIR_BAYT:
            atlanan += 1           # A.4: 10 MB dev satır bellek/bellek şişirmez
            continue
        try:
            metin = x.decode("utf-8")
        except UnicodeDecodeError:
            atlanan += 1           # bozuk bayt: yalnız bu satır
            continue
        try:
            json.loads(metin)
        except ValueError:
            atlanan += 1           # yarım/bozuk JSON
            continue
        iyi.append(metin)
    return iyi, atlanan, False


def read_with_stats(path: Path, limit: int = 200) -> dict[str, Any]:
    """`read` + sayaç: kaç satır atlandı, dosya kilitli miydi."""
    files = _backup_files(path) + [path]
    rows: list[str] = []
    atlanan = 0
    kilitli = False
    dosya = 0
    for file in files:
        iyi, a, k = _oku_dosya(file)
        if iyi or a or k:
            dosya += 1
        rows.extend(iyi)
        atlanan += a
        kilitli = kilitli or k
    return {"rows": [json.loads(x) for x in rows[-limit:]],
            "atlanan": atlanan, "kilitli": kilitli,
            "dosya_sayisi": dosya, "toplam_satir": len(rows)}


def read(path: Path, limit: int = 200) -> list[dict[str, Any]]:
    """Son `limit` kaydı en eskiden en yeniye doğru döndürür.

    Dosyalar kronolojik sırayla (en eski yedek → ... → en yeni yedek → aktif)
    birleştirilir; böylece `rows[-limit:]` gerçekten en yeni kayıtları verir.
    """
    return read_with_stats(path, limit)["rows"]


def stats(path: Path) -> dict[str, Any]:
    active = path.stat().st_size if path.exists() else 0
    backups = [path.with_suffix(path.suffix + f".{i}") for i in range(1, DEFAULT_KEEP + 1)]
    backup_bytes = sum(p.stat().st_size for p in backups if p.exists())
    return {
        "active_bytes": active,
        "backup_bytes": backup_bytes,
        "backups": sum(1 for p in backups if p.exists()),
        "active_kb": round(active / 1024, 1),
        "rotation_at_kb": round(DEFAULT_MAX_BYTES / 1024),
    }
