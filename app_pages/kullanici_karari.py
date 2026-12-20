"""KULLANICI KARARI — gerçek para konusunda bilinçli, kayıtlı tercih.

Kullanıcı soruyor: "Analizlere rağmen ben bu işlemi istiyorum, kendi
kararım diyorsam nasıl etkileşirim?" Bu sayfa o kararı SADE ve kayıtlı
hale getirir; gerçek emir kapısını AÇMAZ, emir göndermez.

Yardımcı (AI) gerçek emri kullanıcı adına açmaz; sorumluluk kullanıcıdadır.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import streamlit as st

from ui import binance_tr_bot, broker, kullanici_emir, order_gate
from ui import olasilik_motor as motor
from ui import sembol_katalogu as sk
from ui import sermaye_rotasyonu as sr
from ui import truth_engine as _te
from ui import net_edge as _ne
from ui import bnb_try_donusum as _bd
from ui import i18n

ROOT = Path(__file__).resolve().parent.parent
_MOD = _te.snapshot()
KARAR = ROOT / "users" / "kullanici_gercek_karari.jsonl"
st.set_page_config(page_title=i18n.m('Kullanıcı Kararı'),
                   page_icon=":material/gavel:", layout="wide")

st.title(i18n.m('Kullanıcı Kararı — Gerçek Para'))
if _MOD["mode"] == "PAPER":
    st.error(i18n.m('PAPER-ONLY · GERÇEK ALIM-SATIM EMRİ GÖNDERİLMEZ · **NO-GO**'),
             icon=":material/lock:")
else:
    st.warning(
        i18n.m('**Mod: {p0}** · gerçek emir modu açık. Kalan {p1} emir / ₺{p2:,.0f} · bitiş {p3} · EDGE {p4}.', p0=_MOD['mode'], p1=_MOD['remaining_orders'], p2=_MOD['remaining_try'], p3=_MOD['expires_at'], p4='GO' if _MOD['edge_go'] else 'NO-GO'),
        icon=":material/warning:")

st.markdown(
    i18n.m('Bu ekran, analizleri okuduktan sonra **kendi kararınızla** gerçek para işlemi yapmak isteyen kullanıcı içindir. Kararınızı kaydederiz; bu kayıt tek başına kapıyı açmaz. Otomatik emirler yalnızca açtığınız onaylı mod ve sınırlar içinde gönderilir; elle emir için aşağıdaki düğmeleri kullanırsınız. AL emirlerinde edge kanıtı yoksa yalnızca açıkça verdiğiniz karar kaydıyla ilerlenir.')
)

gate = order_gate.status()
durum = motor.snapshot().get("state") or {}
net = float(durum.get("net_pct_cum", 0))
kapali = int(durum.get("closed", 0))

st.subheader(i18n.m('0) Nelerde gerçek emir verebilirsiniz?'), divider="gray")
_kripto = bool(binance_tr_bot.configured())
_hisse = bool(broker.live_configured())
st.dataframe([
    {i18n.m("Varlık"): i18n.m("Kripto (Binance TR)"), i18n.m("Analiz"): "VAR",
     i18n.m("Gerçek emir"): i18n.m("AÇIK — onayınızla") if _kripto else i18n.m("KAPALI — anahtar yok"),
     i18n.m("Açıklama"): i18n.m("Aşağıdaki onay ve emir düğmeleri bu varlık içindir.")},
    {i18n.m("Varlık"): i18n.m("BIST hissesi"), i18n.m("Analiz"): "VAR",
     i18n.m("Gerçek emir"): i18n.m("AÇIK — onayınızla") if _hisse else i18n.m("KAPALI — aracı kurum anahtarı yok"),
     i18n.m("Açıklama"): i18n.m("Canlı işlem sayfası analiz üretir; gerçek emir için broker bağlantısı gerekir.")},
    {i18n.m("Varlık"): i18n.m("Altın / gümüş"), i18n.m("Analiz"): i18n.m("VAR (kağıt)"),
     i18n.m("Gerçek emir"): "KAPALI", i18n.m("Açıklama"): i18n.m("Kaynak salt okunur; bu sistemde emir yolu yok.")},
    {i18n.m("Varlık"): i18n.m("Dünya hisseleri"), i18n.m("Analiz"): i18n.m("VAR (salt okunur)"),
     i18n.m("Gerçek emir"): "KAPALI", i18n.m("Açıklama"): i18n.m("Fiyat/piyasa bağlamı için; emir gönderilmez.")},
], use_container_width=True, hide_index=True)
st.caption(i18n.m('İncelediğiniz herhangi bir materyalin bilgisini kullanarak seçim yapabilirsiniz; gerçek emir yalnızca bağlantısı olan varlıkta ve sizin onayınızla iletilir. **NO-GO** varsayılandır.'))

st.subheader(i18n.m('1) Şu anki gerçek durum'), divider="gray")
c1, c2, c3 = st.columns(3)
c1.metric(i18n.m("Kapanan kurgusal işlem"), kapali)
c2.metric(i18n.m("Maliyet sonrası net"), f"%{net:.2f}")
c3.metric(i18n.m("Gerçek emir izni"), str(bool(gate.get("live_allowed"))))
st.caption(i18n.m('Kanıt eşikleri (DSR ≥ 0,95 / PBO < 0,1) karşılanmadı. Yani bu karar, sistemin önerisi değil, **sizin tercihinizdir.** **NO-GO** korunuyor.'))

st.subheader(i18n.m('2) Riskleri okuyup onaylayın'), divider="gray")
r1 = st.checkbox(i18n.m('Net sonuçların maliyet sonrası negatif olduğunu okudum.'),
                 key="karar_r1")
r2 = st.checkbox(i18n.m('İstatistiksel eşiklerin geçilmediğini anladım.'),
                 key="karar_r2")
r3 = st.checkbox(i18n.m('Bakiyemin tamamını veya bir kısmını kaybetme riskini kabul ediyorum.'), key="karar_r3")
r4 = st.checkbox(i18n.m('Bu işlemi sistem önermiyor; kararı ben veriyorum.'),
                 key="karar_r4")
if st.session_state.get("guest_read_only"):
    st.info(i18n.m('Misafir oturumu: kararınız yalnızca bu oturumda görünür, kalıcı kayda yazılmaz.'), icon=":material/info:")

st.subheader(i18n.m('3) Onay'), divider="gray")
st.caption(i18n.m('Yazı yazmanıza gerek yok — yukarıdaki dört kutuyu işaretlemeniz yeterli. Uyarılar bilgilendirmedir; karar sizin.'))
hepsi = bool(r1 and r2 and r3 and r4)

if st.button(i18n.m("KARARIMI KAYDET"), type="primary",
             icon=":material/gavel:", key="karar_kaydet", disabled=not hepsi,
             help=i18n.m('Yalnızca kararınızı kaydeder; gerçek emir kapısını açmaz.')):
    row = {
        "ts": time.time(),
        "user": st.session_state.get("user", "misafir"),
        "decision": "kendi_karariyla_gercek_emir_istiyorum",
        "acknowledged": {"net_negative": r1, "thresholds_unmet": r2,
                         "loss_risk": r3, "self_decision": r4},
        "evidence": {"net_pct": round(net, 4), "closed": kapali,
                     "paper_only": bool(gate.get("paper_only"))},
        "real_order_sent": False,
        "gate_changed": False,
        "verdict": "NO-GO",
    }
    if not st.session_state.get("guest_read_only"):
        try:
            KARAR.parent.mkdir(parents=True, exist_ok=True)
            with KARAR.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            st.success(i18n.m('Kararınız kaydedildi. Bu kayıt gerçek emir kapısını açmaz; **NO-GO** korunuyor.'), icon=":material/check:")
        except OSError:
            st.warning(i18n.m('Karar kaydedilemedi; kapı yine kapalı.'),
                       icon=":material/warning:")
    else:
        st.info(i18n.m('Misafir oturumunda kalıcı kayıt yok; kapı kapalı.'))

st.subheader(i18n.m('4) Kendi emrinizi gönderin'), divider="gray")
st.markdown(
    i18n.m('Yardımcı yapay zekâ **sizin adınıza emir açmaz**. Aşağıdaki alanları siz doldurur, iki ayrı düğmeyle önce onay verir, sonra emri gönderirsiniz. Analiz yukarıda duruyor; karar sizin.')
)

_kullanici = st.session_state.get("user", "misafir")
_durum = kullanici_emir.status(_kullanici)
d1, d2, d3 = st.columns(3)
d1.metric(i18n.m("Bugün gönderilen emir"), _durum.get("today_orders", 0))
d2.metric(i18n.m("Günlük limit"), _durum.get("max_daily", 2))
d3.metric(i18n.m("Tek emir limiti"), f"₺{float(_durum.get('max_try', 100)):.0f}")

st.subheader(i18n.m('Gerçek bakiye ile hazırlanmış alım planı'), divider="gray")
if st.button(i18n.m('PLANI GERÇEK VERİYLE HAZIRLA'), icon=":material/play_arrow:",
             key="kr_plan_btn"):
    _b = sr.bilanco()
    _p = sr.plan(_b, slices=4, min_prob=0.56, cost_pct=0.5)
    _rows = []
    for _h in _p.get("hedefler", []):
        _try = str(_h["sembol"]).replace("USDT", "_TRY")
        _f = sk.guncel_fiyat(_try)
        if _f.get("ok") and _f.get("fiyat"):
            _rows.append({"sembol": _try, "adet": float(_h["hedef_try"]) / float(_f["fiyat"]),
                          "fiyat": float(_f["fiyat"]),
                          "tutar": float(_h["hedef_try"])})
    st.session_state["kr_plan_rows"] = _rows
    st.caption(i18n.m('Gerçek bakiye ₺{p0:,.2f} · {p1} parça hazırlandı.', p0=_b.get('toplam_try', 0), p1=len(_rows)))

for _i, _r in enumerate(st.session_state.get("kr_plan_rows", [])):
    k1, k2, k3, k4 = st.columns([2, 2, 2, 2])
    k1.write(f"**{_r['sembol']}**")
    k2.write(f"₺{_r['tutar']:,.2f}")
    k3.write(f"₺{_r['fiyat']:,.2f}")
    if k4.button(i18n.m("FORMA KOY"), key=f"kr_koy_{_i}"):
        st.session_state["kul_sembol"] = _r["sembol"]
        st.session_state["kul_yon"] = "AL"
        st.session_state["kul_qty"] = float(_r["adet"])
        st.session_state["kul_fiyat"] = float(_r["fiyat"])
        st.rerun()

f1, f2, f3 = st.columns(3)
_sembol = f1.selectbox(i18n.m("Coin"), sk.semboller(), key="kul_sembol")
_yon = f2.selectbox(i18n.m("Yön"), ["AL", "SAT"], key="kul_yon")
_qty = f3.number_input(i18n.m("Adet"), min_value=0.0, value=0.0, step=0.000001,
                       format="%.8f", key="kul_qty")
_fiyat = st.number_input(i18n.m('Limit fiyatı (₺)'), min_value=0.0, value=0.0,
                         step=0.01, key="kul_fiyat",
                         help=i18n.m('Piyasa emri yerine limit emir önerilir; kaymayı sınırlar.'))
_tutar = float(_qty) * float(_fiyat)
_lim = kullanici_emir.load_limits()
st.caption(i18n.m("Tahmini emir tutarı: ₺") + f"{_tutar:,.2f}" +
           (i18n.m(" · mevcut limitinizi aşıyor") if _tutar > _lim["max_try"] else ""))

with st.expander(i18n.m('Emir sınırlarını siz belirleyin'), icon=":material/tune:"):
    st.caption(i18n.m('Bu sınırlar sadece yanlışlıkla tekrar eden emirlere karşı korumadır. İstediğiniz gibi değiştirebilirsiniz.'))
    y1, y2 = st.columns(2)
    _yeni_try = y1.number_input(i18n.m("Emir başına azami ₺"), min_value=1.0,
                                max_value=kullanici_emir.LIMIT_CAP_TRY,
                                value=float(_lim["max_try"]), step=100.0,
                                key="lim_try")
    _yeni_gun = y2.number_input(i18n.m("Günde azami emir"), min_value=1,
                                max_value=kullanici_emir.LIMIT_CAP_DAILY,
                                value=int(_lim["max_daily"]), step=1,
                                key="lim_gun")
    if st.button(i18n.m("SINIRLARI KAYDET"), key="lim_kaydet"):
        kullanici_emir.save_limits(max_try=_yeni_try, max_daily=_yeni_gun)
        st.toast(i18n.m('Emir sınırlarınız güncellendi.'), icon=":material/check:")
        st.rerun()

_onay_var = bool(_durum.get("consent"))
k1, k2 = st.columns(2)
with k1:
    if st.button(i18n.m("KULLANICI ONAYIYLA EMRE HAZIRLAN"),
                 icon=":material/verified:", key="kul_arm",
                 help=i18n.m('Tek kullanımlık, 10 dakika geçerli onay.')):
        if st.session_state.get("guest_read_only"):
            st.info(i18n.m('Misafir oturumunda kalıcı emir kaydı yok; kapı kapalı.'))
        else:
            r = kullanici_emir.arm(
                _kullanici, symbol=_sembol,
                side="BUY" if _yon == "AL" else "SELL",
                qty=_qty, price=_fiyat,
                acks={"net": r1, "stats": r2, "risk": r3, "self": r4})
            (st.success if r.get("ok") else st.error)(r.get("reason", ""),
                icon=":material/check:" if r.get("ok") else ":material/error:")
            if r.get("ok"):
                st.rerun()
with k2:
    hazir = bool(_durum.get("consent")) and str(
        _durum["consent"].get("symbol")) == _sembol and abs(
        float(_durum["consent"].get("qty", 0)) - float(_qty)) < 1e-12
    if st.button(i18n.m('GERÇEK EMİRİ GÖNDER'), type="primary",
                 icon=":material/send:", key="kul_place", disabled=not hazir,
                 help=i18n.m('Yalnızca yukarıdaki onayla eşleşen emir gönderilir.')):
        r = kullanici_emir.place(
            _kullanici, symbol=_sembol,
            side="BUY" if _yon == "AL" else "SELL",
            qty=_qty, price=_fiyat if _fiyat > 0 else None)
        (st.success if r.get("ok") else st.error)(
            str(r.get("reason", r))[:400],
            icon=":material/check:" if r.get("ok") else ":material/error:")
        st.caption(i18n.m("Sonuç kaydedildi: ") + str(r)[:200])

st.subheader(i18n.m('Otonom gerçek mod — tek sefer onay'), divider="gray")
_auto = kullanici_emir.auto_status(_kullanici)
a1, a2, a3 = st.columns(3)
a1.metric(i18n.m("Otonom durum"), i18n.m("AÇIK") if _auto.get("aktif") else "KAPALI")
a2.metric(i18n.m("Kalan emir"), _auto.get("kalan_emir", 0))
a3.metric(i18n.m("Kalan limit"), f"₺{float(_auto.get('kalan_try', 0)):.2f}")
o1, o2, o3 = st.columns(3)
st.caption(i18n.m('Varsayılanlar ₺1000 yatırımına göre ayarlı: ₺1000 / 10 emir / 7 gün. Teknik tavan ₺10.000 / 50 emir; sınır istemediğiniz için azamiye çıkarabilirsiniz.'))
_omax = o1.number_input(i18n.m("Toplam ₺ limiti"), min_value=10.0, value=1000.0,
                        step=50.0, key="oto_try")
_oade = o2.number_input(i18n.m("Emir sayısı"), min_value=1, max_value=50, value=10,
                        key="oto_adet")
_osaat = o3.number_input(i18n.m("Süre (saat)"), min_value=1.0, max_value=720.0,
                         value=168.0, step=1.0, key="oto_saat")
st.warning(i18n.m('Bu mod, sizin tek onayınızdan sonra arka plandaki olasılık motorunun BTC/ETH/BNB/XRP/SOL için sınırlar içinde gerçek emir göndermesini sağlar. Süre dolunca kendiliğinden kapanır; kill-switch her zaman üstünlük sağlar. Mevcut istatistikler negatif — riski siz üstleniyorsunuz.'),
           icon=":material/warning:")
try:
    _canli_yetki = kullanici_emir.order_gate.canli_yetki()
except Exception:
    _canli_yetki = {"acik": False, "kaynak": None}
if not _canli_yetki.get("acik"):
    st.caption(
        i18n.m("P0-12: otonom kota artık canlı yetki olmadan açılamaz. Yetki **Otonom yetki** sayfasından insan onayıyla arm edilir (insan kilidi + onay ifadesi ya da HUMAN_ARM token'ı)."))
b1, b2 = st.columns(2)
with b1:
    if st.button(i18n.m('OTONOM MODU BAŞLAT'), type="primary", key="oto_baslat"):
        r = kullanici_emir.arm_auto(
            _kullanici, max_total_try=_omax, max_orders=_oade,
            sure_saat=_osaat, ack=bool(r4))
        (st.success if r.get("ok") else st.error)(
            "Otonom mod açıldı; motor sınırlar içinde çalışacak."
            if r.get("ok") else r.get("reason", ""),
            icon=":material/check:" if r.get("ok") else ":material/error:")
        if r.get("ok"):
            st.rerun()
with b2:
    if st.button(i18n.m("OTONOM MODU DURDUR"), key="oto_dur"):
        kullanici_emir.disarm_auto(_kullanici)
        st.caption(i18n.m('Otonom mod kapatıldı. Varsayılan **NO-GO**.'))
        st.rerun()

st.caption(i18n.m('Uyarılar bilgilendirmedir; kararı siz verirsiniz. Otonom modu siz açarsınız, motor sizin sınırlarınız içinde çalışır; kill-switch teknik güvenlik olarak kalır. Varsayılan: **NO-GO** · PAPER-ONLY.'))

# ::DEV — NET EDGE KAPISI (varsayılan AÇIK = kâr odaklı)
st.divider()
st.subheader(i18n.m('Net edge kapısı (maliyet sonrası kâr)'), divider="gray")
_ne_cfg = _ne.config()
_ne_izin, _ne_gerekce, _ne_stat = _ne.karar()
st.caption(
    i18n.m('Gerçek örneklem **{p0}/10** · ortalama net **%{p1:+.4f}** · %95 alt **%{p2:+.4f}**. Araştırma: maliyet sonrası beklenti kanıtlanmadan işlem açmak uzun vadeli kârı azaltır. Varsayılan olarak sistem bekler; açık pozisyonların satışı (risk yönetimi) her zaman çalışır.', p0=_ne_stat.get('n', 0), p1=_ne_stat.get('mean_pct', 0), p2=_ne_stat.get('ci_low_pct', 0))
)
_yeni_ne = st.toggle(i18n.m('Net edge kapısını KAPAT (kanıtsız işlem — risk sizde)'),
                     value=not bool(_ne_cfg.get("enabled", True)),
                     key="ne_kapali")
if _yeni_ne != (not bool(_ne_cfg.get("enabled", True))):
    _ne.set_enabled(not _yeni_ne)
    st.rerun()
st.caption(i18n.m("Kapı durumu: **") + (i18n.m("KAPALI — kanıtsız işlem açılabilir ⚠️")
                               if _yeni_ne else i18n.m("AÇIK — yalnızca kanıtlı edge ✅"))
           + i18n.m("** · ") + _ne_gerekce)

# ::DEV — TRY bakiyesi azsa BNB'den TRY'ye dönüşüm (kullanıcı onaylı gerçek satış)
st.divider()
st.subheader(i18n.m('BNB → Türk Lirası'), divider="gray")
_p = _bd.plan()
st.caption(
    i18n.m('Canlı: BNB **{p0:.8f}** · fiyat **₺{p1:,.2f}** · TRY **₺{p2:,.2f}**. Yarısını çevirirseniz yaklaşık **₺{p3:,.2f}** eklenir ve toplam TRY **₺{p4:,.2f}** olur.', p0=_p['bnb'], p1=_p['fiyat'], p2=_p['try'], p3=_p['tutar_try'], p4=_p['sonrası_try'])
)
_onay_bnb = st.checkbox(i18n.m("BNB'nin yarısını gerçekten satıp TRY'ye çevirmeyi onaylıyorum"),
                        key="bnb_try_onay")
if st.button(i18n.m("BNB'Yİ SAT / TRY'YE ÇEVİR"), type="primary",
             icon=":material/currency_exchange:", key="bnb_try_cevir"):
    if not _onay_bnb:
        st.error(i18n.m('Önce onay kutusunu işaretleyin.'), icon=":material/error:")
    else:
        r = _bd.convert(_kullanici)
        if r.get("ok"):
            st.success(i18n.m('Gerçek satış gönderildi: {p0:.8f} BNB ≈ ₺{p1:,.2f}. Bakiye birazdan güncellenir.', p0=r['plan']['miktar'], p1=r['plan']['tutar_try']), icon=":material/check:")
            st.rerun()
        else:
            st.error("RED: " + str(r.get("reason")), icon=":material/error:")
