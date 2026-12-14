"""Inference istemcisi testleri (ag YOK: opener enjekte edilir)."""
from __future__ import annotations

import json

import pytest

from ui import inference_client as ic


@pytest.fixture(autouse=True)
def _izole_tercih(tmp_path, monkeypatch):
    """Yerel users/inference_provider tercihi testleri etkilemesin."""
    monkeypatch.setattr(ic, "PROVIDER_DOSYA", tmp_path / "yok")


class _Yanit:
    def __init__(self, data):
        self._b = json.dumps(data).encode()

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_sohbet_basarili_ve_baslik():
    gorulen = {}

    def opener(req, timeout=None):
        gorulen["auth"] = req.get_header("Authorization")
        gorulen["ua"] = req.get_header("User-agent")
        return _Yanit({"model": "big-pickle",
                       "choices": [{"message": {"content": "merhaba"}}]})

    r = ic.sohbet([{"role": "user", "content": "selam"}],
                  opener=opener, anahtar_="test-anahtar")
    assert r == {"ok": True, "text": "merhaba", "model": "big-pickle"}
    assert gorulen["auth"] == "Bearer test-anahtar"
    assert "Mozilla" in (gorulen["ua"] or "")


def test_anahtar_yoksa_fail_soft(tmp_path, monkeypatch):
    monkeypatch.delenv("HSC_INFERENCE_KEY", raising=False)
    monkeypatch.setattr(ic, "KEY_FILE", tmp_path / "yok")
    assert ic.anahtar() == ""
    assert ic.sohbet([{"role": "user", "content": "x"}])["reason"] == "anahtar_yok"


def test_http_hatasi_fail_soft():
    import urllib.error
    import urllib.request

    def opener(req, timeout=None):
        raise urllib.error.HTTPError(ic.TABAN, 500, "boom", {}, None)

    r = ic.sohbet([{"role": "user", "content": "x"}],
                  opener=opener, anahtar_="k")
    assert r == {"ok": False, "reason": "http_500"}


def test_bozuk_yanit_bicimi():
    def opener(req, timeout=None):
        return _Yanit({"model": "m"})

    r = ic.sohbet([{"role": "user", "content": "x"}],
                  opener=opener, anahtar_="k")
    assert r == {"ok": False, "reason": "yanit_bicimi"}


def test_analiz_anahtari_sizdirmaz(monkeypatch):
    monkeypatch.setenv("HSC_INFERENCE_KEY", "gizli-anahtar")
    a = ic.analiz()
    assert a["anahtar_var"] is True
    assert "gizli-anahtar" not in json.dumps(a)


def test_gemini_saglayicisi(monkeypatch):
    monkeypatch.setenv("HSC_INFERENCE_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test")
    gorulen = {}

    def opener(req, timeout=None):
        gorulen["url"] = req.full_url
        gorulen["auth"] = req.get_header("Authorization")
        return _Yanit({"model": "gemini-2.0-flash",
                       "choices": [{"message": {"content": "selam"}}]})

    r = ic.sohbet([{"role": "user", "content": "x"}], opener=opener)
    assert r["ok"] is True and r["text"] == "selam"
    assert "generativelanguage.googleapis.com" in gorulen["url"]
    assert gorulen["auth"] == "Bearer gemini-test"
    assert ic.analiz()["saglayici"] == "gemini"


def test_ollama_anahtarsiz(monkeypatch):
    monkeypatch.setenv("HSC_INFERENCE_PROVIDER", "ollama")
    gorulen = {}

    def opener(req, timeout=None):
        gorulen["url"] = req.full_url
        return _Yanit({"model": "llama3.2",
                       "choices": [{"message": {"content": "yerel"}}]})

    r = ic.sohbet([{"role": "user", "content": "x"}], opener=opener)
    assert r["ok"] is True and r["text"] == "yerel"
    assert "127.0.0.1:11434" in gorulen["url"]


def test_gecersiz_saglayici_opencode_doner(monkeypatch):
    monkeypatch.setenv("HSC_INFERENCE_PROVIDER", "uydurma")
    assert ic.saglayici_sec() == "opencode"
    monkeypatch.delenv("HSC_INFERENCE_PROVIDER", raising=False)
    assert ic.saglayici_sec() == "opencode"
