"""OTONOM YETKİ — kanıta bağlı öz-yetkilendirme panosu (Windows ↔ Android eş).

Sistem kendi ölçtüğü kanıta göre GERÇEK ALIM yetkisini KENDİ açar/kapatır;
insan onayı/tıklaması YOKTUR. Bu sayfa yalnızca OKUR:
- yetkinin şu an açık/kapalı olduğunu,
- açtığını kapatan kriterleri,
- kanıt denetiminin (portföy kanıtı) son durumunu,
- denetim izini (ARM/DISARM/KEEP kayıtlarını).

Satış yolu bu panele bağlı değildir: açık pozisyonun stop/kâr zamanı
her zaman serbesttir (sermaye koruma).
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from ui import otonom_yetki as oy

ROOT = Path(__file__).resolve().parent.parent

st.set_page_config(page_title="Otonom yetki",
                   page_icon=":material/self_improvement:", layout="wide")

# Her yüklemede durumu tazele; ağırmaz (dosya okuma + kısa TTL'li değerlendirme).
try:
    oy.degerlendir()
except Exception as exc:
    st.error(f"Otonom yetki şu an değerlendirilemedi "
             f"({type(exc).__name__}). Fail-closed: gerçek alım kapalı.")

durum = oy.durum()
armed = bool(durum.get("armed"))
verdict = durum.get("verdict") or "NO-GO"
renk = "#22c55e" if armed else "#ef4444"

st.markdown(
    f'<div style="padding:14px 18px;border:2px solid {renk};border-radius:14px;'
    f'background:rgba(0,0,0,.25);margin-bottom:12px;">'
    f'<span style="font-size:26px;font-weight:800;color:{renk};letter-spacing:1px;">'
    f'OTONOM YETKİ: {"AÇIK" if armed else "KAPALI"}</span>'
    f'<div style="font-size:14px;margin-top:4px;">'
    f'Kademe: <b>{durum.get("kademe")}</b> · '
    f'Sembol: <b>{durum.get("sembol") or "—"}</b> · '
    f'Kalan: <b>{(durum.get("kalan_sn") or 0) // 60} dk</b> · '
    f'Son kontrol: <b>{durum.get("son_kontrol_iso") or "—"}</b>'
    f'</div></div>',
    unsafe_allow_html=True,
)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Gerçek emir kapısı", verdict,
          help="Açıkken yeni GERÇEK ALIM mümkün; satış her zaman serbesttir.")
k2.metric("Yetki kaynağı", str(durum.get("kaynak") or "—"))
k3.metric("Kod sürümü", str(durum.get("code_version") or "—"))
denetim = durum.get("portfoy_denetimi") or {}
k4.metric("Portföy kanıtı (Kademe A)",
          "GEÇTİ ✅" if denetim.get("ok") else "GEÇMEDİ ❌",
          help=f"Son denetim: {denetim.get('checked_at') or '—'} · "
               f"ihlal: {', '.join(denetim.get('ihlaller') or []) or 'yok'}")

if durum.get("nedenler"):
    st.warning("Kanıt geçmediği için yetki kapalı: "
               + "; ".join(str(n) for n in durum["nedenler"])[:400])
elif durum.get("kapama_nedeni"):
    st.caption("Son kapanma nedeni: " + str(durum["kapama_nedeni"])[:300])

st.subheader("Kriterler (son değerlendirme)")
krit = durum.get("kriterler") or []
if krit:
    import pandas as pd

    tablo = []
    for k in krit:
        tablo.append({
            "Kriter": k.get("ad"),
            "Geçti": "✅" if k.get("gecti") else "❌",
            "Değer": k.get("deger"),
            "Eşik": k.get("esik"),
            "Not": (str(k.get("neden") or ""))[:80],
        })
    st.dataframe(pd.DataFrame(tablo), width="stretch", hide_index=True)
else:
    st.info("Henüz değerlendirme yapılmadı — motor her turda kendiliğinden "
            "değerlendirir.")

st.subheader("Denetim izi (son kayıtlar)")
try:
    satirlar = []
    try:
        for line in oy.KAYIT.read_text(encoding="utf-8").splitlines()[-12:]:
            if line.strip():
                satirlar.append(json.loads(line))
    except (OSError, ValueError):
        satirlar = []
    satirlar.reverse()
    if satirlar:
        import pandas as pd

        st.dataframe(pd.DataFrame([
            {"zaman": r.get("tarih"), "olay": r.get("olay"),
             "kademe": r.get("kademe"), "sembol": r.get("sembol"),
             "neden": str(r.get("neden") or r.get("kota_neden") or "")[:90]}
            for r in satirlar]), width="stretch", hide_index=True)
    else:
        st.caption("Henüz ARM/DISARM kaydı yok.")
except Exception:
    st.caption("Denetim defteri okunamadı.")

st.divider()
st.caption(
    "Bu pano salt okunurdur. Gerçek ALIM yalnızca sistem KENDİ ölçtüğü kanıt "
    "(istatistiksel edge + maliyet + taze veri + temiz fren + kanıt denetimi) "
    "geçince kendiliğinden açılır; kanıt düşünce anında kilitlenir. "
    "Satış (stop/kâr/rotasyon) bu panele bağlı değildir — sermaye koruması "
    "her zaman açık kalır. Acil durdurma (kill-switch/HALT) her zaman üstündür.")
