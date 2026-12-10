"""::DEV309 — OTONOM YETKİ (P0-12 ile güncellendi): kanıt geçmeden gerçek
alım YOK; kanıt geçince sistem yalnızca ÖNERİ üretir, yetkiyi AÇAN tek yol
İNSAN eylemidir (insan kilidi + onay ifadesi ya da HUMAN_ARM token'ı).
Kanıt düşünce yetki ANINDA kapatılır.

Ölçülen sözleşmeler:
- `otonom_armed` yalnızca SHA256'i edge dosyasıyla uyan, GO, süresi dolmamış
  yetki dosyası için doğrudur.
- Kill-switch / HALT yetkinin her zaman üstündedir.
- `degerlendir` yalnızca temel kriterler + (Kademe A) makine denetimi veya
  (Kademe B) sembol kanıtı GEÇTİİNDE arma eder.
- Kota da yalnızca insan arm ettiğinde açılır; DISARM iken kapatır.
- Satış (`place_auto_sell`) kota/onay dosyasına BAĞLI DEĞİLDİR.
"""
from __future__ import annotations

import json
from datetime import datetime
from typing import TYPE_CHECKING

from ui import kullanici_emir as ke
from ui import order_gate as og
from ui import otonom_yetki as oy
from ui import risk_brakes as rb
from ui import trial_ledger

if TYPE_CHECKING:
    from pathlib import Path

KOD = trial_ledger.code_version()
SURE = 48.0  # kademe A: 6 saat; kademe B: 1 saat → test için 48 sn


def _gecerli_rb(monkeypatch) -> None:
    monkeypatch.setattr(rb, "status", lambda: {
        "daily_breached": False, "weekly_breached": False,
        "dd_breached": False, "daily_net_pnl": 0.0, "week_net_pnl": 0.0,
        "balance": 1600.0, "daily_limit_try": 30.0, "weekly_limit_try": 40.0,
        "dd_limit_pct": 8.0, "daily_msg": "", "weekly_msg": "", "dd_msg": ""})


def _guc_oluştur(tmp_path: Path, monkeypatch, *, kod: str = KOD) -> None:
    """İzole yetki ortamı: canlı users/ dosyalarına YAZMAZ.

    Kota (otonom_emir_onayi.json) ve yetki durumunu tmp_path'e çevirir;
    canlı kota dosyasına dokunmaz. Kota ARM akışı ayrı test edilir.
    """
    edge = {
        "go": True, "dsr": 1.4, "pbo": 0.05, "oos_expectancy": 0.8,
        "trades": 40, "max_drawdown_pct": 6.0,
        "measured_at": datetime.now().isoformat(), "code_version": kod,
        "paper_go": True, "human_audit_ok": False, "failed_criteria": [],
    }
    # P0-10: kapı imza ister → kanıt imzalanarak yazılır (sandbox sırrı).
    from ui import edge_sign

    edge_sign.SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    edge_sign.SECRET_FILE.write_bytes(b"t" * 32)
    (tmp_path / "edge_verdict.json").write_text(
        json.dumps(edge_sign.imzala(edge), ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(oy, "EDGE_FILE", tmp_path / "edge_verdict.json")
    monkeypatch.setattr(oy, "STATE", tmp_path / "otonom_yetki.json")
    monkeypatch.setattr(oy, "DENETIM", tmp_path / "otonom_denetim.json")
    monkeypatch.setattr(oy, "KAYIT", tmp_path / "otonom_yetki.jsonl")
    monkeypatch.setattr(oy, "LOG", tmp_path / "otonom_yetki.log")
    monkeypatch.setattr(oy, "USERS", tmp_path)
    monkeypatch.setattr(oy, "_CACHE", {"mtime": None, "data": {}})
    monkeypatch.setattr(og, "EDGE_FILE", tmp_path / "edge_verdict.json")
    monkeypatch.setattr(og, "OTONOM_FILE", oy.STATE)
    monkeypatch.setattr(og, "OTONOM_DENETIM_FILE", oy.DENETIM)
    monkeypatch.setattr(og, "KILL_FILE", tmp_path / "KILL_SWITCH")
    monkeypatch.setattr(og, "HALT_FILE", tmp_path / "HALT_STATE")
    monkeypatch.setattr(og, "LEGACY_KILL_FILES",
                        (tmp_path / "STOP", tmp_path / "TR_SCALPER_STOP"))
    monkeypatch.setattr(og, "CONFIG_FILE", tmp_path / "config.yaml")
    monkeypatch.delenv("HSC_ALLOW_REAL_ORDERS", raising=False)
    monkeypatch.setattr(oy, "TTL_A_SEC", SURE)
    monkeypatch.setattr(oy, "TTL_B_SEC", SURE)
    # Kota ARM akışını izole kullanıcıya çevir (canlı kota dosyasına dokunma).
    monkeypatch.setattr(oy, "_sahip", lambda: "testu")
    monkeypatch.setattr(ke, "_auto_yolu",
                        lambda user: tmp_path / "otonom_emir_onayi.json")
    # arm_auto, ke.auto_status/ke.arm_auto'u ke modülü üzerinden ÇAĞIRIR
    # (iç içe import). İzole kullanıcıya çevirmek için ke._sahip de izole.
    oy._kapat("test-isole", kriterler=[])


def _temel_gecerli(monkeypatch) -> None:
    # _temel_kriterler iç içe `from ui import ...` yaptığı için üsleri
    # modül nesneleri üzerinden monkeypatchle (canlı users/ dosyalarına dokunma).
    from ui import firsat_avcilari as fa
    from ui import pazar_korumasi as pk
    from ui import statistiksel_edge as se

    _gecerli_rb(monkeypatch)
    monkeypatch.setattr(pk, "veri_hazir", lambda *a, **k: {"ok": True, "eksik": []})
    monkeypatch.setattr(pk, "olculen_kayma", lambda *a, **k: {
        "n": 40, "medyan_pct": -0.12, "ortalama_pct": -0.3,
        "kaynak": "ölçülen", "order_sent": False})
    monkeypatch.setattr(pk, "maliyet_pct", lambda *a, **k: {
        "toplam_pct": 0.5, "komisyon_pct": 0.4, "kayma_pct": 0.0,
        "marj_pct": 0.1, "kayma_kaynagi": "ölçülen",
        "komisyon_kaynagi": "canlı bursa"})
    monkeypatch.setattr(se, "analiz", lambda s: {
        "izin": True, "tur": "dip_donusu", "neden": "test",
        "atr_pct": 1.0, "dip_ort_pct": 0.8})
    monkeypatch.setattr(fa, "izinli", lambda s: True)


def _insan_arm(monkeypatch, user: str = "testu") -> dict:
    """P0-12: yetki YALNIZCA insan eylemiyle arm edilir (insan kilidi taklidi)."""
    monkeypatch.setattr(og, "insan_kilidi", lambda: True)
    onay = og.canli_bayraklar()["onay_ifadesi"]
    r = oy.arm_canli(yol="insan_kilidi", user=user, phrase=onay)
    assert r.get("ok") is True, r
    return r


def test_kanit_yoksa_yetki_acilmaz(monkeypatch, tmp_path):
    _guc_oluştur(tmp_path, monkeypatch)
    # KANIT (edge_verdict) GO değilse yetki AÇILMAZ, düşer düşmez KAPANIR.
    (tmp_path / "edge_verdict.json").write_text(
        json.dumps({"go": False, "dsr": 0.0, "pbo": 0.5,
                    "oos_expectancy": -0.03, "trades": 13,
                    "max_drawdown_pct": None,
                    "measured_at": datetime.now().isoformat(),
                    "code_version": KOD, "paper_go": False,
                    "human_audit_ok": False,
                    "failed_criteria": ["DSR 0.000 < 0.95"]},
                   ensure_ascii=False), encoding="utf-8")
    res = oy.degerlendir(force=True)
    assert res["armed"] is False
    assert oy.hazir() is False


def test_kanit_gecince_otonom_kendi_acar(monkeypatch, tmp_path):
    _guc_oluştur(tmp_path, monkeypatch)
    _temel_gecerli(monkeypatch)
    res = oy.degerlendir(sembol="BTC_TRY",
                         stat={"izin": True, "tur": "dip_donusu",
                               "neden": "test", "atr_pct": 1.0},
                         force=True)
    # P0-12: kanıt geçince yalnızca ÖNERİ üretilir; yetki kendiliğinden AÇILMAZ.
    assert res["armed"] is False
    assert (res.get("oneri") or {}).get("kademe") in ("A", "B")
    assert ke.auto_status("testu").get("aktif") is not True
    # İnsan arm edince yetki ve kota açılır; iz insan eyleminden gelir.
    _insan_arm(monkeypatch)
    st = oy._durum_oku()
    assert st["armed"] is True
    assert st["edge_sha256"] == oy.edge_sha256()
    assert st["arm_yolu"] == "insan_kilidi" and st["armed_by"] == "testu"
    st_auto = ke.auto_status("testu")
    assert st_auto.get("aktif") is True
    # Merkezi kapı artık otonom kaynakla GO.
    assert og.status()["go"] is True
    assert og.status()["kaynak"] in ("otonom", "insan")
    assert oy.hazir() is True, og.canli_yetki()


def test_kademe_c_kar_merkezli_kesif_yetkisi(monkeypatch, tmp_path):
    """::DEV — FDR reddetse bile etki büyüklüğü maliyetin katlarıysa,
    yalnızca %0.25 riskle ve 30 dk'lık kendi yetkisiyle gerçek alım açılır.
    Kademe A geçemez (makine denetimi yok), Kademe B de geçemez
    (FDR izni yok), Kademe C AÇAR.
    """
    _guc_oluştur(tmp_path, monkeypatch)
    _temel_gecerli(monkeypatch)
    from ui import firsat_avcilari as fa

    # Kademe A ve B'yi devre dışı bırak: makine denetimi ok=False.
    (tmp_path / "otonom_denetim.json").write_text(
        json.dumps({"ok": False, "ts": 0, "edge_sha256": "",
                    "code_version": "", "ihlaller": ["test: denetim yok"]}),
        encoding="utf-8")
    monkeypatch.setattr(oy, "makine_denetimi",
                       lambda: {"ok": False, "verdict": "NO-GO",
                                "ihlaller": ["test: denetim yok"]})

    monkeypatch.setattr(fa, "izinli", lambda s: False)
    monkeypatch.setattr(fa, "_yukle", lambda: {
        "detaylar": [{"sembol": "VANA_TRY", "likidite_usd": 735000.0}]})
    stat = {"izin": True, "tur": "momentum", "neden": "test",
            "holdout_ort_pct": 4.55, "maliyet_pct": 0.7,
            "mom_olay": 14, "p_value": 0.271, "atr_pct": 7.5}
    res = oy.degerlendir(sembol="VANA_TRY", stat=stat, force=True)
    assert res["armed"] is False
    assert (res.get("oneri") or {}).get("kademe") == "C"
    _insan_arm(monkeypatch)
    assert oy.hazir() is True
    assert og.otonom_armed() is True
    assert og.status()["go"] is True


def test_kademe_c_zayif_edge_red(monkeypatch, tmp_path):
    _guc_oluştur(tmp_path, monkeypatch)
    _temel_gecerli(monkeypatch)
    from ui import firsat_avcilari as fa

    monkeypatch.setattr(oy, "makine_denetimi",
                       lambda: {"ok": False, "verdict": "NO-GO",
                                "ihlaller": ["test"]})
    monkeypatch.setattr(fa, "izinli", lambda s: False)
    stat = {"izin": True, "tur": "momentum", "neden": "test",
            "holdout_ort_pct": 0.2, "maliyet_pct": 0.7,
            "mom_olay": 14, "p_value": 0.9, "atr_pct": 1.0}
    res = oy.degerlendir(sembol="SKY_TRY", stat=stat, force=True)
    assert res["armed"] is False


def test_kanal_dusunce_aninda_kapanir(monkeypatch, tmp_path):
    _guc_oluştur(tmp_path, monkeypatch)
    _temel_gecerli(monkeypatch)
    oy.degerlendir(sembol="BTC_TRY",
                   stat={"izin": True, "tur": "dip_donusu",
                         "neden": "t", "atr_pct": 1.0},
                   force=True)
    _insan_arm(monkeypatch)
    assert oy.hazir() is True
    # Kanıt düşsün: edge dosyası değişir (SHA256 bağı kopar).
    edge = oy.EDGE_FILE.read_text(encoding="utf-8")
    edge = edge.replace('"dsr": 1.4', '"dsr": 0.5')
    oy.EDGE_FILE.write_text(edge, encoding="utf-8")
    res = oy.degerlendir(force=True)
    assert res["armed"] is False
    assert oy.hazir() is False
    assert og.status()["go"] is False


def test_kill_switch_her_zaman_ustundur(monkeypatch, tmp_path):
    _guc_oluştur(tmp_path, monkeypatch)
    _temel_gecerli(monkeypatch)
    oy.degerlendir(sembol="BTC_TRY",
                   stat={"izin": True, "tur": "dip_donusu",
                         "neden": "t", "atr_pct": 1.0},
                   force=True)
    _insan_arm(monkeypatch)
    (tmp_path / "KILL_SWITCH").write_text("test", encoding="utf-8")
    assert oy.hazir() is False
    assert og.status()["go"] is False
    # Kill kalkınca yetki yeniden doğrulanır.
    (tmp_path / "KILL_SWITCH").unlink()
    assert oy.hazir() is True


def test_makine_denetimi_kaniti_hashe_baglir(monkeypatch, tmp_path):
    _guc_oluştur(tmp_path, monkeypatch)
    d1 = oy.makine_denetimi()
    assert d1["ok"] is True and d1["ihlaller"] == []
    data = json.loads(oy.EDGE_FILE.read_text(encoding="utf-8"))
    # Eşleşen hash + taze denetim → kabul.
    assert og._makine_denetim_gecti(data) is True
    # Kanıt dosyası değişir → hash kopar, makine denetimi reddeder.
    (tmp_path / "edge_verdict.json").write_text(
        json.dumps({"go": True, "dsr": 9, "pbo": 0.0,
                    "oos_expectancy": 1, "trades": 99,
                    "max_drawdown_pct": 1,
                    "measured_at": datetime.now().isoformat(),
                    "code_version": KOD, "paper_go": True,
                    "human_audit_ok": False, "failed_criteria": []},
                   ensure_ascii=False),
        encoding="utf-8")
    assert og._makine_denetim_gecti(data) is False


def test_uzeri_dolunca_kendiliinden_kapanir(monkeypatch, tmp_path):
    _guc_oluştur(tmp_path, monkeypatch)
    _temel_gecerli(monkeypatch)
    oy.degerlendir(sembol="ETH_TRY",
                   stat={"izin": True, "tur": "momentum",
                         "neden": "t", "atr_pct": 1.0},
                   force=True)
    _insan_arm(monkeypatch)
    assert oy.hazir() is True
    # 49 sn ilerle → süre dolsun.
    monkeypatch.setattr(oy.time, "time", lambda: oy._durum_oku()["expires"] + 1.0)
    assert oy.hazir() is False


def test_satis_kota_onaya_bagli_degildir(monkeypatch, tmp_path):
    _guc_oluştur(tmp_path, monkeypatch)
    p = tmp_path / "gercek_poz.json"
    p.write_text(json.dumps({"BTC_TRY": {"user": "testu", "qty": 0.01,
                                         "entry": 3000000.0,
                                         "peak": 3100000.0,
                                         "ts": oy.time.time()}}),
                 encoding="utf-8")
    monkeypatch.setattr(ke, "REAL_POS_FILE", p)
    monkeypatch.setattr(ke, "auto_status", lambda u: {"ok": True,
                                                      "aktif": False})
    monkeypatch.setattr(ke, "order_gate", og)
    monkeypatch.setattr(og, "trip_reason", lambda: "")
    monkeypatch.setattr(og, "arm_user_order",
                        lambda **kw: (True, "test-izin"))
    sonuc = ke.place_auto_sell(
        "testu", symbol="BTC_TRY", qty=0.01, price=3000000.0,
        reason="izleyen_atr_stop")
    # Kota kapalı bile olsa, sistemin kendi pozisyonu SATILIR.
    assert sonuc.get("ok") is not False or "Otonom onay yok" not in str(
        sonuc.get("reason"))
    # Yabancı/dış varlık (kayıt YOK) satılmaz.
    sonuc2 = ke.place_auto_sell(
        "testu", symbol="DOGC_TRY", qty=1.0, price=10.0)
    assert sonuc2.get("ok") is False
    assert "Sistem pozisyonu değil" in str(sonuc2.get("reason"))


def test_gorunur_durum_sahiplik_dogrulur(monkeypatch, tmp_path):
    """Pozisyon başka hesaba aittiyse satış reddedilir."""
    _guc_oluştur(tmp_path, monkeypatch)
    p = tmp_path / "poz.json"
    p.write_text(json.dumps({"BTC_TRY": {"user": "baskasi", "qty": 0.01,
                                        "entry": 1.0, "peak": 1.0,
                                        "ts": 0.0}}), encoding="utf-8")
    monkeypatch.setattr(ke, "REAL_POS_FILE", p)
    monkeypatch.setattr(ke, "order_gate", og)
    monkeypatch.setattr(og, "trip_reason", lambda: "")
    monkeypatch.setattr(og, "arm_user_order",
                        lambda **kw: (True, "test-izin"))
    monkeypatch.setattr(ke, "_write", lambda row: row)
    res = ke.place_auto_sell("bu", symbol="BTC_TRY", qty=0.01, price=1.0)
    assert res.get("ok") is False
    assert "başka hesaba ait" in str(res.get("reason"))
