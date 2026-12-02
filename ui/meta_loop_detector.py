"""META DÖNGÜ TESPİTİ — aynı görevlerin tekrarını yakalar (salt okunur).

Kullanıcı uyarısı: "işlem/emir gelmiyorsa kısır döngüye veya boşluğa düştüğünü
fark et ve devam et." Bu modül görev listelerini karşılaştırır; tekrar tespit
ederse YENİ YÖN talep edilmesi gerektiğini bildirir. Hiçbir şey yazmaz, emir
vermez, canlı açmaz.
"""

from __future__ import annotations

from typing import Any


def _signature(tasks: Any) -> str:
    if not isinstance(tasks, (list, tuple)):
        return ""
    # Anahtar fiilleri/özneleri çıkar; "son kez/güncelle" gibi süslemeleri at.
    keys = []
    for t in tasks:
        text = str(t).lower()
        for word in ("audit", "katalog", "gorsel", "görsel", "kilit", "dosya",
                     "izleme", "gunluk", "günlük", "eklenti", "aciklama", "açıklama",
                     "kanit", "kanıt", "hodl", "fee", "giris", "giriş"):
            if word in text:
                keys.append(word)
    return "|".join(sorted(set(keys)))


def detect_repetition(history: Any, threshold: int = 3) -> dict[str, Any]:
    """Son N liste aynı imzaysa döngü uyarısı verir."""
    if not isinstance(history, (list, tuple)) or len(history) < 2:
        return {"ok": False, "loop": False, "reason": "dongu:veri_yok", "live_allowed": False}
    sigs = [_signature(h) for h in history]
    recent = sigs[-threshold:]
    sets = [set(s.split("|")) for s in recent if s]
    # Benzerlik: ardışık imzaların Jaccard örtüşmesi >= 0.6 ise aynı iş tekrarı.
    def similar(a: set[str], b: set[str]) -> bool:
        if not a or not b:
            return False
        return len(a & b) / len(a | b) >= 0.6
    loop = bool(len(sets) >= threshold and all(similar(sets[i], sets[i - 1])
                                               for i in range(1, len(sets))))
    return {
        "ok": True, "signatures": sigs, "loop": loop,
        "message": ("KISIR DÖNGÜ: son görevler aynı — yeni yön gerekli"
                    if loop else "görevler farklı, devam"),
        "action": "META'DAN YENİ YÖN İSTE" if loop else "DEVAM",
        "live_allowed": False,
    }


def redundant_module_guard(new_names: Any, existing_names: Any) -> dict[str, Any]:
    """Aynı işi yapan yeni modül eklenmesini engeller."""
    if not isinstance(new_names, (list, tuple)) or not isinstance(existing_names, (list, tuple)):
        return {"ok": False, "blocked": [], "reason": "modul:veri_yok", "live_allowed": False}
    blocked = [n for n in new_names if n in existing_names]
    return {"ok": True, "blocked": blocked, "allowed": [n for n in new_names if n not in existing_names],
            "live_allowed": False}
