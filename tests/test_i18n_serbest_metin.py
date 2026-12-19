"""Kuyruk 2/3 (8d kalanı) — serbest Türkçe metin denetimi.

Kapsam: ``app_pages/*.py`` içinde ``st.*`` görüntüleme çağrılarına doğrudan
verilen Türkçe sabitler + ``backend/app/**/*.py`` içinde ``detail/message/mesaj/
reason/error/hata`` sözlük değerleri veya ``HTTPException`` açıklamaları.

Kurallar:
- Doğrudan verilen metin ya ``i18n.m(...)`` ile sarılmış olmalı ya da aşağıdaki
  BİLİNEN kapsam dışı listesinde (gerekçesiyle) bulunmalı.
- ``i18n.m`` ile kullanılan her anahtarın İngilizce sözlükte karşılığı olmalı.
- Yeni çevrilmemiş metin eklenirse test kırılır (liste bilinçli yönetilir).
"""
from __future__ import annotations

import ast
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import i18n  # noqa: E402

GOSTER = {"info", "error", "warning", "success", "caption", "markdown", "write",
          "text", "subheader", "header", "title", "button", "text_input",
          "text_area", "selectbox", "expander", "metric", "code", "json"}
BACKEND_ANAHTAR = {"detail", "message", "mesaj", "reason", "error", "hata"}

#: Bilinçli kapsam dışı: (tam metin veya önek, gerekçe).
KAPSAM_DISI: dict[str, str] = {
    "<div style=": "HTML/CSS isaretlemesi; ceviri konusu degil",
    "salt okunur dışa aktarma; GO kanıtı değildir":
        "API ic aciklamasi; istemci kendi metnini gosterir",
    "performans bütçeleri uyarıdır, GO kanıtı değildir":
        "API ic aciklamasi; istemci kendi metnini gosterir",
    "DEV44-53 kanıt özetleri salt okunur; GO vermez, gerçek emir YOK":
        "API ic aciklamasi; istemci kendi metnini gosterir",
    "strateji bulunamadı": "API hata ayrinti metni (makine kodu asil)",
    "Kod üretimi mobil uygulamada yerel yapılır (Strategy Builder); "
    "backend bu ucu yalnızca kayıt için kullanır":
        "API aciklamasi; islev mobil uygulamada",
    "Chart replay istemci tarafında çalışır; sunucu oynatma durumu tutmaz "
    "(sahte ok:true üretilmez)":
        "API aciklamasi; islev mobil uygulamada",
    "Yön BUY veya SELL olmalı": "paper_engine dogrulama mesaji (API)",
    "Miktar ve fiyat sonlu + pozitif olmalı": "paper_engine dogrulama mesaji (API)",
    "Aynı niyet: ikinci dolum yapılmadı": "paper_engine idempotency mesaji (API)",
    "Bu pozisyonda kısmi kâr daha önce alındı": "paper_engine kismi satis korumasi (API)",
    "Kısmi miktar ve fiyat sonlu + pozitif olmalı": "paper_engine kismi dogrulama mesaji (API)",
    "Aynı niyet: ikinci kısmi dolum yapılmadı": "paper_engine kismi idempotency mesaji (API)",
    "Kısmi miktar kalan pozisyondan küçük olmalı: ": "paper_engine kismi miktar dogrulamasi (API)",
    "Paper kısmi satış engellendi: ": "paper_engine guard mesaji (API)",
    "Paper kısmi satış doldu": "paper_engine kismi satis sonucu (API)",
    "Sürüm bulunamadı": "param rollback API hata ayrintisi (1.4 Turkcelestirme)",
}


def _kapsamda(metin: str) -> bool:
    return any(metin == k or metin.startswith(k) for k in KAPSAM_DISI)


def _app_pages_metinleri() -> list[tuple[str, int, str]]:
    out = []
    for p in sorted((ROOT / "app_pages").glob("*.py")):
        agac = ast.parse(p.read_text(encoding="utf-8"))
        for d in ast.walk(agac):
            if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                    and isinstance(d.func.value, ast.Name)
                    and d.func.value.id == "st" and d.func.attr in GOSTER
                    and d.args and isinstance(d.args[0], ast.Constant)
                    and isinstance(d.args[0].value, str)
                    and any(ch in d.args[0].value for ch in "çğıöşüÇĞİÖŞÜ")
                    and len(d.args[0].value.strip()) >= 3):
                out.append((p.name, d.lineno, d.args[0].value))
    return out


def _backend_metinleri() -> list[tuple[str, int, str]]:
    out = []
    for p in sorted((ROOT / "backend" / "app").rglob("*.py")):
        try:
            agac = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for d in ast.walk(agac):
            if isinstance(d, ast.Dict):
                for k, v in zip(d.keys, d.values):
                    if (isinstance(k, ast.Constant)
                            and str(k.value) in BACKEND_ANAHTAR
                            and isinstance(v, ast.Constant)
                            and isinstance(v.value, str)
                            and any(ch in v.value for ch in "çğıöşüÇĞİÖŞÜ")):
                        out.append((str(p.relative_to(ROOT)), v.lineno, v.value))
            if (isinstance(d, ast.Call) and isinstance(d.func, ast.Name)
                    and d.func.id == "HTTPException"):
                for a in d.args[1:]:
                    if (isinstance(a, ast.Constant) and isinstance(a.value, str)
                            and any(ch in a.value for ch in "çğıöşüÇĞİÖŞÜ")):
                        out.append((str(p.relative_to(ROOT)), a.lineno, a.value))
    return out


def test_sayfalarda_kapsam_disi_olmayan_cevrilmemis_metin_yok():
    kalan = [f"{f}:{ln}: {s[:70]}" for f, ln, s in _app_pages_metinleri()
             if not _kapsamda(s)]
    assert kalan == [], kalan


def test_backend_metinleri_bilinen_listede():
    kalan = [f"{f}:{ln}: {s[:70]}" for f, ln, s in _backend_metinleri()
             if not _kapsamda(s)]
    assert kalan == [], kalan


def test_i18n_m_anahtarlarinin_tamami_ingilizce():
    en = i18n.sozluk("en")
    eksik = []
    dosyalar = (list((ROOT / "app_pages").glob("*.py"))
                + list((ROOT / "backend" / "app").rglob("*.py")))
    for p in dosyalar:
        try:
            agac = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for d in ast.walk(agac):
            if (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
                    and d.func.attr == "m" and d.args
                    and isinstance(d.args[0], ast.Constant)
                    and isinstance(d.args[0].value, str)
                    and d.args[0].value not in en):
                eksik.append(f"{p.name}:{d.lineno}: {d.args[0].value[:60]}")
    assert eksik == [], eksik


def test_kapsam_ozeti():
    """Rapor için sayılar: dosya, çevrilen, kapsam dışı."""
    dosyalar = (list((ROOT / "app_pages").glob("*.py"))
                + list((ROOT / "backend" / "app").rglob("*.py")))
    assert len(dosyalar) >= 60
    assert len(KAPSAM_DISI) == 17
