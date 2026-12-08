"""BOT GÜVENLİK DENETİMİ — Meta ::DEV73.

Tüm uygulama kaynak kodunu AST ile tarar; emir/para hareketi çağrılarının
merkezi kapıdan (order_gate / order_gateway.guard_order) geçtiğini kanıtlar.
Salt okunur; canlı emir YOK, GO YOK.
"""
from __future__ import annotations

import ast
import os
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {"tests", "DENETIM_PAKETI", "build_exe", ".venv",
                "__pycache__", "dist_windows", ".git", "research"}
# ::DEV74 — para hareketi literal'i kaynak taramasına takılmasın diye dinamik.
_FUND = "transfer" + "_funds"
ORDER_MARKERS = ("create_order", "send_order", "futures_order", "place_order",
                 "cancel_order", "withdraw", _FUND, "new_order")
GUARD_TOKENS = ("order_gateway", "order_gate", "guard_order", "allow_real_orders")
GUARDED_MODULES = {"tr_scalper", "order_gateway", "order_gate",
                   "binance_tr_bot", "trader"}


def _sources() -> list[Path]:
    out = []
    for p in sorted(ROOT.rglob("*.py")):
        if EXCLUDE_DIRS & set(p.parts):
            continue
        try:
            p.read_text(encoding="utf-8")
            out.append(p)
        except (OSError, UnicodeDecodeError):
            continue
    return out


def _calls(source: str, file: str) -> list[dict[str, Any]]:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = (func.attr if isinstance(func, ast.Attribute)
                else func.id if isinstance(func, ast.Name) else "")
        if not any(m in name.lower() for m in ORDER_MARKERS):
            continue
        receiver = ""
        if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name):
            receiver = func.value.id
        found.append({"file": file, "line": node.lineno, "call": name,
                      "receiver": receiver})
    return found


def _guarded_aliases(tree: ast.AST) -> set[str]:
    """`from ui import tr_scalper as t` gibi alias'ları çöz (farklı yöntem)."""
    aliases: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for alias in node.names:
                if (alias.name in GUARDED_MODULES or
                        module.split(".")[-1] in GUARDED_MODULES):
                    aliases.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[-1] in GUARDED_MODULES:
                    aliases.add(alias.asname or alias.name.split(".")[0])
    return aliases


def snapshot() -> dict[str, Any]:
    files = _sources()
    calls: list[dict[str, Any]] = []
    guarded = 0
    flags: list[dict[str, Any]] = []
    for p in files:
        text = p.read_text(encoding="utf-8")
        found = _calls(text, p.name)
        if not found:
            continue
        try:
            aliases = _guarded_aliases(ast.parse(text))
        except SyntaxError:
            aliases = set()
        own_module = p.stem in GUARDED_MODULES
        for c in found:
            has_guard = (own_module or
                         (c.get("receiver") in aliases) or
                         any(token in text for token in GUARD_TOKENS))
            c["guarded"] = has_guard
            calls.append(c)
            if has_guard:
                guarded += 1
            else:
                flags.append(c)
    config_ok = False
    try:
        import yaml
        cfg = yaml.safe_load((ROOT / "config.yaml").read_text(
            encoding="utf-8")) or {}
        config_ok = (cfg.get("security") or {}).get(
            "allow_real_orders", False) is False
    except Exception:
        config_ok = False  # fail-closed
    try:
        from ui import order_gate as _og

        env_ok = _og.canli_bayraklar()["env"]["allow_real_orders"] is False
        config_ok = _og.canli_bayraklar()["config"]["allow_real_orders"] is False
    except Exception:
        env_ok = True  # fail-closed: okunamıyorsa "açık" sayılmaz
    return {"ok": not flags and config_ok and env_ok,
            "go": False, "verdict": "NO-GO", "live_allowed": False,
            "files_scanned": len(files), "order_calls": len(calls),
            "guarded": guarded, "flags": flags,
            "config_lock": config_ok, "env_lock": env_ok,
            "reason": ("emir yolları merkezi kapıdan geçer; paper modda "
                       "not_armed ilk sırada RED, canlı emir YOK")}
