"""P0-54 — BİRLEŞİK PAROLA SAYACI + PAROLASIZ YEDEK UYARISI testleri.

Tüm testler ``tmp_path`` içinde kendi DUMMY sırlarıyla çalışır; canlı
``users/`` dosyaları okunmaz/yazılmaz. Zaman ``simdi=`` ile enjekte edilir.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from ui import auth
from ui import backup_recovery as br
from ui import giris_kilidi as kilit

PAROLA = "Cok-Gizli-Parola-54!"
YANLIS = "Yanlis-Parola-54!"
KULLANICI = "p054_kullanici"
GIRIS_SIFRE = "Dogru-Giris-Parola-54!"

DUMMY_MASTER = b"dummy-master-key-p054-0123456789abcdef0123456789"
DUMMY_CONSENT = b"dummy-consent-secret-p054-DO-NOT-LEAK"
DUMMY_ACCOUNTS = b'{"p054":{"pw":"dummy-hash"}}'


def _kaynak(tmp: Path) -> Path:
    src = tmp / "users"
    src.mkdir(parents=True, exist_ok=True)
    (src / "decision_ledger.jsonl").write_text('{"decision":"grid"}\n', encoding="utf-8")
    (src / "admin_master.key").write_bytes(DUMMY_MASTER)
    (src / "consent_secret").write_bytes(DUMMY_CONSENT)
    (src / "accounts.json").write_bytes(DUMMY_ACCOUNTS)
    return src


def _ortam(monkeypatch, tmp_path):
    """Sayaç ve yedek yollarını tmp_path'e yönlendir; parolalı yedek üret."""
    monkeypatch.setattr(kilit, "STATE_FILE", tmp_path / "parola_sayaci.json")
    monkeypatch.setattr(kilit, "LEGACY_STATE_FILE", tmp_path / "giris_kilidi.json")
    src = _kaynak(tmp_path)
    root = tmp_path / "backups"
    yedek = br.create_backup(user_dir=src, root=root, password=PAROLA)
    assert yedek["ok"] is True and yedek["secrets_encrypted"] is True
    return Path(yedek["path"]), tmp_path / "geri", src


def _bos(hedef: Path) -> bool:
    return not hedef.exists() or not any(hedef.rglob("*"))


# ---------------------------------------------- 1) yanlış parola sayacı + bekleme
def test_uc_yanlis_parola_sayaci_artar_ve_esikte_bekleme_baslar(monkeypatch, tmp_path):
    yedek, hedef, _ = _ortam(monkeypatch, tmp_path)
    t0 = 1_800_000_000.0

    for beklenen in (1, 2, 3):
        sonuc = br.restore_test(yedek, hedef, password=YANLIS, simdi=t0)
        assert sonuc["ok"] is False and sonuc["reason"] == "sifre_yanlis"
        assert sonuc["secrets_restored"] == 0
        assert _bos(hedef)
        durum = kilit.durum("", simdi=t0, alan=kilit.ALAN_YEDEK)
        assert durum["ok"] is True and durum["fails"] == beklenen
        assert durum["kalan_sn"] == 0.0

    # 5. yanlış deneme → 60 sn kilit; kilitliyken doğru parola da reddedilir.
    for _ in range(2):
        br.restore_test(yedek, hedef, password=YANLIS, simdi=t0)
    durum = kilit.durum("", simdi=t0, alan=kilit.ALAN_YEDEK)
    assert durum["ok"] is False and durum["fails"] == 5
    assert durum["kalan_sn"] == pytest.approx(60.0)
    kilitli = br.restore_test(yedek, hedef, password=PAROLA, simdi=t0)
    assert kilitli["ok"] is False and kilitli["reason"] == "giris_kilitli"
    assert _bos(hedef)

    # 10 → 300 sn, 20 → 900 sn (aynı ortak sayaç merdiveni).
    for _ in range(5):
        kilit.yedek_basarisiz(simdi=t0)
    assert kilit.durum("", simdi=t0, alan=kilit.ALAN_YEDEK)["kalan_sn"] == pytest.approx(300.0)
    for _ in range(10):
        kilit.yedek_basarisiz(simdi=t0)
    assert kilit.durum("", simdi=t0, alan=kilit.ALAN_YEDEK)["kalan_sn"] == pytest.approx(900.0)


# --------------------------------------------------------- 2) doğru parola sıfırlar
def test_dogru_parola_sayaci_sifirlar(monkeypatch, tmp_path):
    yedek, hedef, _ = _ortam(monkeypatch, tmp_path)
    t0 = 1_800_000_000.0

    for _ in range(3):
        br.restore_test(yedek, hedef, password=YANLIS, simdi=t0)
    assert kilit.durum("", simdi=t0, alan=kilit.ALAN_YEDEK)["fails"] == 3

    sonuc = br.restore_test(yedek, hedef, password=PAROLA, simdi=t0)
    assert sonuc["ok"] is True and sonuc["secrets_restored"] == 3
    durum = kilit.durum("", simdi=t0, alan=kilit.ALAN_YEDEK)
    assert durum["ok"] is True and durum["fails"] == 0

    # Sıfırlandıktan sonra ilk yanlış deneme sayacı 1'den başlatır.
    br.restore_test(yedek, tmp_path / "geri2", password=YANLIS, simdi=t0)
    assert kilit.durum("", simdi=t0, alan=kilit.ALAN_YEDEK)["fails"] == 1


# ------------------------------------------- 3) giriş + yedek aynı sayacı paylaşır
def test_giris_ve_yedek_denemeleri_ayni_sayaci_paylasir(monkeypatch, tmp_path):
    yedek, hedef, _ = _ortam(monkeypatch, tmp_path)
    import ui.sifre_kasasi as kasa

    monkeypatch.setattr(kasa, "sakla", lambda *a, **k: None)
    auth.register(KULLANICI, GIRIS_SIFRE)

    # 2 hatalı giriş + 2 hatalı yedek parolası = ORTAK sayaç 4.
    for _ in range(2):
        with pytest.raises(ValueError):
            auth.login(KULLANICI, "yanlis-giris-parolasi")
    t = time.time()
    for _ in range(2):
        sonuc = br.restore_test(yedek, hedef, password=YANLIS, simdi=t)
        assert sonuc["ok"] is False and sonuc["reason"] == "sifre_yanlis"
    durum = kilit.durum(KULLANICI, simdi=t)
    assert durum["ok"] is True and durum["fails"] == 4

    # 5. deneme girişte: ortak sayaç kilitlendi → hem giriş hem yedek kilitli.
    with pytest.raises(ValueError):
        auth.login(KULLANICI, "yanlis-giris-parolasi")
    durum = kilit.durum(KULLANICI, simdi=time.time())
    assert durum["ok"] is False and durum["kalan_sn"] > 0
    assert kilit.durum("", simdi=t, alan=kilit.ALAN_YEDEK)["ok"] is False
    with pytest.raises(ValueError):
        auth.login(KULLANICI, GIRIS_SIFRE)       # doğru parola da reddedilir
    kilitli = br.restore_test(yedek, hedef, password=PAROLA, simdi=t)
    assert kilitli["ok"] is False and kilitli["reason"] == "giris_kilitli"
    assert _bos(hedef)


# ------------------------------------------------------ 4) süre dolunca tekrar izin
def test_sure_dolunca_tekrar_denemeye_izin(monkeypatch, tmp_path):
    yedek, hedef, _ = _ortam(monkeypatch, tmp_path)
    t0 = 1_800_000_000.0

    for _ in range(5):
        br.restore_test(yedek, hedef, password=YANLIS, simdi=t0)
    assert kilit.durum("", simdi=t0, alan=kilit.ALAN_YEDEK)["ok"] is False

    erken = br.restore_test(yedek, hedef, password=PAROLA, simdi=t0 + 59)
    assert erken["ok"] is False and erken["reason"] == "giris_kilitli"
    assert _bos(hedef)

    sonra = br.restore_test(yedek, hedef, password=PAROLA, simdi=t0 + 61)
    assert sonra["ok"] is True and sonra["secrets_restored"] == 3
    assert kilit.durum("", simdi=t0 + 61, alan=kilit.ALAN_YEDEK)["fails"] == 0


# --------------------------------------------- 5) bozuk yedek/sayaç fail-closed
def test_yedek_ve_sayac_bozuksa_fail_closed(monkeypatch, tmp_path):
    yedek, hedef, src = _ortam(monkeypatch, tmp_path)

    # (a) Bozuk manifest → geri yükleme reddedilir, hedefe hiçbir şey yazılmaz.
    (yedek / br.MANIFEST).write_text("{bozuk json", encoding="utf-8")
    sonuc = br.restore_test(yedek, hedef, password=PAROLA)
    assert sonuc["ok"] is False and sonuc["reason"] == "geri_yukleme:yedek_gecersiz"
    assert _bos(hedef)

    # (b) Sayaç dosyası bozuk → durum okunamaz; doğru parola bile RED (fail-closed).
    temiz = Path(br.create_backup(user_dir=src, root=tmp_path / "backups2",
                                  password=PAROLA)["path"])
    kilit.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    kilit.STATE_FILE.write_text("{bozuk json", encoding="utf-8")
    assert kilit.yedek_kontrol()["reason_code"] == kilit.KOD_OKUNAMADI
    hedef2 = tmp_path / "geri2"
    sonuc2 = br.restore_test(temiz, hedef2, password=PAROLA)
    assert sonuc2["ok"] is False and sonuc2["reason"] == kilit.KOD_OKUNAMADI
    assert _bos(hedef2)

    # (c) Bozuk şifreli zarf → red, hedefe yazım yok.
    temiz2 = Path(br.create_backup(user_dir=src, root=tmp_path / "backups3",
                                   password=PAROLA)["path"])
    kilit.STATE_FILE.unlink()
    (temiz2 / br.SECRETS_ENVELOPE).write_bytes(b"bu bir zarf degil")
    hedef3 = tmp_path / "geri3"
    sonuc3 = br.restore_test(temiz2, hedef3, password=PAROLA)
    assert sonuc3["ok"] is False
    assert sonuc3["reason"] in ("sifreli_metin_bozuk", "zarf_gecersiz", "geri_yukleme:yedek_gecersiz")
    assert _bos(hedef3)


# ------------------------------------------- 6) eski giris_kilidi.json okunur
def test_eski_giris_kilidi_json_okunur(monkeypatch, tmp_path):
    monkeypatch.setattr(kilit, "STATE_FILE", tmp_path / "parola_sayaci.json")
    eski_yol = tmp_path / "giris_kilidi.json"
    monkeypatch.setattr(kilit, "LEGACY_STATE_FILE", eski_yol)
    t0 = 1_800_000_000.0
    eski = {
        "surum": 1,
        "kullanicilar": {"hakan": {"fails": 5, "son": t0 - 10.0,
                                   "locked_until": t0 + 50.0}},
        "surec": {"fails": 5, "locked_until": 0.0, "son": t0 - 10.0},
    }
    eski_yol.write_text(json.dumps(eski), encoding="utf-8")

    durum = kilit.durum("hakan", simdi=t0)
    assert durum["ok"] is False and durum["reason_code"] == "giris_kilitli"
    assert durum["kalan_sn"] == pytest.approx(50.0)
    assert not (tmp_path / "parola_sayaci.json").exists()

    # İlk yazım yeni dosyaya gider; eski dosya yerinde kalır (bozulmaz).
    kilit.basarisiz("baska", simdi=t0)
    assert (tmp_path / "parola_sayaci.json").exists()
    assert json.loads(eski_yol.read_text(encoding="utf-8")) == eski


# --------------------------------- 7) parolasız yedek sırrı sessizce kopyalamaz
def test_parolasiz_yedek_sessiz_kopya_yok_ve_uyari_kodu(monkeypatch, tmp_path):
    monkeypatch.setattr(kilit, "STATE_FILE", tmp_path / "parola_sayaci.json")
    monkeypatch.setattr(kilit, "LEGACY_STATE_FILE", tmp_path / "giris_kilidi.json")
    src = _kaynak(tmp_path)
    root = tmp_path / "backups"

    sonuc = br.create_backup(user_dir=src, root=root)
    assert sonuc["ok"] is True
    assert sonuc["secrets_encrypted"] is False
    assert sonuc["secrets_reason"] == br.REASON_NO_PASSWORD == "sifreleme_parolasi_yok"
    yedek = Path(sonuc["path"])
    assert not (yedek / br.SECRETS_ENVELOPE).exists()
    for p in root.rglob("*"):
        if p.is_file():
            ham = p.read_bytes()
            for sir in (DUMMY_MASTER, DUMMY_CONSENT, DUMMY_ACCOUNTS):
                assert sir not in ham, f"düz sır sızdı: {p.name}"
            assert PAROLA.encode() not in ham
    # Parolasız çağrı yanlış parola denemesi değildir: sayaç artmaz/kurulmaz.
    assert kilit.durum("", simdi=1_800_000_000.0, alan=kilit.ALAN_YEDEK)["fails"] == 0
