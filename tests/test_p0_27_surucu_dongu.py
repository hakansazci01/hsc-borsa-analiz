"""P0-27 — sürücü DURMADAN çalışır, kısır döngüye girmez.

Üç kural sabitlenir:

1. Bir turda istisna çıksa bile döngü devam eder (yoksa watchdog süreci
   yeniden başlatır → başlat-düş kısır döngüsü).
2. Tur aralığı ALT SINIRIN altına inemez (0 aralık = CPU yakan boş döngü).
3. `--tur N` verilince döngü N turda BİTER (sayaç ilk turda takılmaz).

Ağ YOK, emir YOK: `tur`/`tek_tur` taklit edilir, bekleme kısaltılır.
"""

from __future__ import annotations

from app.services import koruma_surucusu as ks
from ui import autonomous_ops as ops


# ------------------------------------------------------------ hata yutma
def test_guvenli_tur_istisnayi_yutar_ve_durum_yazar(monkeypatch):
    def patla(**kw):
        raise ValueError("bozuk kayit")

    monkeypatch.setattr(ks, "tur", patla)

    rapor = ks.guvenli_tur()

    assert rapor["ok"] is False
    assert rapor["reason_code"] == "ValueError"
    assert rapor["semboller"] == []
    assert ks.durum()["ok"] is False       # durum dosyası da hata yazar


def test_guvenli_tur_basarili_turu_degistirmez(monkeypatch):
    monkeypatch.setattr(ks, "tur", lambda **kw: {"ok": True, "tur": 7})

    assert ks.guvenli_tur() == {"ok": True, "tur": 7}


# ------------------------------------------------ bekleme: alt sınır/tavan
def test_bekleme_alt_sinir_sifir_araligi_engeller():
    assert ks.ARALIK_MIN_SN > 0
    assert ks._bekleme_sn(0, 0) == ks.ARALIK_MIN_SN
    assert ks._bekleme_sn(-30, 0) == ks.ARALIK_MIN_SN
    assert ks._bekleme_sn(30, 0) == 30.0


def test_bekleme_hata_serisinde_geri_cekilir_ve_tavan_yok_asmaz():
    assert ks._bekleme_sn(30, 1) == 60.0
    assert ks._bekleme_sn(30, 2) == 120.0
    assert ks._bekleme_sn(30, 99) == ks.BEKLEME_TAVAN_SN


# ------------------------------------------------------------ döngü sürekliliği
def test_baslat_tek_tur_patlarsa_dongu_surrer(monkeypatch):
    sayac = {"n": 0}

    def patla(**kw):
        sayac["n"] += 1
        raise RuntimeError("db kapali")

    monkeypatch.setattr(ks, "tek_tur", patla)
    monkeypatch.setattr(ks, "_bekle", lambda sn, dur=None: None)

    sonuc = ks.baslat(aralik_sn=30.0, dur=lambda: sayac["n"] >= 2)

    assert sayac["n"] == 2               # ikinci tur da koştu (çökmedi)
    assert sonuc["son"] == {"ok": False, "reason_code": "RuntimeError",
                            "tur": 0}
    assert sonuc["durdu"] is True


def test_baslat_sifir_araligi_alt_sinira_yukseltir(monkeypatch):
    bekleme = {"sn": None}

    def kaydet(sn, dur=None):
        bekleme["sn"] = sn

    monkeypatch.setattr(ks, "tek_tur", lambda **kw: {"ok": True, "tur": 1})
    monkeypatch.setattr(ks, "_bekle", kaydet)

    ks.baslat(aralik_sn=0.0, tek_tur_sn=2)

    assert bekleme["sn"] == ks.ARALIK_MIN_SN


def test_main_tur_siniri_sonsuz_donguye_girmez(monkeypatch):
    cagri = {"n": 0}

    def sahte(**kw):
        cagri["n"] += 1
        return {"ok": True, "tur": cagri["n"],
                "toparlama": {"ok": True}, "semboller": []}

    monkeypatch.setattr(ks, "guvenli_tur", sahte)
    monkeypatch.setattr(ks, "_bekle", lambda sn, dur=None: None)

    assert ks.main(["--tur", "2"]) == 0
    assert cagri["n"] == 2


def test_main_hata_olsa_da_tur_sinirina_kadar_doner(monkeypatch):
    cagri = {"n": 0}

    def sahte(**kw):
        cagri["n"] += 1
        return {"ok": cagri["n"] > 1, "tur": cagri["n"],
                "toparlama": {"ok": True}, "semboller": []}

    monkeypatch.setattr(ks, "guvenli_tur", sahte)
    monkeypatch.setattr(ks, "_bekle", lambda sn, dur=None: None)

    assert ks.main(["--tur", "3"]) == 0
    assert cagri["n"] == 3


# ------------------------------------------------- watchdog: restart fırtınası
def test_restart_firtinasi_baslatmayi_erteler(monkeypatch, tmp_path):
    monkeypatch.setattr(ops, "RESTART_DOSYA", tmp_path / "restarts.json")
    modul = "ui.test_modul"

    assert ops._restart_engelledi(modul) is False
    for _ in range(ops.RESTART_ESIK):
        ops._restart_izle(modul)

    assert ops._restart_engelledi(modul) is True


def test_restart_firtinasi_baska_modulu_etkilemez(monkeypatch, tmp_path):
    monkeypatch.setattr(ops, "RESTART_DOSYA", tmp_path / "restarts.json")

    for _ in range(ops.RESTART_ESIK):
        ops._restart_izle("ui.cok_dusen")

    assert ops._restart_engelledi("ui.cok_dusen") is True
    assert ops._restart_engelledi("ui.saglam") is False


# ------------------------------------------------- tek örnek kilidi (çift sürücü)
def test_kilit_canli_surucuya_ikinci_kopyayi_engeller(monkeypatch, tmp_path):
    import os

    dis_pid = os.getppid()                               # yaşayan BAŞKA PID
    kilit = tmp_path / "KORUMA_SURUCUSU.lock"
    kilit.write_text(str(dis_pid), encoding="utf-8")
    monkeypatch.setattr(ks, "LOCK", kilit)

    assert ks.kilit_al() is False
    assert kilit.read_text(encoding="utf-8") == str(dis_pid)


def test_kilit_olu_pid_kalirsa_devralinir(monkeypatch, tmp_path):
    kilit = tmp_path / "KORUMA_SURUCUSU.lock"
    kilit.write_text("999999", encoding="utf-8")           # ölü PID
    monkeypatch.setattr(ks, "LOCK", kilit)

    assert ks.kilit_al() is True
    assert kilit.read_text(encoding="utf-8") == str(__import__("os").getpid())


def test_kilit_birakilinca_yeniden_alinir(monkeypatch, tmp_path):
    monkeypatch.setattr(ks, "LOCK", tmp_path / "KORUMA_SURUCUSU.lock")

    assert ks.kilit_al() is True
    assert ks.kilit_al() is False
    ks.kilit_birak()
    assert ks.kilit_al() is True


def test_ikinci_surucu_surec_hemen_cikar(monkeypatch, tmp_path):
    """Kilit başkasındayken main() tur koşmaz, 0 ile çıkar (çift emir yok)."""
    import os

    kilit = tmp_path / "KORUMA_SURUCUSU.lock"
    kilit.write_text(str(os.getppid()), encoding="utf-8")
    monkeypatch.setattr(ks, "LOCK", kilit)
    cagri = {"n": 0}
    monkeypatch.setattr(ks, "guvenli_tur",
                        lambda **kw: cagri.__setitem__("n", cagri["n"] + 1) or
                        {"ok": True, "tur": 1})

    assert ks.main(["--tur", "2"]) == 0
    assert cagri["n"] == 0


def test_eski_restart_kayitlari_pencere_disi_kalir(monkeypatch, tmp_path):
    import json
    import time

    dosya = tmp_path / "restarts.json"
    eski = time.time() - (ops.RESTART_PENCERE_SN + 60)
    dosya.write_text(json.dumps({"ui.test_modul": [eski, eski, eski]}),
                     encoding="utf-8")
    monkeypatch.setattr(ops, "RESTART_DOSYA", dosya)

    assert ops._restart_engelledi("ui.test_modul") is False
