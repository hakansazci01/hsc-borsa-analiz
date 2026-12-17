"""P0-18 — ŞİFRELİ SIR YEDEĞİ: yedek tek başına yetki vermez.

Tüm testler ``tmp_path`` içinde kendi DUMMY sırlarıyla çalışır; canlı
``users/`` dosyaları okunmaz/yazılmaz (conftest sandbox kanıtı geçerlidir).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path

import pytest

from ui import backup_crypto as bc
from ui import backup_recovery as br

PAROLA = "Cok-Gizli-Parola-42!"
DUMMY_MASTER = b"dummy-master-key-0123456789abcdef0123456789abcdef"
DUMMY_CONSENT = b"dummy-consent-secret-DO-NOT-LEAK"
DUMMY_ACCOUNTS = b'{"dummy":{"pw":"dummy-hash","vault":"dummy-blob"}}'
SIR_ICERIK = {"admin_master.key": DUMMY_MASTER,
              "consent_secret": DUMMY_CONSENT,
              "accounts.json": DUMMY_ACCOUNTS}


def _sir_icerik(ad: str) -> bytes:
    """SECRET_FILES'a yeni dosya eklenince test de otomatik kapsar."""
    return SIR_ICERIK.get(ad, b"DUMMY-" + ad.encode())


SIR_BAYTLARI = tuple(_sir_icerik(ad) for ad in br.SECRET_FILES)


def _kaynak(tmp: Path, *, sirlar: bool = True) -> Path:
    src = tmp / "users"
    src.mkdir(parents=True, exist_ok=True)
    (src / "decision_ledger.jsonl").write_text('{"decision":"grid"}\n', encoding="utf-8")
    (src / "session_commands.json").write_text('{"commands":[]}', encoding="utf-8")
    if sirlar:
        # SECRET_FILES büyüyünce fixture da otomatik büyür (P0-68: kasa dosyası).
        for ad in br.SECRET_FILES:
            (src / ad).write_bytes(_sir_icerik(ad))
    return src


def _yedek_dosyalari(kok: Path) -> list[Path]:
    return [p for p in kok.rglob("*") if p.is_file()]


def _hedef_bos(hedef: Path) -> bool:
    return not hedef.exists() or not any(hedef.rglob("*"))


def _manifest(yedek: Path) -> dict:
    return json.loads((yedek / br.MANIFEST).read_text(encoding="utf-8"))


# ------------------------------------------------ 1) sırlar yedekte DÜZ geçmez
def test_sir_baytlari_yedekte_duz_gecmiyor(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"

    sonuc = br.create_backup(user_dir=src, root=kok, password=PAROLA)

    assert sonuc["ok"] is True and sonuc["secrets_encrypted"] is True
    assert sorted(sonuc["secret_files"]) == sorted(br.SECRET_FILES)
    yedek = Path(sonuc["path"])
    assert (yedek / br.SECRETS_ENVELOPE).is_file()
    # Düz sır dosyası yedeğe HİÇ kopyalanmadı.
    for ad in br.SECRET_FILES:
        assert not (yedek / ad).exists()
    # Hiçbir yedek dosyasının baytlarında sır da parola da yok.
    for p in _yedek_dosyalari(kok):
        ham = p.read_bytes()
        for sir in SIR_BAYTLARI:
            assert sir not in ham, f"düz sır sızdı: {p.name}"
        assert PAROLA.encode() not in ham, f"parola sızdı: {p.name}"
    # Manifest doğrulanabilir; şifreli metin hash'i tutuyor.
    v = br.verify_backup(kok)
    assert v["ok"] is True and v["valid"] is True


def test_zarf_basligi_parola_icermez_ve_rastgeledir(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"
    sonuc = br.create_backup(user_dir=src, root=kok, password=PAROLA)
    zarf = (Path(sonuc["path"]) / br.SECRETS_ENVELOPE).read_bytes()

    baslik = bc.baslik_oku(zarf)
    assert baslik["magic"] == bc.MAGIC and baslik["v"] == bc.VERSION
    assert baslik["kdf"] == "scrypt" and baslik["dklen"] == 32
    assert baslik["n"] == bc.SCRYPT_N and baslik["r"] == bc.SCRYPT_R
    assert PAROLA not in zarf.decode("ascii")
    assert baslik["salt"] and baslik["nonce"]


# -------------------------------------------- 2) parola yoksa DÜZ KOPYA YOK
def test_parola_yoksa_sirlar_yedefe_konmaz(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"

    sonuc = br.create_backup(user_dir=src, root=kok)

    assert sonuc["ok"] is True                      # kanıt dosyaları yedeklenir
    assert sonuc["secrets_encrypted"] is False
    assert sonuc["secrets_reason"] == br.REASON_NO_PASSWORD
    assert sonuc["secret_files"] == list(br.SECRET_FILES)
    yedek = Path(sonuc["path"])
    assert not (yedek / br.SECRETS_ENVELOPE).exists()
    assert not (yedek / "admin_master.key").exists()
    for p in _yedek_dosyalari(kok):
        ham = p.read_bytes()
        for sir in SIR_BAYTLARI:
            assert sir not in ham, f"sırlar parolasız yedeğe sızdı: {p.name}"
    assert _manifest(yedek)["secrets_reason"] == br.REASON_NO_PASSWORD


def test_sir_dosyasi_listede_verilse_de_duz_kopyalanmaz(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"

    sonuc = br.create_backup(user_dir=src, root=kok,
                             files=["decision_ledger.jsonl", "admin_master.key",
                                    "consent_secret"])

    assert sonuc["ok"] is True and sonuc["secrets_encrypted"] is False
    assert sonuc["secrets_reason"] == br.REASON_NO_PASSWORD
    yedek = Path(sonuc["path"])
    assert not (yedek / "admin_master.key").exists()
    for p in _yedek_dosyalari(kok):
        assert DUMMY_MASTER not in p.read_bytes()


# --------------------------------------------- 3) doğru parola: bayt bayt aynı
def test_dogru_parola_roundtrip_bayt_esit(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"
    yedek = Path(br.create_backup(user_dir=src, root=kok, password=PAROLA)["path"])
    hedef = tmp_path / "geri"

    sonuc = br.restore_test(yedek, hedef, password=PAROLA)

    assert sonuc["ok"] is True and sonuc["restored_files"] == 2
    assert sonuc["secrets_restored"] == len(br.SECRET_FILES)
    for ad in br.SECRET_FILES:
        assert (hedef / ad).read_bytes() == _sir_icerik(ad)
    assert (hedef / "decision_ledger.jsonl").read_bytes() == \
        (src / "decision_ledger.jsonl").read_bytes()
    # Şifreli zarf hedefe kopyalanmaz (yalnız çözülmüş sırlar).
    assert not (hedef / br.SECRETS_ENVELOPE).exists()


def test_geri_yuklenen_sirlar_dar_izin(tmp_path):
    """POSIX 0600 / Windows ACL: geri yüklenen sır dosyaları dar izinli."""
    from ui import dosya_izni as di
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"
    yedek = Path(br.create_backup(user_dir=src, root=kok, password=PAROLA)["path"])
    hedef = tmp_path / "geri"
    br.restore_test(yedek, hedef, password=PAROLA)

    for ad in ("admin_master.key", "consent_secret", "accounts.json"):
        fp = hedef / ad
        assert di.izin_dar_mi(fp) is True, ad
        if os.name != "nt":
            assert fp.stat().st_mode & 0o777 == 0o600


# ------------------------------------------------------ 4) AEAD ret kodları
def test_yanlis_parola_reddedilir_hedefe_yazilmaz(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"
    yedek = Path(br.create_backup(user_dir=src, root=kok, password=PAROLA)["path"])
    hedef = tmp_path / "geri"

    sonuc = br.restore_test(yedek, hedef, password="Yanlis-Parola-99")

    assert sonuc["ok"] is False and sonuc["reason"] == "sifre_yanlis"
    assert sonuc["secrets_restored"] == 0
    assert _hedef_bos(hedef)                     # HİÇBİR ŞEY yazılmadı


def test_parolasiz_geri_yukleme_reddedilir(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"
    yedek = Path(br.create_backup(user_dir=src, root=kok, password=PAROLA)["path"])
    hedef = tmp_path / "geri"

    sonuc = br.restore_test(yedek, hedef)

    assert sonuc["ok"] is False and sonuc["reason"] == br.REASON_NO_PASSWORD
    assert _hedef_bos(hedef)


def test_oynanmis_sifreli_metin_reddedilir(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"
    yedek = Path(br.create_backup(user_dir=src, root=kok, password=PAROLA)["path"])
    zarf_yolu = yedek / br.SECRETS_ENVELOPE
    zarf = json.loads(zarf_yolu.read_text(encoding="ascii"))
    ct = bytearray(base64.b64decode(zarf["ct"]))
    ct[0] ^= 0x01                                  # tek bit oynat
    zarf["ct"] = base64.b64encode(bytes(ct)).decode("ascii")
    zarf_yolu.write_text(json.dumps(zarf, sort_keys=True,
                                    separators=(",", ":")) + "\n", encoding="ascii")
    # Manifest hash'i de güncellenir: ret AEAD'den gelmeli, hash kontrolünden değil.
    m = _manifest(yedek)
    for e in m["files"]:
        if e["name"] == br.SECRETS_ENVELOPE:
            e["sha256"] = hashlib.sha256(zarf_yolu.read_bytes()).hexdigest()
    (yedek / br.MANIFEST).write_text(json.dumps(m), encoding="utf-8")
    hedef = tmp_path / "geri"

    sonuc = br.restore_test(yedek, hedef, password=PAROLA)

    assert sonuc["ok"] is False and sonuc["reason"] == "sifre_yanlis"
    assert _hedef_bos(hedef)


def test_bozuk_zarf_reddedilir(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"
    yedek = Path(br.create_backup(user_dir=src, root=kok, password=PAROLA)["path"])
    (yedek / br.SECRETS_ENVELOPE).write_bytes(b"bu bir zarf degil")
    m = _manifest(yedek)
    for e in m["files"]:
        if e["name"] == br.SECRETS_ENVELOPE:
            e["sha256"] = br._sha256(yedek / br.SECRETS_ENVELOPE)
    (yedek / br.MANIFEST).write_text(json.dumps(m), encoding="utf-8")
    hedef = tmp_path / "geri"

    sonuc = br.restore_test(yedek, hedef, password=PAROLA)

    assert sonuc["ok"] is False
    assert sonuc["reason"] in ("sifreli_metin_bozuk", "zarf_gecersiz")
    assert _hedef_bos(hedef)


def test_zarf_baglami_degisirse_cozulmez(tmp_path):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"
    yedek = Path(br.create_backup(user_dir=src, root=kok, password=PAROLA)["path"])
    zarf = (yedek / br.SECRETS_ENVELOPE).read_bytes()

    with pytest.raises(bc.ZarfHatasi) as hata:
        bc.zarf_ac(zarf, PAROLA, baglam="baska_yedek")
    assert hata.value.kod == "baglam_uyusmuyor"

    with pytest.raises(bc.SifreHatasi):
        bc.zarf_ac(zarf, "yanlis")
    with pytest.raises(bc.ZarfHatasi) as hata2:
        bc.zarf_ac(zarf, "")
    assert hata2.value.kod == "parola_yok"


# ------------------------------------- 5) aynı sır iki yedekte FARKLI şifreli metin
def test_ayni_sir_iki_yedekte_farkli_sifreli_metin(tmp_path):
    src = _kaynak(tmp_path)
    a = Path(br.create_backup(user_dir=src, root=tmp_path / "b1",
                              password=PAROLA)["path"])
    b = Path(br.create_backup(user_dir=src, root=tmp_path / "b2",
                              password=PAROLA)["path"])

    za = (a / br.SECRETS_ENVELOPE).read_bytes()
    zb = (b / br.SECRETS_ENVELOPE).read_bytes()
    assert za != zb                                  # rastgele salt + nonce

    ha, hb = bc.baslik_oku(za), bc.baslik_oku(zb)
    assert ha["salt"] != hb["salt"] and ha["nonce"] != hb["nonce"]
    # İkisi de aynı parolayla açılır ve aynı sırları verir.
    pa = json.loads(bc.zarf_ac(za, PAROLA, baglam=a.name).decode())
    pb = json.loads(bc.zarf_ac(zb, PAROLA, baglam=b.name).decode())
    assert pa == pb


# -------------------------------------- 6) eski format/çağıranlar bozulmadı
def test_sirsiz_yedek_eski_davranista(tmp_path):
    src = _kaynak(tmp_path, sirlar=False)
    kok = tmp_path / "backups"

    sonuc = br.create_backup(user_dir=src, root=kok)

    assert sonuc["ok"] is True and sonuc["files"] == 2
    assert sonuc["secrets_encrypted"] is False and sonuc["secrets_reason"] == ""
    yedek = Path(sonuc["path"])
    m = _manifest(yedek)
    # Eski alanlar korunur; yeni alanlar EK (additive).
    assert set(("at", "ts", "source", "files", "live_allowed")).issubset(m)
    assert m["secrets_encrypted"] is False
    v = br.verify_backup(kok)
    assert v["ok"] is True and v["valid"] is True
    hedef = tmp_path / "geri"
    r = br.restore_test(kok, hedef)
    assert r["ok"] is True and r["restored_files"] == 2 and r["secrets_restored"] == 0
    assert (hedef / "decision_ledger.jsonl").exists()


def test_audit_degismedi(tmp_path):
    a = br.audit(root=tmp_path / "yok")
    assert a["verdict"] == "NO-GO" and a["backup_exists"] is False
    assert a["live_allowed"] is False


# ------------------------------------------------ 7) parola hiçbir çıktıda yok
def test_parola_cikti_ve_manifests_bulunmaz(tmp_path, capsys):
    src = _kaynak(tmp_path)
    kok = tmp_path / "backups"
    sonuc = br.create_backup(user_dir=src, root=kok, password=PAROLA)
    geri = br.restore_test(Path(sonuc["path"]), tmp_path / "geri", password=PAROLA)
    br.verify_backup(kok)

    for govde in (json.dumps(sonuc), json.dumps(geri)):
        assert PAROLA not in govde
    manifest_metni = (Path(sonuc["path"]) / br.MANIFEST).read_text(encoding="utf-8")
    assert PAROLA not in manifest_metni
    assert bc.parametreler()["kdf"] == "scrypt"
    assert PAROLA not in json.dumps(bc.parametreler())
    assert capsys.readouterr().out == ""             # hiçbir şey basılmadı
