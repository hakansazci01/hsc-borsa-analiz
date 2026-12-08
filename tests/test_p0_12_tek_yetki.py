"""P0-12 — CANLI YETKİ TEK KAPIDAN: bot kendini arm edemez, çelişkide kapalı.

Ölçülen sözleşmeler:
(a) `arm_auto()` tek başına canlı yetki AÇAMAZ (kota da açılmaz).
(b) Yetki yalnızca insan kilidi + onay ifadesi (veya HUMAN_ARM token'ı) ile
    açılır ve karar `state_store.audit` + yetki defterine yazılır.
(c) config/ENV çelişkisinde KAPALI kazanır.
(d) Yetki kapalıyken `order_gateway.submit` RED verir ve AĞA ÇIKMAZ.
(e) Yetki açıkken normal akış (allow_real_orders / status) çalışır.
(f) İptal yolu bu yetkiden etkilenmez (P0-3/4/5 davranışı korunur).
(g) Kaynak taraması: canlı bayrakları okuyan TEK yer `ui/order_gate.py`.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from ui import kullanici_emir as ke
from ui import order_gate as og
from ui import order_gateway as gw
from ui import otonom_yetki as oy

KOK = Path(__file__).resolve().parent.parent


@pytest.fixture()
def ortam(tmp_path, monkeypatch):
    """İzole yetki ortamı: canlı users/ dosyalarına YAZMAZ."""
    audit: list[tuple[str, dict]] = []

    cfg = tmp_path / "config.yaml"
    cfg.write_text("security:\n  allow_real_orders: false\n"
                   "trading:\n  live: false\n  armed: false\n"
                   "live_trading:\n  confirmation_phrase: \"TEST-ARM\"\n",
                   encoding="utf-8")
    monkeypatch.setattr(og, "CONFIG_FILE", cfg)
    monkeypatch.setattr(og, "KILL_FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(og, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(og, "LEGACY_KILL_FILES",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(og, "OTONOM_FILE", tmp_path / "otonom_yetki.json")
    monkeypatch.setattr(og, "EDGE_FILE", tmp_path / "edge_verdict.json")
    monkeypatch.setattr(og, "OTONOM_DENETIM_FILE", tmp_path / "otonom_denetim.json")
    monkeypatch.setattr(oy, "STATE", tmp_path / "otonom_yetki.json")
    monkeypatch.setattr(oy, "DENETIM", tmp_path / "otonom_denetim.json")
    monkeypatch.setattr(oy, "KAYIT", tmp_path / "otonom_yetki.jsonl")
    monkeypatch.setattr(oy, "LOG", tmp_path / "otonom_yetki.log")
    monkeypatch.setattr(oy, "USERS", tmp_path)
    monkeypatch.setattr(oy, "EDGE_FILE", tmp_path / "edge_verdict.json")
    monkeypatch.setattr(oy, "_CACHE", {"mtime": None, "data": {}})
    monkeypatch.setattr(oy, "_YETKI_SON", {"imza": None})
    monkeypatch.setattr(oy, "_sahip", lambda: "testu")
    monkeypatch.setattr(ke, "_auto_yolu", lambda user: tmp_path / "otonom_emir.json")
    for ad in ("HSC_ALLOW_REAL_ORDERS", "BOT_LIVE_CONFIRM", "BOT_LIVE_ARM"):
        monkeypatch.delenv(ad, raising=False)
    from ui import state_store

    monkeypatch.setattr(state_store, "audit",
                        lambda event, payload=None: audit.append((event, payload or {})))
    return {"tmp": tmp_path, "cfg": cfg, "audit": audit}


def _insan_ac(ortam, monkeypatch) -> None:
    """config + ENV insan kilidini aç (operatörün yaptığı iş)."""
    ortam["cfg"].write_text("security:\n  allow_real_orders: true\n"
                            "trading:\n  live: true\n  armed: true\n"
                            "live_trading:\n  confirmation_phrase: \"TEST-ARM\"\n",
                            encoding="utf-8")
    import os

    monkeypatch.setenv("HSC_ALLOW_REAL_ORDERS", "YES")


def _oneri(kademe: str = "A", ttl: float = 600.0) -> dict:
    return oy._oneri(kademe=kademe, ttl=ttl, sembol=None,
                     kriterler=[{"ad": "test", "gecti": True}], neden="test önerisi")


# ---------------------------------------------------------------- (a)
def test_arm_auto_tek_basina_yetki_acmaz(ortam):
    r = ke.arm_auto("testu", max_total_try=100, max_orders=1,
                    sure_saat=1.0, ack=True, phrase=ke.PHRASE)
    assert r["ok"] is False
    assert "P0-12" in str(r["reason"])
    assert og.canli_yetki()["acik"] is False
    assert og.allow_real_orders() is False
    assert not (ortam["tmp"] / "otonom_emir.json").exists()


def test_kanit_gecse_bile_self_arm_yok(ortam):
    """Öneri yazılabilir; armed=True ancak insan eylemiyle oluşur."""
    st = _oneri()
    assert st["armed"] is False and st["oneri"]["kademe"] == "A"
    assert oy.hazir() is False
    assert og.canli_yetki()["acik"] is False


# ---------------------------------------------------------------- (b)
def test_insan_kilidi_ve_ifade_ile_arm_ve_denetim(ortam, monkeypatch):
    _insan_ac(ortam, monkeypatch)
    _oneri()
    # Yanlış ifade → arm YOK.
    kotu = oy.arm_canli(yol="insan_kilidi", user="operator", phrase="yanlis")
    assert kotu["ok"] is False
    assert oy._durum_oku().get("armed") is not True   # otonom arm YOK
    # Doğru ifade → yetki açılır, iz insan eyleminden.
    r = oy.arm_canli(yol="insan_kilidi", user="operator", phrase="TEST-ARM")
    assert r["ok"] is True
    y = og.canli_yetki()
    assert y["acik"] is True and y["insan"] is True
    st = oy._durum_oku()
    assert st["armed"] is True and st["arm_yolu"] == "insan_kilidi"
    assert st["armed_by"] == "operator" and st["arm_proof"]
    # Denetim kaydı: yetki açma + karar.
    olaylar = [e for e, _p in ortam["audit"]]
    assert "CANLI_YETKI_ARM" in olaylar
    satirlar = [json.loads(x) for x in
                (ortam["tmp"] / "otonom_yetki.jsonl").read_text(
                    encoding="utf-8").splitlines() if x.strip()]
    assert any(s.get("olay") == "ARM" and s.get("yol") == "insan_kilidi"
               for s in satirlar)


def _kanit_yaz(ortam) -> None:
    """Geçerli (imzalı) edge kanıtı + makine denetimi — otonom kademe için."""
    from datetime import datetime

    from ui import edge_sign
    from ui import trial_ledger

    edge = {"go": True, "dsr": 1.4, "pbo": 0.05, "oos_expectancy": 0.8,
            "trades": 40, "max_drawdown_pct": 6.0,
            "measured_at": datetime.now().isoformat(),
            "code_version": trial_ledger.code_version(),
            "paper_go": True, "human_audit_ok": False, "failed_criteria": []}
    (ortam["tmp"] / "edge_verdict.json").write_text(
        json.dumps(edge_sign.imzala(edge), ensure_ascii=False), encoding="utf-8")
    assert oy.makine_denetimi()["ok"] is True


def test_hmac_token_ile_arm(ortam, monkeypatch):
    from ui import consent_guard

    _kanit_yaz(ortam)
    _oneri()
    token = consent_guard.issue(user="operator", symbol="BTC_TRY", side="BUY",
                                qty=1.0, notional=100.0, mode="HUMAN_ARM",
                                edge_ok=True)
    # Sahte imza reddedilir.
    bozuk = dict(token)
    bozuk["sig"] = "0" * 64
    assert oy.arm_canli(yol="hmac_token", user="operator",
                        token=bozuk)["ok"] is False
    # Gerçek token (insan kilidi KAPALI olsa da) yetkiyi açar.
    r = oy.arm_canli(yol="hmac_token", user="operator", token=token)
    assert r["ok"] is True
    y = og.canli_yetki()
    assert y["acik"] is True and y["otonom"] is True
    assert y["arm_yolu"] == "hmac_token"


# ---------------------------------------------------------------- (c)
def test_bayrak_celiskisinde_kapali_kazanir(ortam):
    import os

    # config açık, ENV kapalı → çelişki, kapalı.
    ortam["cfg"].write_text("security:\n  allow_real_orders: true\n"
                            "trading:\n  live: true\n  armed: false\n",
                            encoding="utf-8")
    os.environ["BOT_LIVE_CONFIRM"] = "1"   # gateway grubunda kısmi açıklık
    b = og.canli_bayraklar()
    assert b["insan"] is False and b["gateway"] is False
    assert b["celiskiler"], "çelişki raporlanmalı"
    assert og.canli_yetki()["acik"] is False


# ---------------------------------------------------------------- (d)
def test_yetki_kapaliyken_submit_red_ve_ag_yok(ortam, monkeypatch):
    cagri: list[tuple] = []
    monkeypatch.setattr(gw, "send_payload", lambda *a, **k: cagri.append((a, k)))
    r = gw.submit("BTC_TRY", "BUY", 1.0, price=100.0)
    assert r["ok"] is False and r["status"] == "REJECTED"
    assert r["reason_code"] == "not_armed"
    assert cagri == []          # ağa SIFIR istek


# ---------------------------------------------------------------- (e)
def test_yetki_acikken_normal_akis(ortam, monkeypatch):
    _insan_ac(ortam, monkeypatch)
    assert og.allow_real_orders() is True
    y = og.canli_yetki()
    assert y["acik"] is True and y["kaynak"] == "insan"
    assert og.canli_bayraklar()["insan"] is True
    assert og.status()["env_flag"] is True
    assert gw.status()["yetki"]["acik"] is True


# ---------------------------------------------------------------- (f)
def test_iptal_yolu_yetkiden_etkilenmez(ortam, monkeypatch):
    ok, reason, _d = gw.cancel_gate(order_id=5)
    assert reason == "paper_only"        # yetki yok → ağ yok (değişmedi)
    monkeypatch.setattr(og, "user_order_context", lambda: {"symbol": "BTC_TRY"})
    ok, reason, _d = gw.cancel_gate(order_id=5)
    assert reason != "paper_only"        # onaylı emir bağlamı iptali açar
    assert "event_blackout" not in str(reason)


def test_iptal_kodu_canli_yetki_okumaz():
    src = Path(gw.__file__).read_text(encoding="utf-8")
    govde = src.split("def cancel_gate(", 1)[1].split("\ndef ", 1)[0]
    assert "canli_yetki" not in govde and "canli_bayraklar" not in govde


# ---------------------------------------------------------------- (g)
def test_tek_bayrak_okuyucu_kaynak_taramasi():
    desenler = ('os.environ.get("HSC_ALLOW_REAL_ORDERS"',
                'os.environ.get("BOT_LIVE_CONFIRM"',
                'os.environ.get("BOT_LIVE_ARM"',
                "os.environ['HSC_ALLOW_REAL_ORDERS'",
                'os.environ["BOT_LIVE_CONFIRM"',
                'os.environ["BOT_LIVE_ARM"')
    izinli = {"ui/order_gate.py"}
    # acil_denetim.py yalnızca DRILL için geçici env yazar (karar okumaz).
    izinli_drill = {"app_pages/acil_denetim.py"}
    ihlal: list[str] = []
    for p in list((KOK / "ui").rglob("*.py")) + list((KOK / "app_pages").rglob("*.py")):
        rel = p.relative_to(KOK).as_posix()
        if rel in izinli:
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        bulunan = [d for d in desenler if d in text]
        if bulunan and rel not in izinli_drill:
            ihlal.append(f"{rel}: {bulunan}")
    assert ihlal == [], ihlal


def test_yetki_fonksiyonlari_tek_karara_baglanir():
    src = (KOK / "ui" / "order_gate.py").read_text(encoding="utf-8")
    ara = src.split("def allow_real_orders(", 1)[1].split("\ndef ", 1)[0]
    assert "canli_yetki()" in ara
    ara2 = src.split("def otonom_armed(", 1)[1].split("\ndef ", 1)[0]
    assert "canli_yetki()" in ara2
    ara3 = src.split("def insan_kilidi(", 1)[1].split("\ndef ", 1)[0]
    assert "canli_bayraklar()" in ara3
