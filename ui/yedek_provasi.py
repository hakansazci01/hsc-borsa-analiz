"""Yedek kapsamı + gerçek yedek/geri yükleme provası (sırlar hariç).

Kapsam: kök ``config.yaml``, ``users/`` çalışma defterleri ve state
dosyaları, ``results/``. Sır dosyaları (keys, admin_master.key, secret,
accounts, vault, token, *.key, .env) yedeğe ASLA girmez.

Prova yalnız geçici dizinlerde çalışır; kaynak ağacına yazmaz/silmez.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SIR_DIZINLER = {"backups", "keys", "secrets", ".streamlit", "__pycache__",
                ".git", "node_modules"}
SIR_ADLAR = {"admin_master.key", "consent_secret", "accounts.json",
             "accounts_vault.json.enc", "install_bridge_secret",
             "mobile_session_secret", ".env", "secrets.toml"}
SIR_PARCA = ("secret", "token", "password", "passwd", "vault", "master.key",
             "accounts")
YEDEK_DISI_UZANTI = (".lock", ".tmp", ".eski")


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for parca in iter(lambda: fh.read(65536), b""):
            h.update(parca)
    return h.hexdigest()


def sir_mi(rel: str | Path) -> bool:
    """Göreli yol sır dosyası/klasörü mü? (fail-safe: şüpheliyse sır)."""
    p = Path(str(rel).replace("\\", "/"))
    ad = p.name.lower()
    if any(parca.lower() in SIR_DIZINLER for parca in p.parts[:-1]):
        return True
    if ad in SIR_ADLAR or ad.startswith(".env"):
        return True
    return any(x in ad for x in SIR_PARCA)


def _kapsam_dosyalari(kok: Path) -> list[tuple[str, Path]]:
    out: list[tuple[str, Path]] = []
    cfg = kok / "config.yaml"
    if cfg.is_file() and not sir_mi("config.yaml"):
        out.append(("config.yaml", cfg))
    for ust in ("users", "results"):
        base = kok / ust
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            rel_p = p.relative_to(kok)
            parcalar = rel_p.parts
            if any(x.lower() in SIR_DIZINLER for x in parcalar[:-1]):
                continue
            if sir_mi(rel_p):
                continue
            if str(p.name).lower().endswith(YEDEK_DISI_UZANTI):
                continue
            out.append((rel_p.as_posix(), p))
    out.sort(key=lambda x: x[0])
    return out


def kapsam(kok: Path | str | None = None) -> list[str]:
    """Yedeklenecek göreli dosya listesi (sırlar ve yedek klasörü hariç)."""
    return [rel for rel, _ in _kapsam_dosyalari(Path(kok) if kok is not None else ROOT)]


def kapsam_raporu(kok: Path | str | None = None) -> dict[str, Any]:
    k = Path(kok) if kok is not None else ROOT
    rels = kapsam(k)
    return {
        "ok": True, "kok": str(k), "dosya_sayisi": len(rels),
        "config": sum(1 for r in rels if r == "config.yaml"),
        "users": sum(1 for r in rels if r.startswith("users/")),
        "results": sum(1 for r in rels if r.startswith("results/")),
        "sirler_haric": True, "dosyalar": rels,
    }


def _guvenli_yol(kok: Path, rel: str) -> Path:
    if str(rel).startswith("/") or ".." in Path(rel).parts:
        raise ValueError(f"güvensiz göreli yol: {rel}")
    if sir_mi(rel):
        raise ValueError(f"sır dosyası yasak: {rel}")
    hedef = (kok / rel).resolve()
    kok_r = kok.resolve()
    if kok_r != hedef and kok_r not in hedef.parents:
        raise ValueError(f"hedef dışarıda: {rel}")
    return hedef


def yedek_al(kok: Path | str | None = None, hedef: Path | str | None = None,
             *, simdi: float | None = None) -> dict[str, Any]:
    """Kapsamdaki dosyaları hedefe kopyala; manifestte SHA-256 tut."""
    k = Path(kok) if kok is not None else ROOT
    if hedef is None:
        raise ValueError("hedef gerekli")
    h = Path(hedef)
    if not k.is_dir():
        return {"ok": False, "reason": "kaynak_yok"}
    hr, kr = h.resolve(), k.resolve()
    if hr == kr or hr in kr.parents or (kr / "users") in hr.parents:
        return {"ok": False, "reason": "hedef_kaynak_ile_cakisiyor"}
    files_dir = h / "files"
    files_dir.mkdir(parents=True, exist_ok=True)
    an = time.time() if simdi is None else float(simdi)
    entries: dict[str, dict[str, Any]] = {}
    for rel, src in _kapsam_dosyalari(k):
        veri = src.read_bytes()
        dst = files_dir / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(veri)
        entries[rel] = {"sha256": hashlib.sha256(veri).hexdigest(),
                        "boyut": len(veri)}
    manifest = {
        "ok": True, "at": time.strftime("%Y-%m-%d %H:%M:%S",
                                        time.localtime(an)),
        "ts": an, "kapsam": ["config.yaml", "users/", "results/"],
        "sirler_haric": True, "dosya_sayisi": len(entries),
        "files": entries,
    }
    mf = h / "manifest.json"
    tmp = mf.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True,
                              indent=2), encoding="utf-8")
    os.replace(tmp, mf)
    return {"ok": True, "hedef": str(h), "dosya_sayisi": len(entries),
            "manifest": str(mf), "sirler_haric": True}


def _manifest_oku(yedek: Path) -> tuple[dict[str, Any] | None, str]:
    mf = yedek / "manifest.json"
    try:
        d = json.loads(mf.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "manifest_okunamadi"
    if not isinstance(d, dict) or not isinstance(d.get("files"), dict):
        return None, "manifest_bozuk"
    for rel in d["files"]:
        if sir_mi(rel):
            return None, f"manifestte_sir_var:{rel}"
    return d, ""


def geri_yukle(yedek: Path | str, hedef: Path | str) -> dict[str, Any]:
    """Yedeği temiz hedefe geri yükle; SHA doğrula, eksikleri raporla."""
    y, h = Path(yedek), Path(hedef)
    manifest, hata = _manifest_oku(y)
    if manifest is None:
        return {"ok": False, "reason": hata, "dosya_sayisi": 0,
                "eksik": [], "sha_uyusmaz": []}
    h.mkdir(parents=True, exist_ok=True)
    eksik: list[str] = []
    uyusmaz: list[str] = []
    yuklenen = 0
    for rel, meta in sorted(manifest["files"].items()):
        try:
            dst = _guvenli_yol(h, rel)
        except ValueError as exc:
            return {"ok": False, "reason": str(exc), "dosya_sayisi": 0,
                    "eksik": [], "sha_uyusmaz": []}
        src = y / "files" / rel
        if not src.is_file():
            eksik.append(rel)
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        if _sha(dst) != str(meta.get("sha256") or ""):
            uyusmaz.append(rel)
        else:
            yuklenen += 1
    return {"ok": not eksik and not uyusmaz, "hedef": str(h),
            "dosya_sayisi": yuklenen, "beklenen": len(manifest["files"]),
            "eksik": eksik, "sha_uyusmaz": uyusmaz}


def dogrula(yedek: Path | str, geri: Path | str | None = None) -> dict[str, Any]:
    """Yedek ve (verilirse) geri yüklenen ağacı manifest SHA'larıyla doğrula."""
    y = Path(yedek)
    manifest, hata = _manifest_oku(y)
    if manifest is None:
        return {"ok": False, "reason": hata, "dosya_sayisi": 0,
                "eksik": [], "sha_uyusmaz": [], "sir_yok": False}
    eksik: list[str] = []
    uyusmaz: list[str] = []
    for rel, meta in sorted(manifest["files"].items()):
        src = y / "files" / rel
        if not src.is_file():
            eksik.append(rel)
        elif _sha(src) != str(meta.get("sha256") or ""):
            uyusmaz.append(rel)
        if geri is not None:
            dst = Path(geri) / rel
            if not dst.is_file():
                if rel not in eksik:
                    eksik.append(rel)
            elif _sha(dst) != str(meta.get("sha256") or ""):
                if rel not in uyusmaz:
                    uyusmaz.append(rel)
    # Yedek ağacında sır dosyası bulunmamalı.
    sir = []
    files_dir = y / "files"
    if files_dir.is_dir():
        for p in files_dir.rglob("*"):
            if p.is_file():
                rel = p.relative_to(files_dir).as_posix()
                if sir_mi(rel):
                    sir.append(rel)
    return {"ok": not eksik and not uyusmaz and not sir,
            "dosya_sayisi": len(manifest["files"]),
            "eksik": sorted(set(eksik)), "sha_uyusmaz": sorted(set(uyusmaz)),
            "sir_yok": not sir, "sir_dosyalari": sir}


def prova(kok: Path | str | None = None, rapor_yolu: Path | str | None = None,
          *, simdi: float | None = None) -> dict[str, Any]:
    """Gerçek prova: geçici dizine yedek al, temiz dizine geri yükle, karşılaştır."""
    k = Path(kok) if kok is not None else ROOT
    rels = kapsam(k)
    with tempfile.TemporaryDirectory(prefix="hsc_yedek_prova_") as tmp:
        tmp_p = Path(tmp)
        yedek_dir = tmp_p / "yedek"
        geri_dir = tmp_p / "geri"
        y = yedek_al(k, yedek_dir, simdi=simdi)
        if not y.get("ok"):
            return {"ok": False, "reason": "yedek_al: " + str(y.get("reason"))}
        g = geri_yukle(yedek_dir, geri_dir)
        d = dogrula(yedek_dir, geri_dir)
        mf = json.loads((yedek_dir / "manifest.json").read_text(encoding="utf-8"))
        manifest_rels = sorted(mf["files"])
        kaynak_kayip = sorted(set(rels) - set(manifest_rels))
        fazla = sorted(set(manifest_rels) - set(rels))
        rapor = {
            "ok": bool(d["ok"] and g["ok"] and not kaynak_kayip and not fazla
                       and y["dosya_sayisi"] == len(rels)),
            "at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "kaynak": str(k), "kaynak_dosya_sayisi": len(rels),
            "yedek_dosya_sayisi": y["dosya_sayisi"],
            "geri_dosya_sayisi": g["dosya_sayisi"],
            "manifest_dosya_sayisi": len(manifest_rels),
            "eksik": d["eksik"], "sha_uyusmaz": d["sha_uyusmaz"],
            "kaynak_kayip": kaynak_kayip, "fazla": fazla,
            "sirler_haric": True, "sir_yok": d["sir_yok"],
            "sec": "config.yaml, users/, results/",
            "not": "yalnız geçici kopyalarda çalışıldı; canlı dosya silinmedi",
        }
        if rapor_yolu is not None:
            rp = Path(rapor_yolu)
            rp.parent.mkdir(parents=True, exist_ok=True)
            rp.write_text(json.dumps(rapor, ensure_ascii=False, indent=2),
                          encoding="utf-8")
            rapor["rapor"] = str(rp)
        return rapor
