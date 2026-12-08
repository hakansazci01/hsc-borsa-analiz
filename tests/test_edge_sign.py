"""P0-10 — edge kanıtı HMAC-SHA256 ile imzalı; elle değiştirmek kapıyı açmaz."""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone

import pytest

from ui import edge_sign
from ui import order_gate as gate


def _anahtar_kur() -> None:
    """Sandbox'ta (conftest tarafından yönlendirilen) imza sırrını oluştur."""
    edge_sign.SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    edge_sign.SECRET_FILE.write_bytes(b"t" * 32)


def _gecerli_govde(**degisiklik):
    govde = {
        "go": True, "dsr": 1.2, "pbo": 0.02, "oos_expectancy": 0.5,
        "trades": 50, "max_drawdown_pct": 5.0,
        "measured_at": datetime.now().isoformat(),
        "code_version": "test", "paper_go": True,
        "human_audit_ok": True, "failed_criteria": [],
    }
    govde.update(degisiklik)
    return govde


def _yaz(tmp_path, monkeypatch, govde) -> None:
    path = tmp_path / "edge_verdict.json"
    path.write_text(json.dumps(govde, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(gate, "EDGE_FILE", path)


# (a) Geçerli imzalı dosya → kapı normal akış (GO)
def test_gecerli_imzali_dosya_kapiyi_acar(tmp_path, monkeypatch):
    _anahtar_kur()
    imzali = edge_sign.imzala(_gecerli_govde())
    _yaz(tmp_path, monkeypatch, imzali)

    st = gate.edge_status()
    assert st["go"] is True, st["reasons"]
    assert st["reasons"] == []
    assert gate.edge_gate()[0] is True


# (b) Gövdede tek karakter değişikliği → imza hatası, kapı kapalı
def test_govde_tek_karakter_degisirse_kapali(tmp_path, monkeypatch):
    _anahtar_kur()
    imzali = edge_sign.imzala(_gecerli_govde())
    bozuk = dict(imzali)
    bozuk["dsr"] = 1.3                     # tek alan/tek karakter oynaması
    _yaz(tmp_path, monkeypatch, bozuk)

    ok, neden = edge_sign.dogrula(bozuk)
    assert ok is False and "imza geçersiz" in neden
    st = gate.edge_status()
    assert st["go"] is False
    assert any("imza" in r for r in st["reasons"]), st["reasons"]


# (c) `sig` alanı silinmiş → kapalı
def test_imza_alanı_silinirse_kapali(tmp_path, monkeypatch):
    _anahtar_kur()
    imzali = edge_sign.imzala(_gecerli_govde())
    imzasiz = {k: v for k, v in imzali.items() if k != "sig"}
    _yaz(tmp_path, monkeypatch, imzasiz)

    ok, neden = edge_sign.dogrula(imzasiz)
    assert ok is False and "imza yok" in neden
    st = gate.edge_status()
    assert st["go"] is False
    assert any("imza yok" in r for r in st["reasons"]), st["reasons"]


# (d) Eski produced_at → kapalı + gerekçe (imza kendisi geçerli olsa bile)
def test_eski_kanit_kapali(tmp_path, monkeypatch):
    _anahtar_kur()
    eski = datetime.now(timezone.utc) - timedelta(days=edge_sign.MAX_AGE_DAYS + 3)
    imzali = edge_sign.imzala(_gecerli_govde(), simdi=eski)
    _yaz(tmp_path, monkeypatch, imzali)

    ok, neden = edge_sign.dogrula(imzali)
    assert ok is False and "eski" in neden
    st = gate.edge_status()
    assert st["go"] is False
    assert any("eski" in r for r in st["reasons"]), st["reasons"]


def test_gelecek_tarihli_kanit_kapali():
    _anahtar_kur()
    ileri = datetime.now(timezone.utc) + timedelta(days=2)
    imzali = edge_sign.imzala(_gecerli_govde(), simdi=ileri)
    ok, neden = edge_sign.dogrula(imzali)
    assert ok is False and "gelecek" in neden


# (e) Anahtar yok → kapalı (fail-closed, gömülü varsayılan anahtar yok)
def test_anahtar_yoksa_kapali(tmp_path, monkeypatch):
    monkeypatch.delenv(edge_sign.SECRET_ENV, raising=False)
    monkeypatch.setattr(edge_sign, "SECRET_FILE", tmp_path / "yok_consent_secret")

    assert edge_sign.anahtar_var() is False
    imzali = edge_sign.imzala(_gecerli_govde())
    assert imzali["sig"] is None                 # imza üretilemez
    _yaz(tmp_path, monkeypatch, imzali)

    ok, neden = edge_sign.dogrula(imzali)
    assert ok is False and "anahtar" in neden
    st = gate.edge_status()
    assert st["go"] is False
    assert any("anahtar" in r for r in st["reasons"]), st["reasons"]


# (f) Kanonikleştirme deterministik: anahtar sırası farklı → aynı imza
def test_kanoniklestirme_deterministik():
    _anahtar_kur()
    a = {"go": True, "dsr": 1.2, "pbo": 0.02}
    b = {"pbo": 0.02, "go": True, "dsr": 1.2}
    assert edge_sign.kanonik(a) == edge_sign.kanonik(b)
    assert edge_sign.kanonik(a) == b'{"dsr":1.2,"go":true,"pbo":0.02}'

    simdi = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)
    i1 = edge_sign.imzala(dict(a), simdi=simdi)
    i2 = edge_sign.imzala(dict(b), simdi=simdi)
    assert i1["sig"] == i2["sig"]
    assert i1["produced_at"] == "2026-12-07T12:00:00Z"
    assert edge_sign.dogrula(i1, simdi=simdi)[0] is True


# (g) Zamanlama saldırısına kapalı karşılaştırma (kaynak taraması)
def test_imza_karsilastirmasi_compare_digest_ile():
    from pathlib import Path

    src = Path(edge_sign.__file__).read_text(encoding="utf-8")
    assert "hmac.compare_digest" in src
    assert "sig ==" not in src and "== sig" not in src


# senkronize(): imzalı + atomik yazım
def test_senkronize_imzali_ve_atomik_yazar(tmp_path, monkeypatch):
    _anahtar_kur()
    from ui import edge_senkron as es

    hedef = tmp_path / "edge_verdict.json"
    r = es.senkronize(hedef, yol=tmp_path / "bos.jsonl",
                      simdi=datetime(2026, 12, 7, 12, 0, 0))
    assert r["go"] is False

    yazilan = json.loads(hedef.read_text(encoding="utf-8"))
    assert yazilan["schema"] == edge_sign.SCHEMA
    assert yazilan["sig_alg"] == "HMAC-SHA256"
    assert yazilan["produced_by"].startswith("ui.edge_senkron v")
    assert yazilan["produced_at"] == "2026-12-07T12:00:00Z"
    ok, neden = edge_sign.dogrula(
        yazilan, simdi=datetime(2026, 12, 7, 12, 1, 0))
    assert ok is True, neden
    assert not list(tmp_path.glob("*.tmp"))          # atomik: artık dosya yok


def test_imzali_ama_kriteri_eksik_dosya_kapali(tmp_path, monkeypatch):
    """İmza geçerli olsa da DSR/PBO eksikse kapı kapalı (imza tek başına yetmez)."""
    _anahtar_kur()
    govde = edge_sign.imzala({
        "go": True, "human_audit_ok": True, "paper_go": True,
        "failed_criteria": [], "measured_at": datetime.now().isoformat(),
        "code_version": "test",
    })
    _yaz(tmp_path, monkeypatch, govde)
    st = gate.edge_status()
    assert st["go"] is False
    blob = " | ".join(st["reasons"])
    assert "DSR" in blob and "PBO" in blob
