"""Hata Panosu — F0.4 / F4.1: ret, HALT, UNKNOWN, mutabakat, 429/5xx tek sayfada.

Tamamen çevrimdışıdır: yalnızca yerel hata kaydını okur; ağa çıkmaz, emir
göndermez, bakiye / K-Z / emir no / miktar göstermez. Sıfır sayılar da yazılır.
"""

from __future__ import annotations

import streamlit as st

from ui import error_dashboard
from ui import i18n


def render() -> None:
    summary = error_dashboard.build_summary()
    counts = summary["counts"]

    st.title(i18n.m('Hata Panosu'), icon=":material/error:")
    st.caption(
        i18n.m('Son 24 saat / 7 gün: ret, HALT, UNKNOWN, mutabakat uyuşmazlığı, 429 ve 5xx. Sıfır da bir bilgidir; hata gizlenmez, gösterilir. Yalnızca yerel kayıt okunur.')
    )
    if not summary.get("available"):
        st.error(
            i18n.m("Hata kaydı okunamadı — fail-closed. Aşağıdaki sıfırlar 'hata yok' anlamına GELMEZ. {p0}", p0=summary.get('warning') or ''),
            icon=":material/warning:",
        )

    columns = st.columns(len(error_dashboard.CATEGORIES))
    for column, name in zip(columns, error_dashboard.CATEGORIES):
        column.metric(
            error_dashboard.CATEGORY_LABELS[name],
            int(counts.get(name, 0)),
        )

    for key, label in error_dashboard.WINDOWS:
        window = summary["windows"].get(key) or {}
        window_counts = window.get("counts") or {}
        window_reasons = window.get("reasons") or {}

        st.subheader(i18n.m('{p0} — kategori sayıları', p0=label))
        st.dataframe(
            [
                {
                    i18n.m("Kategori"): error_dashboard.CATEGORY_LABELS[name],
                    i18n.m("Adet"): int(window_counts.get(name, 0)),
                }
                for name in error_dashboard.CATEGORIES
            ]
            + [
                {i18n.m("Kategori"): i18n.m("Diğer / sınıflandırılmamış"),
                 i18n.m("Adet"): int(window.get("uncategorized", 0))},
                {i18n.m("Kategori"): i18n.m("Toplam"), i18n.m("Adet"): int(window.get("total", 0))},
            ],
            hide_index=True,
            width="stretch",
        )

        st.subheader(i18n.m('{p0} — neden kırılımı', p0=label))
        reason_rows: list[dict[str, object]] = []
        for name in error_dashboard.CATEGORIES:
            rows = window_reasons.get(name) or {}
            if rows:
                for code, count in rows.items():
                    reason_rows.append({
                        "Kategori": error_dashboard.CATEGORY_LABELS[name],
                        "Neden kodu": code,
                        "Adet": int(count),
                    })
            else:
                reason_rows.append({
                    "Kategori": error_dashboard.CATEGORY_LABELS[name],
                    "Neden kodu": "— (kayıt yok)",
                    "Adet": 0,
                })
        st.dataframe(reason_rows, hide_index=True, width="stretch")

    st.caption(
        i18n.m("Her kayıt 'ne oldu / neden oldu / ne yapıldı' üçlüsünü içerir; secret, bakiye, Kar/Zarar, emir no ve miktar kayda alınmaz.")
    )


render()
