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
PROVIDER_DOSYA = ROOT / "users" / "inference_provider"
TABAN = "https://opencode.ai/inference"
VARSAYILAN_MODEL = "big-pickle"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

#: Sağlayıcılar: hepsi OpenAI uyumlu /chat/completions konuşur.
#: Ücretsiz seçenekler: Gemini (AI Studio ücretsiz katman) ve yerel Ollama.
SAGLAYICILAR: dict[str, dict[str, Any]] = {
    "opencode": {"ad": "OpenCode Inference", "taban": TABAN + "/v1",
                 "model": VARSAYILAN_MODEL, "anahtar_env": "HSC_INFERENCE_KEY",
                 "anahtar_gerek": True},
    "gemini": {"ad": "Google Gemini", "model": "gemini-2.0-flash",
               "taban": "https://generativelanguage.googleapis.com/v1beta/openai",
               "anahtar_env": "GEMINI_API_KEY", "anahtar_gerek": True},
    "ollama": {"ad": "Yerel Ollama", "model": "qwen2.5-coder:1.5b",
               "taban": "http://127.0.0.1:11434/v1",
               "anahtar_env": "", "anahtar_gerek": False},
}


def saglayici_sec() -> str:
    """Etkin sağlayıcı: HSC_INFERENCE_PROVIDER > users/inference_provider > 'opencode'."""
    v = str(os.environ.get("HSC_INFERENCE_PROVIDER") or "").strip().lower()
    if v not in SAGLAYICILAR:
        try:
            v = pathlib.Path(PROVIDER_DOSYA).read_text(
                encoding="utf-8").strip().lower()
        except OSError:
            v = ""
    return v if v in SAGLAYICILAR else "opencode"


def anahtar(saglayici_: str | None = None) -> str:
    s = saglayici_ or saglayici_sec()
    if s == "opencode":  # geriye dönük: eski ortam değişkeni ve dosya
        v = str(os.environ.get("HSC_INFERENCE_KEY") or "").strip()
        if v:
            return v
        try:
            return KEY_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            return ""
    cfg = SAGLAYICILAR.get(s) or {}
    if not cfg.get("anahtar_gerek", True):
        return ""  # Ollama anahtarsız çalışır
    v = str(os.environ.get(cfg.get("anahtar_env") or "") or "").strip()
    if v:
        return v
    try:
        return (ROOT / "users" / f"{s}_key").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _post(yol: str, govde: dict[str, Any], *,
          opener: Callable[..., Any] | None = None,
          anahtar_: str | None = None,
          timeout: float = 30.0,
          taban: str | None = None) -> dict[str, Any]:
    tok = anahtar() if anahtar_ is None else str(anahtar_)
    req = urllib.request.Request(
        (taban or TABAN) + yol, data=json.dumps(govde).encode("utf-8"),
        method="POST")
    if tok:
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


def sohbet(mesajlar: list[dict[str, str]], *, model: str | None = None,
           opener: Callable[..., Any] | None = None,
           anahtar_: str | None = None,
           saglayici_: str | None = None) -> dict[str, Any]:
    """Mesaj listesi gönderir; {ok, text, model} veya {ok:False, reason}."""
    s = saglayici_ if saglayici_ in SAGLAYICILAR else saglayici_sec()
    cfg = SAGLAYICILAR[s]
    tok = anahtar(s) if anahtar_ is None else str(anahtar_)
    if cfg.get("anahtar_gerek", True) and not tok:
        return {"ok": False, "reason": "anahtar_yok"}
    secili_model = model or str(cfg.get("model") or VARSAYILAN_MODEL)
    r = _post("/chat/completions",
              {"model": secili_model, "messages": mesajlar, "max_tokens": 400},
              opener=opener, anahtar_=tok, taban=str(cfg["taban"]),
              timeout=180.0 if s == "ollama" else 30.0)
    if not r.get("ok"):
        return r
    d = r.get("data") or {}
    try:
        metin = d["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return {"ok": False, "reason": "yanit_bicimi"}
    return {"ok": True, "text": str(metin), "model": d.get("model", secili_model)}


def analiz() -> dict[str, Any]:
    s = saglayici_sec()
    return {"servis": "inference", "saglayici": s,
            "saglayici_adi": (SAGLAYICILAR.get(s) or {}).get("ad"),
            "model": (SAGLAYICILAR.get(s) or {}).get("model", VARSAYILAN_MODEL),
            "saglayicilar": sorted(SAGLAYICILAR),
            "anahtar_var": bool(anahtar(s)),
            "not": "istege bagli AI yorumu; emir uretmez, kapiyi acmaz"}
