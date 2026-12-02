# -*- coding: utf-8 -*-
"""Dış Yapay Zeka Köprüsü (Baş Mimar / Meta AI görüşü).

Kural: API anahtarı .env içinde, ASLA kodda/logda/caption'da.
Anahtar yoksa AĞA ÇIKMAZ; yerel testler ve otonom kurallar devam eder.

Kullanım:
  python .ai_orchestrator/ai_bridge.py --status
  python .ai_orchestrator/ai_bridge.py --provider gemini --prompt "mimari karar..."
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
OUT_DIR = ROOT / ".ai_orchestrator" / "reviews"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PROVIDERS = {
    "gemini": {
        "key": "GEMINI_API_KEY",
        "url": "https://generativelanguage.googleapis.com/v1beta/models/"
               "gemini-2.0-flash:generateContent?key={key}",
    },
    "meta": {
        "key": "META_API_KEY",
        "url": "https://api.meta.ai/v1/chat/completions",
    },
    "openai": {
        "key": "OPENAI_API_KEY",
        "url": "https://api.openai.com/v1/chat/completions",
    },
}


def _load_env() -> dict[str, str]:
    """Minimal .env okuyucu — değerleri döndürür ama asla yazdırmaz."""
    out: dict[str, str] = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    for k in PROVIDERS:
        env_key = PROVIDERS[k]["key"]
        if os.environ.get(env_key):
            out[env_key] = os.environ[env_key]
    return out


def status() -> dict[str, Any]:
    """Kullanıcı yönergesi: API key GEREK YOK — denetim tarayıcıdan yapılır.

    Google AI Mode ve Meta AI sekmeleri OpenCode browser aracıyla okunur;
    yanıtlar reviews/ altına kaydedilir.
    """
    env = _load_env()
    api_keys = [name for name, cfg in PROVIDERS.items()
                if str(env.get(cfg["key"], "")).strip()]
    return {"ok": True, "mode": "browser",
            "browser_providers": ["google_ai_mode", "meta_ai"],
            "api_keys_required": False,
            "api_keys_configured": len(api_keys),
            "reviews_dir": str(OUT_DIR),
            "offline_fallback": "yerel testler + otonom kural kontrolu",
            "live_allowed": False}


def review_request(prompt: str, *, provider: str = "meta_ai") -> dict[str, Any]:
    """Tarayıcıya sorulacak soruyu denetim izi olarak kaydet."""
    path = OUT_DIR / f"request_{time.strftime('%Y%m%d_%H%M%S')}_{provider}.json"
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "provider": provider,
           "prompt": str(prompt)[:4000], "source": "browser",
           "live_allowed": False}
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "record": str(path), "live_allowed": False}


def record_review(provider: str, prompt: str, response: str) -> dict[str, Any]:
    """Tarayıcıdan okunan yanıtı kalıcı denetim izine yaz."""
    path = OUT_DIR / f"review_{time.strftime('%Y%m%d_%H%M%S')}_{provider}.json"
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "provider": provider,
           "source": "browser", "prompt": str(prompt)[:4000],
           "response": str(response)[:12000], "live_allowed": False}
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "record": str(path), "live_allowed": False}


def ask(provider: str, prompt: str, *, timeout: float = 20.0) -> dict[str, Any]:
    """Dış görüş isteği. Anahtar yoksa AĞA ÇIKMAZ, fail-closed."""
    name = str(provider).strip().lower()
    cfg = PROVIDERS.get(name)
    if not cfg:
        return {"ok": False, "reason": "bilinmeyen_saglayici", "live_allowed": False}
    key = str(_load_env().get(cfg["key"], "")).strip()
    if not key:
        return {"ok": False, "reason": "api_anahtari_yok",
                "hint": f".env icine {cfg['key']}=... girin",
                "live_allowed": False}
    payload: dict[str, Any]
    if name == "gemini":
        payload = {"contents": [{"parts": [{"text": prompt}]}]}
        url = cfg["url"].format(key=key)
        headers = {"Content-Type": "application/json"}
    elif name == "meta":
        payload = {"model": "meta-ai", "messages": [{"role": "user", "content": prompt}]}
        url = cfg["url"]
        headers = {"Content-Type": "application/json",
                   "Authorization": f"Bearer {key}"}
    else:
        payload = {"model": "gpt-4o-mini", "messages": [{"role": "user", "content": prompt}]}
        url = cfg["url"]
        headers = {"Content-Type": "application/json",
                   "Authorization": f"Bearer {key}"}

    try:
        req = urllib.request.Request(
            url, data=json.dumps(payload).encode("utf-8"),
            headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=float(timeout)) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, ValueError, OSError) as exc:
        return {"ok": False, "reason": f"istek_hatasi:{type(exc).__name__}",
                "live_allowed": False}

    # Yanıtı yerel denetim izine kaydet (anahtar yok, yalnızca yanıt).
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "provider": name,
           "prompt": prompt[:2000], "response": body, "live_allowed": False}
    path = OUT_DIR / f"review_{time.strftime('%Y%m%d_%H%M%S')}_{name}.json"
    path.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "provider": name, "record": str(path),
            "live_allowed": False}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="HSC AI Bridge")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--request", action="store_true")
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--provider", default="meta_ai")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--response", default="")
    args = ap.parse_args(argv)
    if args.request:
        print(json.dumps(review_request(args.prompt, provider=args.provider),
                         ensure_ascii=False))
        return 0
    if args.record:
        print(json.dumps(record_review(args.provider, args.prompt, args.response),
                         ensure_ascii=False))
        return 0
    if args.status or not args.prompt:
        print(json.dumps(status(), ensure_ascii=False))
        return 0
    result = ask(args.provider, args.prompt or "Mimari görüşünüz?")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
