"""KANIT DEFTERİ ZİNCİRİ — append-only defterler için hash-zinciri (G4).

Her kayıt, bir önceki kaydın `entry_hash` değerini `prev_hash` olarak taşır;
kayıt gövdesi (prev_hash dahil) üzerinde SHA-256 hesaplanır ve `entry_hash`
olarak saklanır. Böylece tek bir satırın silinmesi/değiştirilmesi tüm
sonraki zinciri bozar ve `verify_*` bunu yakalar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK. İmza anahtarı yoksa bile
hash-zinciri (SHA-256) çalışır; HMAC imzası isteğe bağlıdır.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

GENESIS = "0" * 64


def kanonik(govde: dict[str, Any]) -> bytes:
    """Zincir hesabı için kanonik JSON (sig/entry_hash hariç)."""
    temiz = {k: v for k, v in govde.items()
             if k not in ("entry_hash", "sig")}
    return json.dumps(temiz, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, default=str).encode("utf-8")


def hesapla(govde: dict[str, Any], prev_hash: str | None = None) -> str:
    """Bir kaydın entry_hash'ini hesapla (prev_hash + gövde)."""
    ph = prev_hash if (prev_hash and len(prev_hash) == 64) else GENESIS
    h = hashlib.sha256()
    h.update(ph.encode("ascii"))
    h.update(b":")
    h.update(kanonik(govde))
    return h.hexdigest()


def zincir_ekle(kayit: dict[str, Any], prev_hash: str | None = None) -> dict[str, Any]:
    """Kayda prev_hash + entry_hash alanlarını ekle (yeni dict)."""
    if not isinstance(kayit, dict):
        return kayit
    out = {k: v for k, v in kayit.items() if k not in ("prev_hash", "entry_hash")}
    ph = prev_hash if (prev_hash and len(prev_hash) == 64) else GENESIS
    # İlk kayıt için prev_hash genesis; prev_hash alanı her zaman yazılır.
    out["prev_hash"] = ph
    out["entry_hash"] = hesapla(out, ph)
    return out


def son_hash(kayitlar: list[dict[str, Any]]) -> str:
    """Kayıt listesinin son entry_hash'i (yoksa genesis)."""
    if not kayitlar:
        return GENESIS
    son = kayitlar[-1]
    if isinstance(son, dict) and isinstance(son.get("entry_hash"), str) \
            and len(son["entry_hash"]) == 64:
        return son["entry_hash"]
    return GENESIS


def dogrula_zincir(kayitlar: list[dict[str, Any]]) -> dict[str, Any]:
    """Kayıt listesinin hash-zincirini doğrula.

    Eski kayıtlar (entry_hash yok) zincirin başlangıcı sayılır: ilk hash'li
    kayda kadar atlanır, hash'li kayıtlar ardışık doğrulanır.
    """
    if not kayitlar:
        return {"ok": True, "count": 0, "broken_at": None,
                "reason": "bos_defter", "verified": 0}
    prev = GENESIS
    verified = 0
    broken_at: int | None = None
    # İlk hash'li kayda kadar legacy kayıtları atla.
    start = 0
    for i, k in enumerate(kayitlar):
        if isinstance(k, dict) and isinstance(k.get("entry_hash"), str) \
                and len(k["entry_hash"]) == 64:
            start = i
            break
    else:
        # Hiç hash'li kayıt yok → legacy defter, zincir uygulanamaz (uyarı).
        return {"ok": True, "count": len(kayitlar), "broken_at": None,
                "verified": 0, "legacy": True,
                "reason": "hashsiz_legacy_defter"}
    # Legacy kayıtlar varsa prev genesis'ten başlar; hash'li ilk kayıt için
    # prev_hash genesis olmalı (veya önceki hash'li kaydın hash'i).
    # Legacy → ilk hash'li geçiş: prev = genesis.
    prev = GENESIS
    # Eğer ilk hash'li kaydın öncesinde hash'li kayıt yoksa, prev genesis.
    for i in range(start):
        pass
    for idx in range(start, len(kayitlar)):
        k = kayitlar[idx]
        if not isinstance(k, dict):
            broken_at = idx
            break
        eh = k.get("entry_hash")
        ph = k.get("prev_hash")
        if not (isinstance(eh, str) and len(eh) == 64):
            broken_at = idx
            break
        # prev_hash tutarlılığı: ilk hash'li kayıt genesis veya önceki hash.
        if idx > start:
            # önceki hash'li kaydın entry_hash'i prev olmalı
            if ph != prev:
                broken_at = idx
                break
        else:
            if ph not in (None, GENESIS) and ph != GENESIS:
                # legacy→hash geçişinde prev genesis beklenir; aksi bozuk
                if ph != GENESIS:
                    broken_at = idx
                    break
        # yeniden hesapla
        beklenen = hesapla(k, ph if (isinstance(ph, str) and len(ph) == 64) else GENESIS)
        # hesapla ph kullanır; k içinde prev_hash/entry_hash dışarıda kalır
        # yeniden hesap: gövde prev_hash ile birlikte
        govde = {kk: vv for kk, vv in k.items()
                 if kk not in ("entry_hash",)}
        ph_eff = ph if (isinstance(ph, str) and len(ph) == 64) else GENESIS
        govde["prev_hash"] = ph_eff
        beklenen = hesapla(govde, ph_eff)
        if beklenen != eh:
            broken_at = idx
            break
        prev = eh
        verified += 1
    ok = broken_at is None
    return {"ok": ok, "count": len(kayitlar), "verified": verified,
            "broken_at": broken_at,
            "reason": ("zincir_ok" if ok else f"zincir_kirik_satir_{broken_at}")}


def verify_paper_forward(path=None) -> dict[str, Any]:
    try:
        from ui import paper_forward
        records, _ = paper_forward._read(path)
    except Exception as exc:
        return {"ok": False, "reason": f"okuma_hatasi:{type(exc).__name__}"}
    r = dogrula_zincir(records)
    r["ledger"] = "paper_forward"
    return r


def verify_trial_ledger(path=None) -> dict[str, Any]:
    try:
        from ui import trial_ledger
        records, _ = trial_ledger._read_lines(path)
    except Exception as exc:
        return {"ok": False, "reason": f"okuma_hatasi:{type(exc).__name__}"}
    r = dogrula_zincir(records)
    r["ledger"] = "trial_ledger"
    return r


__all__ = ["GENESIS", "kanonik", "hesapla", "zincir_ekle", "son_hash",
           "dogrula_zincir", "verify_paper_forward", "verify_trial_ledger"]