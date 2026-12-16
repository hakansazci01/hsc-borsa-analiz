"""2.2 — Bağımlılık envanteri: requirements + pubspec sürümleri -> docs/BAGIMLILIK_ENVANTERI.md."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def topla() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for ad in ("requirements.txt", "requirements-dev.txt", "requirements.lock.txt"):
        p = ROOT / ad
        satirlar: list[str] = []
        if p.exists():
            for s in p.read_text(encoding="utf-8").splitlines():
                s = s.strip()
                if s and not s.startswith("#"):
                    satirlar.append(f"- `{s}`")
        out[ad] = satirlar
    pub = ROOT / "app" / "pubspec.yaml"
    dart: list[str] = []
    icinde = False
    if pub.exists():
        for s in pub.read_text(encoding="utf-8").splitlines():
            if s.startswith("dependencies:"):
                icinde = True
                continue
            if icinde and s and not s.startswith(" "):
                break
            if icinde and s.strip() and not s.strip().startswith("#"):
                m = re.match(r"\s+([A-Za-z0-9_]+):\s*(.*)", s)
                if m and m.group(1) != "flutter":
                    dart.append(f"- `{m.group(1)}` {m.group(2).strip()}")
    out["app/pubspec.yaml"] = dart
    return out


def markdown() -> str:
    d = topla()
    s = ["# Bağımlılık envanteri", "",
         "Kaynak: `requirements*.txt` ve `app/pubspec.yaml` (salt okuma).", "",
         "## Zafiyet taraması", "",
         "Tarama yapılamadı: bu turda çevrimdışı kural geçerli (ağ çağrısı yok, paket kurulmadı).",
         "İnternet olan ortamda: `pip-audit -r requirements.txt` ve `flutter pub outdated`.", ""]
    for kaynak, satirlar in d.items():
        s += [f"## {kaynak}", ""] + (satirlar or ["- (kayıt yok)"]) + [""]
    return "\n".join(s)


if __name__ == "__main__":
    (ROOT / "docs" / "BAGIMLILIK_ENVANTERI.md").write_text(markdown(), encoding="utf-8")
    print("yazıldı: docs/BAGIMLILIK_ENVANTERI.md")
