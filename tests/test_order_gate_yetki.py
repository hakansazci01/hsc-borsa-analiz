# -*- coding: utf-8 -*-
"""P0-46 — CANLI YETKİ TEK KAPIDAN: order_gate `otonom_yetki.json` okumaz.

Ölçülen sözleşmeler:
(a) `otonom_yetki.json` elle `armed: true` yazılsa bile order_gate emri reddeder.
(b) `ui.otonom_yetki.canli_yetki()` kapalı derse order_gate reddeder.
(c) `ui.otonom_yetki` hata verirse ya da içe aktarılamazsa order_gate reddeder
    (fail-closed).
(d) Kaynak taraması: order_gate, kullanici_emir ve order_gateway dosyayı
    doğrudan okumaz; Kademe C izni tek fonksiyondan gelir.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import pytest

from ui import order_gate as og
from ui import otonom_yetki as oy

KOK = Path(__file__).resolve().parent.parent
EMIR = ("POST", "/open/v1/order")


@pytest.fixture()
def izole(tmp_path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text("security:\n  allow_real_orders: false\n"
                   "trading:\n  live: false\n  armed: false\n"
                   "live_trading:\n  confirmation_phrase: \"TEST-ARM\"\n",
                   encoding="utf-8")
    edge = tmp_path / "edge_verdict.json"
    edge.write_text(json.dumps({"go": False, "failed_criteria": ["test"]}),
                    encoding="utf-8")
    for mod, ad, yol in (
            (og, "CONFIG_FILE", cfg),
            (og, "KILL_FILE", tmp_path / "KILL_SWITCH"),
            (og, "HALT_FILE", tmp_path / "HALT_STATE"),
            (og, "OTONOM_FILE", tmp_path / "otonom_yetki.json"),
            (og, "OTONOM_DENETIM_FILE", tmp_path / "otonom_denetim.json"),
            (og, "EDGE_FILE", edge),
            (oy, "STATE", tmp_path / "otonom_yetki.json"),
            (oy, "DENETIM", tmp_path / "otonom_denetim.json"),
            (oy, "KAYIT", tmp_path / "otonom_yetki.jsonl"),
            (oy, "LOG", tmp_path / "otonom_yetki.log"),
            (oy, "USERS", tmp_path),
            (oy, "EDGE_FILE", edge)):
        monkeypatch.setattr(mod, ad, yol)
    monkeypatch.setattr(og, "LEGACY_KILL_FILES",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(oy, "_CACHE", {"mtime": None, "data": {}})
    monkeypatch.setattr(oy, "_YETKI_SON", {"imza": None})
    for ad in ("HSC_ALLOW_REAL_ORDERS", "BOT_LIVE_CONFIRM", "BOT_LIVE_ARM"):
        monkeypatch.delenv(ad, raising=False)
    og.clear_user_order()
    try:
        yield {"tmp": tmp_path}
    finally:
        og.clear_user_order()


# ---------------------------------------------------------------- (a)
def test_ham_json_armed_true_kapiyi_acmaz(izole):
    tmp = izole["tmp"]
    edge = tmp / "edge_verdict.json"
    state = {
        "version": 1, "armed": True, "verdict": "GO", "kademe": "C",
        "sembol": "BTC_TRY", "sahip": "saldirgan",
        "armed_at": time.time(), "expires": time.time() + 3600,
        "edge_sha256": hashlib.sha256(edge.read_bytes()).hexdigest(),
        "code_version": "", "arm_yolu": "insan_kilidi",
        "arm_proof": "elle-yazildi",
    }
    (tmp / "otonom_yetki.json").write_text(json.dumps(state),
                                           encoding="utf-8")
    y = og.canli_yetki()
    assert y["acik"] is False and y["otonom"] is False
    assert og.allow_real_orders() is False
    assert og.otonom_armed() is False
    ok, why = og.guard(*EMIR)
    assert ok is False and "ENGELLENDİ" in why
    assert og.status()["paper_only"] is True and og.status()["go"] is False
    # Kademe C sembol muafiyeti de ham dosyayla açılmaz.
    assert oy.kademe_c_izinli("BTC_TRY") is False


# ---------------------------------------------------------------- (b)
def test_otonom_yetki_canli_yetki_false_ise_red(izole, monkeypatch):
    monkeypatch.setattr(oy, "canli_yetki", lambda **k: {
        "acik": False, "kaynak": None, "insan": False, "otonom": False,
        "gateway_insan": False, "celiskiler": [], "nedenler": ["test kapali"],
        "karar_dosya": "test"})
    assert og.allow_real_orders() is False
    assert og.otonom_armed() is False
    ok, why = og.guard(*EMIR)
    assert ok is False and why == og.BLOCK_MESSAGE


# ---------------------------------------------------------------- (c)
def test_modul_okuma_hatasinda_fail_closed(izole, monkeypatch):
    def patla(**k):
        raise RuntimeError("okuma hatası")

    monkeypatch.setattr(oy, "canli_yetki", patla)
    y = og.canli_yetki()
    assert y["acik"] is False and y["otonom"] is False
    assert "fail-closed" in " ".join(y["nedenler"])
    assert og.allow_real_orders() is False
    ok, why = og.guard(*EMIR)
    assert ok is False and why == og.BLOCK_MESSAGE


def test_modul_import_edilemezse_fail_closed(izole, monkeypatch):
    monkeypatch.setitem(sys.modules, "ui.otonom_yetki", None)
    y = og.canli_yetki()
    assert y["acik"] is False and y["otonom"] is False
    assert og.allow_real_orders() is False
    ok, _why = og.guard(*EMIR)
    assert ok is False


# ---------------------------------------------------------------- (d)
def test_order_gate_otonom_json_dosyasini_okumaz():
    src = (KOK / "ui" / "order_gate.py").read_text(encoding="utf-8")
    assert "OTONOM_FILE.read_text" not in src
    assert "OTONOM_FILE.read_bytes" not in src
    assert "_durum_oku" not in src
    govde = src.split("def allow_real_orders(", 1)[1].split("\ndef ", 1)[0]
    assert "canli_yetki()" in govde
    govde2 = src.split("def otonom_armed(", 1)[1].split("\ndef ", 1)[0]
    assert "canli_yetki()" in govde2
    for rel in ("ui/kullanici_emir.py", "ui/order_gateway.py"):
        metin = (KOK / rel).read_text(encoding="utf-8")
        assert "_durum_oku" not in metin, rel
