"""
Hata panosu için saf sunum katmanı (F0.4 / F4.1 / F4.2).

  * `build_summary()` -> ui.error_log.summary() verisini döndürür.
  * `to_markdown()`   -> aynı veriden okunabilir metin raporu üretir.

Ne Streamlit ne de ağ kullanılır: aynı sözlük hem web sayfası hem de metin
raporu tarafından tüketilir. Sıfır sayılar dahil TÜM kategoriler yazılır;
"0" bir bilgidir ve asla gizlenmez.
"""

from __future__ import annotations

from typing import Any

from ui import error_log

CATEGORIES: tuple[str, ...] = error_log.CATEGORIES
CATEGORY_LABELS: dict[str, str] = dict(error_log.CATEGORY_LABELS)

WINDOWS: tuple[tuple[str, str], ...] = (
    ("24h", "Son 24 saat"),
    ("7d", "Son 7 gün"),
)


def build_summary(hours: int = 24, days: int = 7) -> dict[str, Any]:
    """Özeti üretir (tek veri kaynağı: ui.error_log.summary)."""
    return error_log.summary(hours=hours, days=days)


def to_markdown(summary: dict[str, Any]) -> str:
    """Özet sözlüğünden, sıfır satırları da içeren okunabilir rapor üretir."""
    lines: list[str] = [
        "# Hata Panosu",
        "",
        "> 0 da bir bilgidir: sayılar sıfır olsa bile gösterilir.",
        "",
    ]
    if summary.get("available"):
        lines.append("> Kayıt durumu: **OKUNUYOR** (fail-closed değil).")
    else:
        lines.append(
            "> **UYARI — KAYIT KULLANILAMIYOR (fail-closed).** "
            f"{summary.get('warning') or 'Bilinmeyen neden.'} "
            "Sayılar 0 gösterilir; bu, 'hata yok' anlamına GELMEZ."
        )
    lines.append("")

    windows = summary.get("windows") or {}
    for key, label in WINDOWS:
        window = windows.get(key) or {}
        counts = window.get("counts") or {}
        reasons = window.get("reasons") or {}
        lines.extend([f"## {label}", ""])
        lines.extend(["| Kategori | Adet |", "|---|---:|"])
        for name in CATEGORIES:
            lines.append(f"| {CATEGORY_LABELS[name]} | {int(counts.get(name, 0))} |")
        lines.append(f"| Diğer / sınıflandırılmamış | {int(window.get('uncategorized', 0))} |")
        lines.append(f"| **Toplam** | **{int(window.get('total', 0))}** |")
        lines.extend(["", f"### Neden kırılımı — {label}", ""])
        lines.extend(["| Kategori | Neden kodu | Adet |", "|---|---|---:|"])
        for name in CATEGORIES:
            rows = reasons.get(name) or {}
            if rows:
                for code, count in rows.items():
                    lines.append(f"| {CATEGORY_LABELS[name]} | {code} | {int(count)} |")
            else:
                lines.append(f"| {CATEGORY_LABELS[name]} | — (kayıt yok) | 0 |")
        lines.append("")

    lines.append(
        "Her olayın 'ne oldu / neden oldu / ne yapıldı' üçlüsü "
        "`users/error_events.jsonl` kaydında saklanır."
    )
    return "\n".join(lines)
