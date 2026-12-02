# -*- coding: utf-8 -*-
"""EĞİTİM TURU — yeni kullanıcı için 40 kontrolü 5 adımda anlatır.

Meta ::HATIRLAT32: kılavuz özeti var ama interaktif tur yok; kullanıcı 40
kontrol karşısında kayboluyor. Bu modül adım adım tur sağlar.

HARD RULES: emir YOK, ağ YOK, canlı izin YOK, brüt kâr yok.
"""

from __future__ import annotations

from typing import Any

from ui import guide_summary as gs

STEPS = (
    ("1/5 · Edge var mı?",
     "HAC, PBO, Holm, meta-labeling ve CPCV aynı sonucu veriyor: "
     "maliyet sonrası anlamlı bir edge yok. 279 etiket aslında tek bağımsız blok."),
    ("2/5 · Neden işlem açılmıyor?",
     "Maliyet rejiminde spread 60 bp'den 225 bp'ye çıkabiliyor; "
     "ücret sıfıra insede grid net negatif. Filtreler edge yaratmaz."),
    ("3/5 · Risk ve sermaye",
     "Kelly mevcut veride −0.10 → boyut sıfır. %99 CVaR %3.8; "
     "kısa bir kayıp serisi iflas olasılığını katlıyor."),
    ("4/5 · Mekanizma",
     "Grid trendde envanter biriktirir; kaybın yaklaşık yarısı trend rejimindedir. "
     "20 parametre kombinasyonun tamamı negatif — sorun parametre değil strateji."),
    ("5/5 · Sistem ve cihaz",
     "Paper döngüsü gecikmeli veriyle karar gözlemler, emir göndermez. "
     "Mobil ↔ PC sıralı kuyruk, heartbeat, yedek ve güvenlik kontrolleri ayakta."),
)


def steps() -> dict[str, Any]:
    return {"ok": True, "steps": [{"title": t, "text": x} for t, x in STEPS],
            "total": len(STEPS), "controls": gs.total_controls(),
            "live_allowed": False}


def move(current: int, direction: int) -> dict[str, Any]:
    """Tur adımını ileri/geri taşı (sınırlara kırp)."""
    total = len(STEPS)
    n = int(current) + int(direction)
    n = max(0, min(total - 1, n))
    return {"ok": True, "step": n, "total": total,
            "title": STEPS[n][0], "text": STEPS[n][1], "live_allowed": False}


def render() -> None:
    """Streamlit interaktif tur (yalnızca açıkça çağrılırsa)."""
    import streamlit as st

    if "tour_step" not in st.session_state:
        st.session_state.tour_step = 0
    s = move(st.session_state.tour_step, 0)
    st.progress((s["step"] + 1) / s["total"])
    st.markdown(f"### {s['title']}")
    st.write(s["text"])
    c1, c2, c3 = st.columns([1, 1, 2])
    if c1.button("← Geri", key="tour_prev"):
        st.session_state.tour_step = move(s["step"], -1)["step"]
        st.rerun()
    if c2.button("İleri →", key="tour_next"):
        st.session_state.tour_step = move(s["step"], 1)["step"]
        st.rerun()
    if c3.button("Turu sıfırla", key="tour_reset"):
        st.session_state.tour_step = 0
        st.rerun()


def audit() -> dict[str, Any]:
    s = steps()
    return {"ok": True, "go": False, "verdict": "NO-GO",
            "tour_steps": s["total"], "controls": s["controls"],
            "reason": ("eğitim turu anlaşılabilirlik sağlar; karar vermez, NO-GO korunur"),
            "live_allowed": False}
