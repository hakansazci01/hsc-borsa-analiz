# -*- coding: utf-8 -*-
"""YÖNETİCİ PANELİ — kullanıcıların ne yaptığını ve yetkilerini gösterir.

Salt okunur: şifre/anahtar ASLA gösterilmez; gerçek emir YOK, NO-GO korunur.
Yönetici ataması yerel bir dosya veya HSC_ADMIN_USER ortam değişkeni ile yapılır.
İlk kayıtlı kullanıcı otomatik yönetici olarak atanır (tek makine bootstrap).
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from ui import access_audit, action_trace, auth

ADMINS_FILE = Path(auth.USERS_DIR) / "admins.json"

ROLE_PERMISSIONS: dict[str, tuple[str, ...]] = {
    "admin": (
        "Tüm analiz ve ayar sayfaları", "Kullanıcı listesi ve eylem izi",
        "Oturum / cihaz denetimi", "Kurulum köprüsü", "Yönetim paneli",
    ),
    "user": (
        "Tüm analiz sayfaları", "Kendi ayarları ve kurgusal portföy",
        "Kurulum köprüsü", "Kendi eylem izi",
    ),
    "misafir": (
        "Salt okunur analiz sayfaları", "Kurulum köprüsü",
        "Yazma / ayar değiştirme YOK",
    ),
}


def _load_admins() -> list[str]:
    try:
        data = json.loads(ADMINS_FILE.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [str(x).lower() for x in data]
    except (OSError, ValueError):
        pass
    return []


def _save_admins(names: list[str]) -> None:
    ADMINS_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=ADMINS_FILE.name + ".", suffix=".tmp",
                               dir=str(ADMINS_FILE.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(names, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, ADMINS_FILE)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def ensure_admin() -> None:
    """İlk yerel hesap yönetici değilse otomatik ata (bootstrap)."""
    if ADMINS_FILE.exists():
        return
    try:
        accounts = auth._load_accounts()
        names = sorted(accounts, key=lambda n: str(accounts[n].get("created", "")))
        if names:
            _save_admins([names[0]])
    except Exception:
        pass


def is_admin(user: Any = None) -> bool:
    name = str(user if user is not None else auth.current_user() or "").strip().lower()
    if not name or name == "misafir":
        return False
    if name in _load_admins():
        return True
    return os.environ.get("HSC_ADMIN_USER", "").strip().lower() == name


def role_of(user: Any) -> str:
    name = str(user or "").strip().lower()
    if not name:
        return "anon"
    if name == "misafir":
        return "misafir"
    return "admin" if is_admin(name) else "user"


def snapshot(limit: int = 200) -> dict[str, Any]:
    """Yönetici görünümü — sadece güvenli alanlar, şifre ASLA yok."""
    accounts = auth._load_accounts()
    actions = action_trace.read_actions(limit=limit)
    access = access_audit.summarize()

    last: dict[str, str] = {}
    counts: dict[str, int] = {}
    for row in actions:
        u = str(row.get("user") or "anon")
        last[u] = str(row.get("at") or "")
        counts[u] = counts.get(u, 0) + 1

    users = []
    seen: set[str] = set()
    for name in sorted(accounts):
        seen.add(name)
        users.append({
            "user": name, "role": role_of(name),
            "created": str(accounts[name].get("created") or "—"),
            "actions": counts.get(name, 0), "last_action": last.get(name, "—"),
        })
    for u in sorted(set(last) | set(counts)):
        if u not in seen:
            users.append({"user": u, "role": role_of(u),
                          "created": "—", "actions": counts.get(u, 0),
                          "last_action": last.get(u, "—")})

    return {
        "ok": True, "users": users, "actions": actions[-limit:],
        "permissions": {k: list(v) for k, v in ROLE_PERMISSIONS.items()},
        "access": access,
        "totals": {"users": len(users), "actions": len(actions),
                   "admins": sum(u["role"] == "admin" for u in users)},
        "go": False, "verdict": "NO-GO", "live_allowed": False,
        "reason": "salt okunur denetim; şifre/anahtar gösterilmez, emir YOK",
    }
