"""4.1 — Test kapsamı: kaynak modüllerini testler/ ve app/test/ içerik eşleşmesiyle eşle."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def moduller() -> list[Path]:
    out: list[Path] = []
    for kok, desen in (("ui", "*.py"), ("backend/app", "**/*.py")):
        p = ROOT / kok
        if p.exists():
            out += sorted(x for x in p.glob(desen) if "__pycache__" not in x.parts
                          and x.name != "__init__.py")
    return out


def test_dosyalari() -> list[Path]:
    return sorted((ROOT / "tests").glob("test_*.py")) + sorted((ROOT / "app" / "test").glob("*_test.dart"))


def esle() -> dict[str, list[str]]:
    icerik = {str(p.relative_to(ROOT)): p.read_text(encoding="utf-8", errors="ignore") for p in test_dosyalari()}
    sonuc: dict[str, list[str]] = {}
    for m in moduller():
        stem = m.stem
        ad = str(m.relative_to(ROOT)).replace("\\", "/")
        paket = ".".join(m.with_suffix("").relative_to(ROOT).parts)
        eslesen = []
        for t, txt in icerik.items():
            if (re.search(rf"(?:from|import)\s+[^\n]*\b{re.escape(stem)}\b", txt)
                    or paket in txt or f"test_{stem}.py" in t):
                eslesen.append(t)
        sonuc[ad] = sorted(eslesen)
    return sonuc


def markdown() -> str:
    e = esle()
    toplam = len(e)
    kapsanan = sum(1 for v in e.values() if v)
    oran = (kapsanan / toplam * 100.0) if toplam else 0.0
    testsiz = sorted([k for k, v in e.items() if not v],
                     key=lambda k: -(ROOT / k).stat().st_size)
    s = ["# Test kapsamı raporu", "",
         f"- Kaynak modül: {toplam}", f"- Testi olan: {kapsanan}",
         f"- Kaba kapsam: %{oran:.1f}", f"- Testi olmayan: {len(testsiz)}", "",
         "## Testi olmayan ilk 20 (önem: dosya boyutu)", "",
         "| # | Modül | Satır |", "|---|---|---|"]
    for i, k in enumerate(testsiz[:20], 1):
        satir = len((ROOT / k).read_text(encoding="utf-8", errors="ignore").splitlines())
        s.append(f"| {i} | `{k}` | {satir} |")
    s += ["", "## Modül başına test dosyaları", "", "| Modül | Test dosyaları |", "|---|---|"]
    for k in sorted(e):
        s.append(f"| `{k}` | {', '.join(f'`{x}`' for x in e[k]) or '—'} |")
    return "\n".join(s) + "\n"


if __name__ == "__main__":
    (ROOT / "docs" / "TEST_KAPSAMI.md").write_text(markdown(), encoding="utf-8")
    print("yazıldı: docs/TEST_KAPSAMI.md")
