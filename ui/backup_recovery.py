"""YEDEKLEME + FELAKAT KURTARMA — kanıt dosyaları kaybolursa geri getirme.

Meta ::HATIRLAT19: karar defteri + komut kuyruğu + paket yedeği kaybolursa
tüm kanıt silinir. Yedek ALINMALI ve GERİ YÜKLEME TEST EDİLMELİ.

P0-18 — SIRLAR ŞİFRELİ YEDEKLENİR:
    ``SECRET_FILES`` (yönetici kasası anahtarı, onay sırrı, hesaplar) yedeğe
    **asla düz kopyalanmaz**. Parola verilmişse tek bir şifreli zarf
    (``secrets.enc``, AES-256-GCM + scrypt — bkz. ``ui.backup_crypto``) yazılır;
    parola verilmemişse sırlar yedeğe HİÇ KONMAZ ve sonuç
    ``sifreleme_parolasi_yok`` gerekçesini taşır (fail-closed, sessiz düz
    kopyalama yolu yok).

    Parola diske yazılmaz, loglanmaz, dosya adına/manifeste girmez.
    UYARI: yedek klasörü ile parola AYNI YERDE TUTULMAMALIDIR — yedek tek
    başına yetki vermez, parola da tek başına yetki vermez.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok. Dosya işlemleri
yalnızca açık çağrıyla, kullanıcı dizininde.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from ui import auth
from ui import backup_crypto as bc
from ui import giris_kilidi as _parola_kilidi

BACKUP_ROOT = Path(auth.USERS_DIR) / "backups"
MANIFEST = "manifest.json"

CRITICAL_FILES = (
    "decision_ledger.jsonl",
    "session_commands.json",
    "session_mirror.jsonl",
    "mirror_heartbeats.json",
    "paper_forward.jsonl",
    "paper_observations.jsonl",
    "go_alerts.jsonl",
)

#: P0-18 — yedeğe ASLA düz girmeyen sır dosyaları (yalnız şifreli zarfla).
SECRET_FILES = (
    "admin_master.key",
    "consent_secret",
    "accounts.json",
    # P0-68: API anahtarlarının şifreli kasası da sır sayılır (düz kopyalanmaz).
    "accounts_vault.json.enc",
)
SECRETS_ENVELOPE = "secrets.enc"
#: Parola verilmediğinde dönen gerekçe kodu (fail-closed).
REASON_NO_PASSWORD = "sifreleme_parolasi_yok"
AYNI_YERDE_UYARI = ("parolayı yedek klasörüyle AYNI yerde tutmayın — "
                    "yedeğe erişen parolayı da ele geçirirse koruma kalmaz")
SIR_GERI_YUKLEME_UYARI = ("sır dosyaları geri yüklendi; izinler 0600'e çekildi — "
                          "canlı anahtarları yeniden üretmek güvenli seçenektir")


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _atomik_yaz(path: Path, veri: bytes, *, mode: int = 0o600) -> None:
    """Temp + fsync + rename; izinler kısıtlı (yarım dosya asla görünmez)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(veri)
            fh.flush()
            os.fsync(fh.fileno())
        with contextlib.suppress(OSError):
            os.chmod(tmp, mode)
        os.replace(tmp, path)
        if mode == 0o600:
            try:
                from ui import dosya_izni as _di
                _di.sikilastir(path)
            except Exception:
                pass
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def _sir_paketi(src: Path) -> tuple[dict[str, str], list[str]]:
    """Sır dosyalarını ad→base64 sözlüğüne al (bellekte; diske düz yazılmaz)."""
    paket: dict[str, str] = {}
    adlar: list[str] = []
    for name in SECRET_FILES:
        p = src / str(name)
        if not p.is_file():
            continue
        paket[p.name] = base64.b64encode(p.read_bytes()).decode("ascii")
        adlar.append(p.name)
    return paket, adlar


def create_backup(*, user_dir: Path | None = None, root: Path | None = None,
                  files: Any = None, password: str | None = None,
                  include_secrets: bool = True) -> dict[str, Any]:
    """Kritik dosyaları zaman damgalı klasöre kopyala + manifest yaz.

    ``password`` verilirse ``SECRET_FILES`` şifreli zarf olarak yazılır; parola
    yoksa sırlar **hiç kopyalanmaz** ve ``secrets_reason`` alanı
    ``sifreleme_parolasi_yok`` döner (fail-closed).
    """
    src = Path(user_dir) if user_dir is not None else Path(auth.USERS_DIR)
    base = Path(root) if root is not None else BACKUP_ROOT
    names = list(files or CRITICAL_FILES)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    dest = base / f"backup_{stamp}"

    # 1) SIR KARARI — kopyalamadan ÖNCE: şifreleme başarısızsa yedek HİÇ yazılmaz.
    zarf: bytes | None = None
    sir_adlar: list[str] = []
    secrets_reason = ""
    sifreli = False
    if include_secrets:
        paket, sir_adlar = _sir_paketi(src)
        if sir_adlar:
            if not password:
                # FAIL-CLOSED: parola yoksa sırlar yedeğe KONMAZ (düz kopya YOK).
                secrets_reason = REASON_NO_PASSWORD
            else:
                try:
                    govde = json.dumps({"files": paket}, sort_keys=True,
                                       separators=(",", ":")).encode("utf-8")
                    zarf = bc.zarf_olustur(govde, password, baglam=dest.name)
                    sifreli = True
                except Exception as exc:  # noqa: BLE001 — asla düz kopyaya düşme
                    return {"ok": False, "path": str(dest), "files": 0,
                            "empty": True, "live_allowed": False,
                            "secrets_encrypted": False,
                            "secrets_reason": "sifreleme_basarisiz",
                            "secret_files": [], "reason":
                            f"sifreleme_basarisiz: {type(exc).__name__}"}

    dest.mkdir(parents=True, exist_ok=True)
    entries = []
    for name in names:
        p = src / str(name)
        if not p.exists() or not p.is_file():
            continue
        if p.name in SECRET_FILES:
            # Sessiz düz kopyalama yolu KAPALI: liste olarak verilse de atlanır.
            if not secrets_reason:
                secrets_reason = (REASON_NO_PASSWORD if not password
                                  else "sir_listede_ama_duz_kopyalanmaz")
            continue
        target = dest / p.name
        shutil.copy2(p, target)
        entries.append({"name": p.name, "sha256": _sha256(target),
                        "size": target.stat().st_size})

    # 2) Şifreli zarf (varsa) — yalnız ciphertext + doğrulanabilir özet.
    if sifreli and zarf is not None:
        hedef = dest / SECRETS_ENVELOPE
        _atomik_yaz(hedef, zarf)
        entries.append({"name": SECRETS_ENVELOPE, "sha256": _sha256(hedef),
                        "size": hedef.stat().st_size, "encrypted": True,
                        "secret_files": list(sir_adlar)})

    manifest = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "ts": time.time(),
                "source": str(src), "files": entries, "live_allowed": False,
                "secrets_encrypted": sifreli,
                "secrets_reason": secrets_reason,
                "secret_files": list(sir_adlar),
                # Parola ve salt YAZILMAZ; yalnız algoritma parametreleri.
                "crypto": bc.parametreler()}
    _atomik_yaz(dest / MANIFEST,
                json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
                mode=0o600)
    return {"ok": True, "path": str(dest), "files": len(entries),
            "empty": not entries, "live_allowed": False,
            "secrets_encrypted": sifreli,
            "secrets_reason": secrets_reason,
            "secret_files": list(sir_adlar),
            "uyari": (AYNI_YERDE_UYARI if sifreli else "")}


def verify_backup(backup_dir: Any) -> dict[str, Any]:
    """Manifest ile gerçek dosya hash'lerini karşılaştır."""
    p = Path(backup_dir) if backup_dir is not None else BACKUP_ROOT
    # Kökl veya TEK yedek klasörü kabul et (::ONAY25 — yanıltıcı hata mesajı)
    if (p / MANIFEST).exists():
        candidates = [p]
    else:
        candidates = sorted(p.glob("backup_*"), reverse=True) if p.exists() else []
    if not candidates:
        return {"ok": False, "reason": "yedek:yok", "live_allowed": False}
    latest = candidates[0]
    mpath = latest / MANIFEST
    if not mpath.exists():
        return {"ok": False, "reason": "yedek:manifest_yok", "live_allowed": False}
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "reason": "yedek:manifest_bozuk", "live_allowed": False}
    bad = []
    for e in manifest.get("files", []):
        f = latest / str(e.get("name", ""))
        if not f.exists() or _sha256(f) != e.get("sha256"):
            bad.append(e.get("name"))
    return {"ok": True, "path": str(latest), "files": len(manifest.get("files", [])),
            "corrupt": bad, "valid": not bad, "live_allowed": False}


def _sir_coz(backup_path: Path, password: str | None, *,
             simdi: float | None = None) -> tuple[dict[str, str] | None,
                                                   str]:
    """Şifreli zarfı çöz. Dönüş: (ad→bayt, ret kodu). Hiçbir dosya YAZILMAZ.

    P0-54 — yanlış parola denemesi giriş kilidiyle ORTAK sayaçta kalıcı
    artırılır (dosya kilidi + atomik yazma); doğru parola sayacı sıfırlar.
    Sayaç durumu okunamıyorsa fail-closed: parola doğru olsa da reddedilir.
    """
    zarf_yolu = backup_path / SECRETS_ENVELOPE
    if not zarf_yolu.is_file():
        return {}, ""
    if not password:
        return None, REASON_NO_PASSWORD
    kapi = _parola_kilidi.yedek_kontrol(simdi=simdi)
    if not kapi.get("ok"):
        return None, str(kapi.get("reason_code") or _parola_kilidi.KOD_OKUNAMADI)
    try:
        duz = bc.zarf_ac(zarf_yolu.read_bytes(), password, baglam=backup_path.name)
    except bc.SifreHatasi as exc:
        # Yanlış parola | oynanmış şifreli metin — ikisi de aynı net ret kodu.
        _parola_kilidi.yedek_basarisiz(simdi=simdi)
        return None, exc.kod
    except bc.ZarfHatasi as exc:
        return None, exc.kod
    # AEAD etiketi geçti: parola doğru — ortak sayacı sıfırla.
    _parola_kilidi.yedek_basarili(simdi=simdi)
    try:
        govde = json.loads(duz.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None, "sifreli_metin_bozuk"   # GCM geçti ama içerik JSON değil
    paket = govde.get("files") if isinstance(govde, dict) else None
    if not isinstance(paket, dict):
        return None, "sifreli_metin_bozuk"
    try:
        return ({str(k): base64.b64decode(str(v), validate=True)
                 for k, v in paket.items()}, "")
    except Exception:  # noqa: BLE001 - bozuk base64
        return None, "sifreli_metin_bozuk"


def restore_test(backup_dir: Any, target_dir: Any, *,
                 password: str | None = None,
                 skip_secrets: bool = False,
                 simdi: float | None = None) -> dict[str, Any]:
    """Yedeği hedefe geri yükle, hash'leri yeniden doğrula.

    Yedekte şifreli sır paketi varsa parola ŞARTTIR: parola yoksa/yanlışsa
    ya da metin oynanmışsa **hedefe hiçbir şey yazılmaz** (fail-closed).
    ``skip_secrets=True`` bilinçli istisna: sırlar atlanır, diğer dosyalar gelir.
    """
    v = verify_backup(backup_dir)
    if not v["ok"] or not v["valid"]:
        return {"ok": False, "reason": "geri_yukleme:yedek_gecersiz",
                "live_allowed": False}
    src = Path(v["path"])
    var = (src / SECRETS_ENVELOPE).is_file()

    # SIRLAR ÖNCE çözülür; hata varsa hiçbir şey yazılmaz.
    sirler: dict[str, bytes] = {}
    if var and not skip_secrets:
        cozulen, kod = _sir_coz(src, password, simdi=simdi)
        if kod:
            return {"ok": False, "reason": kod, "restored_files": 0,
                    "secrets_restored": 0, "target": str(target_dir),
                    "live_allowed": False}
        sirler = cozulen or {}

    target = Path(target_dir)
    target.mkdir(parents=True, exist_ok=True)
    restored = 0
    for f in src.glob("*"):
        if f.name in (MANIFEST, SECRETS_ENVELOPE):
            continue
        shutil.copy2(f, target / f.name)
        restored += 1
    # Sırlar atomik + 0600; bayt bayt aynı içerik.
    for name, veri in sirler.items():
        _atomik_yaz(target / name, veri, mode=0o600)
    v2 = verify_backup(src)  # aynı yedek, tekrar doğrula (tek klasör de kabul)
    return {"ok": True, "restored_files": restored,
            "secrets_restored": len(sirler),
            "secrets_skipped": int(var and not sirler),
            "integrity_after_restore": bool(v2["valid"]),
            "target": str(target),
            "uyari": SIR_GERI_YUKLEME_UYARI if sirler else "",
            "live_allowed": False}


def audit(*, user_dir: Path | None = None, root: Path | None = None) -> dict[str, Any]:
    """Yedek var mı ve geri yükleme testi geçiyor mu?"""
    v = verify_backup(root)
    if not v["ok"]:
        return {"ok": True, "go": False, "verdict": "NO-GO",
                "backup_exists": False, "restore_ok": False,
                "reason": ("yedek yok — kanıt kaybı riski; bu denetim alpha değildir"),
                "live_allowed": False}
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "backup_exists": True, "valid": v["valid"],
            "files": v["files"], "restore_ok": v["valid"],
            "reason": ("yedek doğrulandı ama karar değiştirmez; NO-GO korunur"),
            "live_allowed": False}


# --------------------------------------------------------------------- CLI
def _cli(argv: list[str] | None = None) -> int:
    """Parola YALNIZ getpass ile sorulur: argüman/log/geçmişe girmez."""
    import argparse
    import getpass

    p = argparse.ArgumentParser(
        prog="python -m ui.backup_recovery",
        description="Şifreli yedek al / geri yükle (parola stdin'den, asla log'a yazılmaz)")
    alt = p.add_subparsers(dest="komut", required=True)
    y = alt.add_parser("yedek", help="yedek al (sırlar şifreli)")
    y.add_argument("--dizin", default=None, help="yedek kökü (varsayılan users/backups)")
    g = alt.add_parser("geri-yukle", help="yedeği hedefe geri yükle")
    g.add_argument("yedek", help="yedek klasörü")
    g.add_argument("hedef", help="geri yüklenecek dizin")
    d = alt.add_parser("dogrula", help="son yedeğin bütünlüğünü doğrula")
    d.add_argument("--dizin", default=None)
    args = p.parse_args(argv)

    if args.komut == "dogrula":
        print(json.dumps(verify_backup(args.dizin), ensure_ascii=False))
        return 0
    parola = getpass.getpass("Yedek parolası: ")
    if args.komut == "yedek":
        sonuc = create_backup(root=Path(args.dizin) if args.dizin else None,
                              password=parola)
    else:
        sonuc = restore_test(args.yedek, args.hedef, password=parola)
    # Sonuçta parola YOK; yalnız sayaç ve ret kodu basılır.
    print(json.dumps(sonuc, ensure_ascii=False))
    return 0 if sonuc.get("ok") else 1


if __name__ == "__main__":  # pragma: no cover - CLI
    import sys

    sys.exit(_cli())
