"""Olasılık Portföyü — kullanıcının açıp kapatabildiği kağıt mod özelliği.

Kullanıcı: "ihtimaller sayesinde biraz risk alınabilir" dedi. Bu sayfa
olasılık sıralamalı parçalı dağıtımı ve yükselişte tutma yöntemini
arayüzden erişilebilir kılar. Sermaye dağıtımı yalnızca kağıt üstündedir;
gerçek emir kapısı, kilitler ve karar kilidi değiştirilmez.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from ui import (
    auth,
    bnb_public_data,
    core,
    fee_model,
    maker_spread,
    olasilik_portfoy,
    order_gate,
    public_klines,
    yukselis_takibi,
)
from ui import olasilik_motor as motor
from ui import i18n

st.set_page_config(page_title=i18n.m('Olasılık Portföyü'),
                   page_icon=":material/auto_awesome:", layout="wide")

st.title(i18n.m('Olasılık Portföyü'))
st.caption(i18n.m('Olasılığı en yüksek coinlere parçalı sermaye ayırır; yükseliş sürerken pozisyonu korur, düşüş öngörüsünde kapatır. **NO-GO** — gerçek emir gönderilmez, tüm işlemler kurgusaldır.'))

gate = order_gate.status()
st.error(i18n.m('**CANLI İŞLEM KAPALI** · emir kapısı: PAPER-ONLY · karar: NO-GO · gerçek bakiye riske atılmaz.'),
         icon=":material/lock:")

SEMFOL = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT")

RISK: dict[str, dict[str, Any]] = {
    "Temkinli": {"entry_p": 0.60, "slices": 2, "top_k": 2,
                 "trail_atr": 3.0, "down_p": 0.47},
    "Dengeli": {"entry_p": 0.56, "slices": 3, "top_k": 3,
                "trail_atr": 2.0, "down_p": 0.49},
    "Atak": {"entry_p": 0.52, "slices": 5, "top_k": 5,
             "trail_atr": 1.5, "down_p": 0.51},
}


@st.cache_data(ttl=600, show_spinner=False)
def _veri(bars: int) -> dict[str, list[float]]:
    """Salt okunur gerçek fiyat; ağ hatasında boş döner, sayfa çökmez."""
    try:
        oran = float(bnb_public_data.usdtry())
    except Exception:
        oran = 0.0
    out: dict[str, list[float]] = {}
    for sembol in SEMFOL:
        try:
            satirlar = public_klines.fetch(sembol, "1h", total=bars)
            fiyatlar = [float(s[4]) * oran for s in satirlar
                        if float(s[4]) > 0]
            if len(fiyatlar) >= 400:
                out[sembol] = fiyatlar
        except Exception:
            continue
    return out


settings = st.session_state.get("settings") or core.default_settings()
kayitli = dict(settings.get("probability") or {})
if "olasilik_aktif" not in st.session_state:
    st.session_state.olasilik_aktif = bool(kayitli.get("enabled", False))
if "olasilik_yontem" not in st.session_state:
    st.session_state.olasilik_yontem = kayitli.get(
        "mode", "Parçalı rotasyon")
if "olasilik_risk" not in st.session_state:
    st.session_state.olasilik_risk = kayitli.get("risk", "Dengeli")

st.subheader(i18n.m('Özelliği etkinleştir'), divider="gray")
aktif = st.toggle(
    i18n.m('Olasılık portföyünü etkinleştir (kağıt mod)'),
    key="olasilik_aktif",
    help=i18n.m('Açıldığında parçalı dağıtım hesaplanır ve arka plandaki kurgusal motor gerçek fiyatları izlemeye başlar. Gerçek emir kapısını açmaz.'))
yontem = st.segmented_control(
    i18n.m('Yöntem'), ["Parçalı rotasyon", "Yükselişte tut"],
    key="olasilik_yontem")
risk = st.segmented_control(
    i18n.m('Risk düzeyi'), list(RISK), key="olasilik_risk",
    help=i18n.m('Atak: daha düşük olasılık eşiği ve daha fazla parça. Yalnızca kurgusal sermaye dağıtımını değiştirir.'))

with st.container(horizontal=True):
    if st.button(i18n.m('Ayarı kaydet'), type="primary", icon=":material/save:",
                 key="olasilik_kaydet"):
        yeni = dict(settings)
        yeni["probability"] = {
            "enabled": bool(st.session_state.olasilik_aktif),
            "mode": str(st.session_state.olasilik_yontem),
            "risk": str(st.session_state.olasilik_risk),
        }
        if st.session_state.get("guest_read_only"):
            st.warning(i18n.m('Misafir modu salt okunur — ayar yalnızca bu oturum için geçerli, dosyaya kaydedilmedi.'),
                       icon=":material/lock:")
        else:
            st.session_state.settings = yeni
            core.save_settings(yeni, auth.settings_path(
                st.session_state.user))
            motor.save_config(yeni["probability"]["enabled"],
                              yeni["probability"]["mode"],
                              yeni["probability"]["risk"])
            st.toast(i18n.m('Olasılık ayarı kaydedildi; kurgusal motor ayarı güncellendi.'), icon=":material/check:")

@st.fragment(run_every="5s")
def _canli_motor() -> None:
    """::DEV — Kâr odaklı kurgusal motor 5 sn'de bir tazelenir."""
    import time as _time

    st.subheader(i18n.m('Canlı kurgusal motor'), divider="gray")
    try:
        durum = motor.snapshot()
        mcfg = durum.get("config") or {}
        mstate = durum.get("state") or {}
        acik = mstate.get("positions") or {}
        d1, d2, d3, d4 = st.columns(4)
        d1.metric(i18n.m("Motor"), i18n.m("AÇIK") if mcfg.get("enabled") else "KAPALI")
        d2.metric(i18n.m("Açık kurgusal pozisyon"), len(acik))
        d3.metric(i18n.m("Kümülatif net"), f"%{float(mstate.get('net_pct_cum', 0)):.2f}")
        d4.metric(i18n.m("Kapanan işlem"), mstate.get("closed", 0))
        if acik:
            st.write(i18n.m("Açık parçalar: ") + ", ".join(
                s[:3] + "/TRY" for s in acik))
        # Motor döngüsü 5 dk (poll_sec=300); durum dosyası son işlemde yazılır.
        _yas = None
        try:
            _upd = float(mstate.get("updated") or 0)
            if _upd > 0:
                _yas = int(max(0, _time.time() - _upd))
        except Exception:
            _yas = None
        _mod = mcfg.get("mode", "—")
        _risk = mcfg.get("risk", "—")
        st.caption(
            i18n.m("🟢 **CANLI** · her 5 sn'de okunur · mod **") + str(_mod) +
            i18n.m("** · risk **") + str(_risk) + "**" +
            (f" · son durum yazımı {_yas} sn önce" if _yas is not None else "") +
            i18n.m(" · Motor yalnızca kurgusal deftere yazar; gerçek emir, çekme "
            "ve transfer kapalıdır. **NO-GO** · CANLI İŞLEM KAPALI."))
    except Exception:
        st.caption(i18n.m('Motor durumu okunamadı; gerçek emir kapalı. **NO-GO**.'))


_canli_motor()

st.subheader(i18n.m('Maker / spread gerçeği'), divider="gray")
try:
    ms = maker_spread.summary()
    m1, m2, m3 = st.columns(3)
    m1.metric(i18n.m("Gerçek makas (ort.)"), f"%{float(ms.get('spread_avg_pct', 0)):.5f}")
    m2.metric(i18n.m("Gönderilen emir"), ms.get("order_sent", 0))
    m3.metric(i18n.m("Kayıtlı tur"), ms.get("records", 0))
    st.caption(i18n.m('Gözlenen makas, maker komisyon tabanının çok altında; kotasyon açılmıyor. **NO-GO** · CANLI İŞLEM KAPALI.'))
except Exception:
    st.caption(i18n.m('Maker/spread durumu okunamadı; gerçek emir kapalı. **NO-GO**.'))

if not aktif:
    st.info(i18n.m('Özellik kapalı. Açmak için üstteki anahtarı kullanın. Sistem bu arada standart kağıt mod kurallarıyla çalışmaya devam eder.'))
    st.caption(i18n.m('NO-GO · gerçek emir kapalı · kurgusal işlem yok.'))
    st.stop()

par = RISK.get(str(risk), RISK["Dengeli"])
maliyet = float(fee_model.from_config().get(
    "round_trip_taker_pct", 0)) * 100.0

st.success(i18n.m("Özellik **ETKİN** · yöntem: ") + str(yontem) +
           i18n.m(" · risk: ") + str(risk) + i18n.m(" · tur maliyeti: %") +
           f"{maliyet:.2f}", icon=":material/check:")

veri = _veri(1500)
if not veri:
    st.warning(i18n.m('Canlı fiyat verisine şu anda ulaşılamadı; sonuç hesaplanamadı. Gerçek emir yine kapalı.'), icon=":material/warning:")
    st.caption(i18n.m('NO-GO · gerçek emir kapalı · veri yok.'))
    st.stop()

try:
    if yontem == "Yükselişte tut":
        sonuc = yukselis_takibi.evaluate(
            veri, cost_pct=maliyet, entry_p=par["entry_p"],
            down_p=par["down_p"], trail_atr=par["trail_atr"],
            slices=par["slices"], top_k=par["top_k"])
    else:
        sonuc = olasilik_portfoy.evaluate(
            veri, cost_pct=maliyet, top_k=par["top_k"],
            slices=par["slices"], entry_p=par["entry_p"])
except Exception as exc:
    st.warning(i18n.m("Hesaplama tamamlanamadı (") + type(exc).__name__ +
               i18n.m("). Gerçek emir kapalı."), icon=":material/warning:")
    st.caption(i18n.m('NO-GO · gerçek emir kapalı · hesaplama yok.'))
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric(i18n.m("Net (maliyet sonrası)"), f"%{float(sonuc.get('net_pct') or 0):.2f}")
c2.metric(i18n.m("Kurgusal işlem"), sonuc.get("trades", 0))
c3.metric("DSR", (sonuc.get("dsr") or {}).get("dsr", "yok"))
c4.metric("PBO", (sonuc.get("pbo") or {}).get("pbo", "yok"))

dsr = (sonuc.get("dsr") or {}).get("dsr")
pbo = (sonuc.get("pbo") or {}).get("pbo")
if dsr is not None and pbo is not None and dsr >= 0.95 and pbo < 0.10:
    st.warning(i18n.m('İstatistiksel eşikler görünüyor; bu yalnızca kağıt üstü bir bulgudur. Gerçek mod için ayrı denetim gerekir.'),
               icon=":material/science:")
else:
    st.caption(i18n.m('İstatistiksel eşikler (DSR ≥ 0,95 / PBO < 0,1) karşılanmadı — bu yüzden gerçek mod açılmıyor. **NO-GO**.'))

st.subheader(i18n.m('Parçalı dağıtım önerisi (kurgusal)'), divider="gray")
try:
    olasiliklar = olasilik_portfoy.probabilities(veri)
    sirali = sorted(((s, float(p[-1])) for s, p in olasiliklar.items()),
                    key=lambda x: x[1], reverse=True)[:par["top_k"]]
    toplam = sum(p for _, p in sirali) or 1.0
    for s, p in sirali:
        pay = 100.0 * p / toplam / par["slices"]
        st.write(i18n.m('**{p0}/TRY** · yükseliş olasılığı %{p1:.1f} · parça başına kurgusal ağırlık %{p2:.1f}', p0=s[:3], p1=p * 100, p2=pay))
except Exception:
    st.caption(i18n.m('Dağıtım önerisi hesaplanamadı; emir gönderilmedi.'))

st.caption(i18n.m('Bu ekran yalnızca kurgusal dağıtım gösterir. Gerçek emir, çekme ve transfer kapalıdır. **NO-GO** · CANLI İŞLEM KAPALI.'))
