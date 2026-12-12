# -*- coding: utf-8 -*-
"""G2 — OTONOM YETKİ VE DENETİM DOSYALARI HMAC İLE İMZALI.

Ölçülen sözleşmeler:
(a) `users/otonom_yetki.json` elle (imzasız) yazılırsa yetki AÇILMAZ.
(b) Gerçek `arm_canli` akışı dosyayı imzalar ve yetki geçerli olur.
(c) İmzalandıktan sonra gövde değiştirilirse (tamper) yetki kapanır.
(d) `users/otonom_denetim.json` imzasız `ok:true` içerirse makine denetimi
    GEÇMEZ; gerçek `makine_denetimi()` yazımı geçer.
(e) Anahtar yoksa imza `None` yazılır ve doğrulama fail-closed olur.
"""
from __future__ import annotations

import json

import pytest

from ui import edge_sign
from ui import kullanici_emir as ke
from ui import order_gate as og
from ui import otonom_yetki as oy
from ui import trial_ledger
from ui import yetki_sign

KOD = trial_ledger.code_version()


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    cfg = tmp_path / "config.yaml"
    cfg.write_text("security:\n  allow_real_orders: false\n"
                   "trading:\n  live: false\n  armed: false\n"
                   "live_trading:\n  confirmation_phrase: \"TEST-ARM\"\n",
                   encoding="utf-8")
    for mod, ad, yol in (
            (og, "CONFIG_FILE", tmp_path / "config.yaml"),
            (og, "KILL_FILE", tmp_path / "KILL_SWITCH"),
            (og, "HALT_FILE", tmp_path / "HALT_STATE"),
            (og, "OTONOM_FILE", tmp_path / "otonom_yetki.json"),
            (og, "OTONOM_DENETIM_FILE", tmp_path / "otonom_denetim.json"),
            (og, "EDGE_FILE", tmp_path / "edge_verdict.json"),
            (oy, "STATE", tmp_path / "otonom_yetki.json"),
            (oy, "DENETIM", tmp_path / "otonom_denetim.json"),
            (oy, "KAYIT", tmp_path / "otonom_yetki.jsonl"),
            (oy, "LOG", tmp_path / "otonom_yetki.log"),
            (oy, "USERS", tmp_path),
            (oy, "EDGE_FILE", tmp_path / "edge_verdict.json"),
            (ke, "_auto_yolu", tmp_path / "otonom_emir_onayi.json")):
        monkeypatch.setattr(mod, ad, yol)
    monkeypatch.setattr(og, "LEGACY_KILL_FILES",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(oy, "_CACHE", {"mtime": None, "data": {}})
    monkeypatch.setattr(oy, "_YETKI_SON", {"imza": None})
    monkeypatch.setattr(oy, "_sahip", lambda: "testu")
    for ad in ("HSC_ALLOW_REAL_ORDERS", "BOT_LIVE_CONFIRM", "BOT_LIVE_ARM"):
        monkeypatch.delenv(ad, raising=False)
    # Gerçek (imzalı) edge kanıtı — makine denetimi için.
    from datetime import datetime

    edge = {"go": True, "dsr": 1.4, "pbo": 0.05, "oos_expectancy": 0.8,
            "trades": 40, "max_drawdown_pct": 6.0,
            "measured_at": datetime.now().isoformat(), "code_version": KOD,
            "paper_go": True, "human_audit_ok": False, "failed_criteria": []}
    (tmp_path / "edge_verdict.json").write_text(
        json.dumps(edge_sign.imzala(edge), ensure_ascii=False), encoding="utf-8")
    return {"tmp": tmp_path, "cfg": cfg}


def _sahte_yetki(ortam) -> dict:
    """Salıdırganın elle yazacağı 'açık' yetki dosyası (imzasız)."""
    import time

    return {
        "version": 1, "armed": True, "verdict": "GO", "kademe": "A",
        "sembol": None, "sahip": "testu", "armed_at": time.time(),
        "expires": time.time() + 3600.0,
        "edge_sha256": oy.edge_sha256(), "code_version": KOD,
        "last_check": time.time(), "kriterler": [], "reasons": [],
        "disarm_reason": "", "arm_yolu": "insan_kilidi",
        "armed_by": "operator", "arm_proof": "insan_kilidi:deadbeef",
        "oneri": {},
    }


def test_elle_yazilan_yetki_kapali_kalir(ortam):
    (ortam["tmp"] / "otonom_yetki.json").write_text(
        json.dumps(_sahte_yetki(ortam)), encoding="utf-8")
    oy._CACHE["mtime"] = None
    y = og.canli_yetki()
    assert y["acik"] is False and y["otonom"] is False
    assert any("imza" in n for n in y["nedenler"]), y["nedenler"]
    assert oy.hazir() is False
    assert og.allow_real_orders() is False


def test_gercek_arm_imzalar_ve_yetki_gecerli(ortam, monkeypatch):
    monkeypatch.setattr(og, "insan_kilidi", lambda: True)
    assert oy.makine_denetimi()["ok"] is True
    oy._oneri(kademe="A", ttl=600.0, sembol=None,
              kriterler=[{"ad": "test", "gecti": True}], neden="test")
    onay = og.canli_bayraklar()["onay_ifadesi"]
    r = oy.arm_canli(yol="insan_kilidi", user="testu", phrase=onay)
    assert r["ok"] is True, r
    st = oy._durum_oku()
    assert len(str(st.get("sig") or "")) == 64
    assert yetki_sign.dogrula(st)[0] is True
    assert oy.hazir() is True


def test_imzadan_sonra_govde_degisirse_kapanir(ortam, monkeypatch):
    monkeypatch.setattr(og, "insan_kilidi", lambda: True)
    assert oy.makine_denetimi()["ok"] is True
    oy._oneri(kademe="A", ttl=600.0, sembol=None,
              kriterler=[{"ad": "test", "gecti": True}], neden="test")
    onay = og.canli_bayraklar()["onay_ifadesi"]
    assert oy.arm_canli(yol="insan_kilidi", user="testu", phrase=onay)["ok"] is True
    assert oy.hazir() is True
    yol = ortam["tmp"] / "otonom_yetki.json"
    st = json.loads(yol.read_text(encoding="utf-8"))
    st["expires"] = st["expires"] + 86400.0      # ömrü uzatan kurcalama
    yol.write_text(json.dumps(st), encoding="utf-8")
    oy._CACHE["mtime"] = None
    assert oy.hazir() is False
    assert og.canli_yetki()["acik"] is False


def test_imzasiz_denetim_dosyasi_kapiyi_acmaz(ortam):
    import time

    (ortam["tmp"] / "otonom_denetim.json").write_text(json.dumps({
        "ok": True, "verdict": "GO", "ts": time.time(),
        "edge_sha256": og._dosya_sha(og.EDGE_FILE),
        "code_version": KOD, "ihlaller": []}), encoding="utf-8")
    data = og._edge_data()
    assert og._makine_denetim_gecti(data) is False
    # Gerçek üretici imzalar → denetim geçer.
    d = oy.makine_denetimi()
    assert d["ok"] is True, d["ihlaller"]
    assert yetki_sign.dogrula(json.loads(
        (ortam["tmp"] / "otonom_denetim.json").read_text(
            encoding="utf-8")))[0] is True
    assert og._makine_denetim_gecti(data) is True


def test_anahtar_yoksa_imza_yok_fail_closed(ortam, monkeypatch):
    monkeypatch.setattr(edge_sign, "_secret", lambda: None)
    imzali = yetki_sign.imzala({"armed": True, "verdict": "GO"})
    assert imzali["sig"] is None
    ok, neden = yetki_sign.dogrula(imzali)
    assert ok is False and "imza" in str(neden)
