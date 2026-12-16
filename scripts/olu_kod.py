"""4.3 — Ölü kod raporu: çağrılmayan üst düzey fonksiyonlar (kod silinmez, doğrulama gerekli)."""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def kaynaklar() -> list[Path]:
    out = []
    for k in ("ui", "scripts", "backend/app"):
        p = ROOT / k
        if p.exists():
            out += sorted(x for x in p.rglob("*.py") if "__pycache__" not in x.parts)
    return out


def bul() -> list[dict[str, object]]:
    import re
    from collections import Counter
    dosyalar = kaynaklar()
    metin = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8", errors="ignore") for p in dosyalar}
    sayim: Counter[str] = Counter()
    for txt in metin.values():
        sayim.update(re.findall("[A-Za-z_][A-Za-z0-9_]*", txt))
    sonuc = []
    for p in dosyalar:
        ad = p.relative_to(ROOT).as_posix()
        try:
            tree = ast.parse(metin[ad])
        except SyntaxError:
            continue
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or node.name.startswith("__"):
                continue
            # ad toplamda yalnız tanım satırında geçiyorsa (1 kez) ölü aday
            tanim_sayisi = sum(1 for l in metin[ad].splitlines() if ("def " + node.name + "(") in l)
            if sayim[node.name] <= tanim_sayisi:
                doc = (ast.get_docstring(node) or "").strip().splitlines()
                sonuc.append({"ad": node.name, "dosya": ad, "satir": node.lineno,
                              "aciklama": doc[0][:100] if doc else ""})
    return sorted(sonuc, key=lambda x: (str(x["dosya"]), int(x["satir"])))


def markdown() -> str:
    rows = bul()
    s = ["# Ölü kod raporu", "",
         "Not: **doğrulama gerekli** — dinamik çağrı (getattr, callback, CLI, dekoratör) olabilir.",
         "Bu raporda kod silinmez; yalnız aday listesi verilir.", "",
         f"Toplam aday: {len(rows)}", "",
         "| Fonksiyon | Dosya:satır | Kısa açıklama |", "|---|---|---|"]
    for r in rows:
        s.append(f"| `{r['ad']}` | `{r['dosya']}:{r['satir']}` | {r['aciklama'] or '—'} |")
    return "\n".join(s) + "\n"


if __name__ == "__main__":
    (ROOT / "docs" / "OLU_KOD_RAPORU.md").write_text(markdown(), encoding="utf-8")
    print("yazıldı: docs/OLU_KOD_RAPORU.md", len(bul()), "aday")
