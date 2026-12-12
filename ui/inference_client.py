"""INFERENCE API istemcisi (OpenAI uyumlu) — isteğe bağlı AI yorumu.

Anahtar ASLA depoya yazılmaz: `HSC_INFERENCE_KEY` ortam değişkeni veya
`users/inference_key` (git dışı). Hata durumunda fail-soft; anahtar hiçbir
çıktıya yazılmaz. Emir üretmez, kapıyı açmaz.
"""
from __future__ import annotations

import json
import os
import pathlib
import urllib.error
import urllib.request
from typing import Any, Callable

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEY_FILE = ROOT / "users" / "inference_key"
TABAN = "https://opencode.ai/inference"
VARSAYILAN_MODEL = "big-pickle"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def anahtar() -> str:
    v = str(os.environ.get("HSC_INFERENCE_KEY") or "").strip()
    if v:
        return v
    try:
        return KEY_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _post(yol: str, govde: dict[str, Any], *,
          opener: Callable[..., Any] | None = None,
          anahtar_: str | None = None,
          timeout: float = 30.0) -> dict[str, Any]:
    tok = anahtar() if anahtar_ is None else str(anahtar_)
    if not tok:
        return {"ok": False, "reason": "anahtar_yok"}
    req = urllib.request.Request(
        TABAN + yol, data=json.dumps(govde).encode("utf-8"), method="POST")
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Content-Type", "application/json")
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    try:
        ac = opener or urllib.request.urlopen
        with ac(req, timeout=timeout) as r:
            return {"ok": True, "data": json.loads(r.read().decode("utf-8"))}
    except urllib.error.HTTPError as e:
        return {"ok": False, "reason": f"http_{e.code}"}
    except Exception as e:  # fail-soft: yorum opsiyonel
        return {"ok": False, "reason": type(e).__name__}


def sohbet(mesajlar: list[dict[str, str]], *, model: str = VARSAYILAN_MODEL,
           opener: Callable[..., Any] | None = None,
           anahtar_: str | None = None) -> dict[str, Any]:
    """Mesaj listesi gönderir; {ok, text, model} veya {ok:False, reason}."""
    r = _post("/v1/chat/completions",
              {"model": model, "messages": mesajlar, "max_tokens": 400},
              opener=opener, anahtar_=anahtar_)
    if not r.get("ok"):
        return r
    d = r.get("data") or {}
    try:
        metin = d["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return {"ok": False, "reason": "yanit_bicimi"}
    return {"ok": True, "text": str(metin), "model": d.get("model", model)}


def analiz() -> dict[str, Any]:
    return {"servis": "inference", "model": VARSAYILAN_MODEL,
            "anahtar_var": bool(anahtar()),
            "not": "istege bagli AI yorumu; emir uretmez, kapiyi acmaz"}
