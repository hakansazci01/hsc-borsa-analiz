"""SİSTEM DURUMU — kullanıcının anlayacağı net bilgi paneli.

"Sistem çalışıyor mu? Ne test edildi, ne edilmedi? Menüdeki her seçenek
ne yapıyor?" sorularını tek sayfada, sade Türkçeyle yanıtlar.
Koddan kanıt okur; tahmin veya kâr iddiası üretmez.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import streamlit as st

from ui import autonomous_ops, maker_spread, order_gate
from ui import kullanici_emir as _ke
from ui import olasilik_motor as motor
from ui import truth_engine as _te
from ui import i18n

ROOT = Path(__file__).resolve().parent.parent
st.set_page_config(page_title=i18n.m('Sistem Durumu'), page_icon=":material/fact_check:",
                   layout="wide")

MODULLER = (
    ("Gözetleyici", "ui.watchdog_runner"),
    ("İşlem motoru", "ui.tr_runner"),
    ("Zamanlayıcı", "ui.autonomous_scheduler"),
    ("Yönetici", "ui.autonomous"),
    ("Kâğıt olasılık motoru", "ui.olasilik_motor"),
)

MENU = {
    "BOT DURUMU": "Canlı süreçler, kilitler, bakiye, frenler ve son çevrim zamanı.",
    "Cihaz aynası": "Telefon ve bilgisayar arasındaki komut sırasını gösterir (salt okunur).",
    "ANA PANEL": "Tüm göstergeleri ve izleme verisini tek ekranda toplar (salt okunur).",
    "KÂR MERKEZİ": "Edge kilidi, maliyet modeli, HODL karşılaştırması ve kontrol sonuçları.",
    "Olasılık Portföyü": "Olasılığa göre parçalı dağıtım, kurgusal motor ve maker/spread gerçeği.",
    "CANLI İŞLEM AKIŞI": "Kurgusal alım/satımlar, net Kar/Zarar ve işlem defteri.",
    "Akıllı Panel": "Piyasa durumu, tek net karar ve kurgusal portföy özeti.",
    "İşlem ajansı": "Seçilen hisse için giriş, stop, hedef ve boyut planı.",
    "Anlık sinyal": "1 dakikalık mumlardan AL / BEKLE / SAT tetikleyicisi.",
    "Sinyal terminali": "İzlenen hisseleri sürekli değerlendirir, karar değişince haber verir.",
    "Hesabım": "Kurgusal portföy, karar geçmişi ve verilerinizi yönetir.",
    "Sinyal performansı": "Kapanan kurgusal sinyallerin R çarpanı ve başarı oranı.",
    "Ayarlar": "İzleme listesi, eşikler, ağırlıklar, risk ve bildirimler.",
    "BIST tarayıcı": "804 BIST hissesini teknik koşullarla tarar.",
    "İşlem botu": "Hisse sorup sohbet tarzında analiz ve AL/BEKLE/SAT kararı alırsınız.",
    "Canlı işlem": "Gerçek fiyat, KAP haberleri ve teknik sinyallerle karar kartı.",
    "Akıllı risk merkezi": "Piyasa rejimi, Kelly boyutu, Monte Carlo ve portföy riski.",
    "Strateji laboratuvarı": "Walk-forward doğrulama ve parametre duyarlılığı.",
    "Denetim ve doğrulama": "Hata kaynakları, istatistiksel güven ve para öncesi kontroller.",
    "Hata Panosu": "Ret, HALT, UNKNOWN ve mutabakat uyuşmazlıklarını listeler.",
    "Paper Raporu (14 gün)": "Tamamlanan kurgusal işlemler ve net sonuçlar.",
    "Dünya İzleme": "Makro takvim ve piyasa bağlamı (salt okunur, emir kaynağı değil).",
    "Dünya Borsaları": "30 borsa ve sembol listesi (salt okunur, emir yok).",
    "Piyasa analizi": "İzleme listesini tarar, sinyal ve güven skoru üretir.",
    "Hisse detayı": "Fiyat, göstergeler ve hisse bazlı backtest grafikleri.",
    "Portföy ve test": "Dağılım önerisi ve getiri karşılaştırması.",
    "Meta işbirliği": "Yapay zekâlar arası hipotez-test-karar kaydı.",
    "Sinyal kalitesi": "Rank IC, isabet, bozunma ve turnover ölçümleri.",
    "Fırsat maliyeti": "Strateji getirisini BTC tutmak ve nakitle karşılaştırır.",
    "Finansal analiz": "Ulcer Index, drawdown süresi ve net beklenti aralığı.",
}


def _json(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _sade(metin: str) -> str:
    """Teknik dosya adlarını kullanıcı diline çevir (sızıntı önleme)."""
    metin = str(metin)
    metin = re.sub(r"(?:[\w/\\.-]+/)?[\w-]+\.py", "ilgili modül", metin)
    return re.sub(r"(?:[\w/\\.-]+/)?[\w-]+\.(?:jsonl|json|md)", "kayıt", metin)


st.title(i18n.m('Sistem Durumu — Net Bilgi'))
# A.6 — kalıcı dil seçici (users/dil.json)
try:
    i18n.dil_secici()
except Exception:
    pass
st.caption(i18n.m('Bu sayfa sistemin gerçekten çalışıp çalışmadığını, hangi testlerin geçtiğini ve hangi seçeneğin ne yaptığını gösterir. **NO-GO** · gerçek emir kapalı.'))

gate = order_gate.status()
_mod_snapshot = _te.snapshot()
_gercek_emir_sayisi = sum(1 for r in _ke._rows()
                          if str(r.get("kind")) == "ORDER")
_gercek_acik = len(_ke.real_positions())
durum = _json(ROOT / "reports" / "dogrulama.json")
motor_durum = motor.snapshot()
motor_state = motor_durum.get("state") or {}
son_guncelleme = float(motor_state.get("updated", 0))
tur_yasi = max(0.0, time.time() - son_guncelleme) if son_guncelleme else 0.0

surec_durumlari = {ad: autonomous_ops.process_state(mod) for ad, mod in MODULLER}
hepsi_ayakta = all(v[0] for v in surec_durumlari.values())
motor_canli = bool(tur_yasi < 900)
dogru_calisiyor = bool(hepsi_ayakta and motor_canli and
                       _mod_snapshot.get("mode") != "HALTED")

if dogru_calisiyor:
    st.success(i18n.m('**SİSTEM ÇALIŞIYOR** — 5 süreç ayakta, kurgusal motor {p0} saniye önce tur attı. Mod: **{p1}** (gerçek emir defteri: {p2} kayıt).', p0=int(tur_yasi), p1=_mod_snapshot['mode'], p2=_gercek_emir_sayisi),
               icon=":material/check_circle:")
else:
    st.error(i18n.m('**DİKKAT** — bir süreç durmuş veya motor uzun süredir tur atmıyor. Bekçi 5 dakika içinde yeniden başlatmayı dener.'),
             icon=":material/warning:")

st.subheader(i18n.m('1) Neler çalışıyor?'), divider="gray")
satirlar = []
for ad, _modul in MODULLER:
    ayakta, pid, basla = surec_durumlari[ad]
    satirlar.append({"Bileşen": ad, "Durum": "ÇALIŞIYOR ✅" if ayakta else "DURDU ❌",
                     "PID": pid or "—", "Başlangıç": basla})
satirlar.append({"Bileşen": "Kurgusal motor turu",
                 "Durum": "CANLI ✅" if motor_canli else "BEKLİYOR ❌",
                 "PID": "—", "Başlangıç": f"{int(tur_yasi)} sn önce"})
st.dataframe(satirlar, use_container_width=True, hide_index=True)

try:
    _kayit_sayisi = len([x for x in
                         (ROOT / "users" / "olasilik_motor_ledger.jsonl")
                         .read_text(encoding="utf-8").splitlines() if x.strip()])
except OSError:
    _kayit_sayisi = 0
c1, c2, c3 = st.columns(3)
c1.metric(i18n.m("Defter kaydı"), _kayit_sayisi)
c2.metric(i18n.m("Kapanan işlem"), motor_state.get("closed", 0))
c3.metric(i18n.m("Maliyet sonrası net"), f"%{float(motor_state.get('net_pct_cum', 0)):.2f}")

st.subheader(i18n.m('2) Neler test edildi?'), divider="gray")
if durum:
    a1, a2, a3 = st.columns(3)
    a1.metric(i18n.m("Doğrulama"), f"{durum.get('passed')}/{durum.get('passed', 0) + durum.get('failed', 0)}")
    a2.metric(i18n.m("Başarısız kontrol"), durum.get("failed", 0))
    a3.metric(i18n.m("Son çalışma"), str(durum.get("at", "—"))[:16])
    st.caption(i18n.m('Doğrulama 14 kontrolü kapsar: kod derleme, tüm testler, kapı, config, kanıt, süreçler, arayüz sağlığı ve izolasyon.'))
    with st.expander(i18n.m('14 kontrolün ayrıntısı'), icon=":material/list:"):
        for row in durum.get("checks", []):
            st.write(i18n.m('**{p0}** · {p1} — {p2}', p0=row.get('status'), p1=_sade(row.get('check', '')), p2=_sade(row.get('detail', ''))))
else:
    st.warning(i18n.m('Doğrulama raporu okunamadı; test durumu bilinmiyor.'))

qa = ROOT / "reports" / "QA_TARAMASI_RAPORU.md"
try:
    metin = qa.read_text(encoding="utf-8")
    sayfa = [x for x in metin.splitlines() if x.startswith("Sayfa:")]
    endpoint = [x for x in metin.splitlines() if x.startswith("Endpoint:")]
    st.caption(i18n.m("Arayüz taraması: ") + (sayfa[0] if sayfa else "bilinmiyor") +
               " · " + (endpoint[0] if endpoint else "bilinmiyor"))
except OSError:
    st.caption(i18n.m('Arayüz taraması sonucu okunamadı.'))

st.subheader(i18n.m('3) Ne test edilmedi / bilinmiyor?'), divider="gray")
st.markdown(
    i18n.m('- **Gerçek emir defteri:** {p0} kayıt, açık gerçek pozisyon {p1}. Mod: **{p2}** — EDGE {p3}. Gerçek dolumlar kağıt defterden ayrı tutulur; tek Kar/Zarar kaynağı bir sonraki fazda birleştirilecek.\n- **Gerçek para kârı kanıtı yok** — maliyet sonrası net beklenti kanıtlanmadı; bu sayfa kâr iddiası üretmez.\n- **Canlı piyasa kayması ve dolum gecikmesi** yalnızca gerçek emir defterinden ölçülür; kurgusal defterden çıkarılmaz.\n- **Telefona kurulum** sizde; uygulama bunu kendi başına doğrulayamaz.\n- **İstatistiksel eşikler** (DSR ≥ 0,95 / PBO < 0,1) henüz geçilmedi.', p0=_gercek_emir_sayisi, p1=_gercek_acik, p2=_mod_snapshot['mode'], p3='GO' if _mod_snapshot['edge_go'] else 'NO-GO'))

st.subheader(i18n.m('4) Bu menüdeki seçenekler ne yapıyor?'), divider="gray")
st.caption(i18n.m('Aşağıdaki tablo, sol menüde gördüğünüz her seçeneğin tek cümlelik açıklamasıdır.'))
st.dataframe(
    [{i18n.m("Menü"): k, i18n.m("Ne yapar?"): v}
     for k, v in (dict(MENU) | {
         i18n.m("SİSTEM DURUMU"): i18n.m("Bu sayfayı açar: çalışma, test ve bilinmeyenler.")
     }).items()],
    use_container_width=True, hide_index=True)

st.subheader(i18n.m('5) Son kurgusal işlemler ve kapı'), divider="gray")
try:
    kayitlar = [json.loads(x) for x in
                (ROOT / "users" / "olasilik_motor_ledger.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
    son = kayitlar[-5:]
    st.dataframe(
        [{i18n.m("Zaman"): str(r.get("ts", ""))[:19], i18n.m("Coin"): r.get("symbol", "—"),
          i18n.m("İşlem"): r.get("side", "—"),
          i18n.m("Olasılık"): r.get("probability", "—"),
          i18n.m("Net %"): r.get("net_pct", "—")} for r in son],
        use_container_width=True, hide_index=True)
except (OSError, ValueError):
    st.caption(i18n.m('Kurgusal işlem defteri henüz yok.'))
if _mod_snapshot["mode"] == "PAPER":
    st.error(i18n.m('**Mod: PAPER-ONLY** · gerçek emir: 0 · karar: **NO-GO**'),
             icon=":material/lock:")
else:
    st.warning(
        i18n.m('**Mod: {p0}** · gerçek emir kaydı: {p1} · kalan {p2} emir / ₺{p3:,.0f} · bitiş {p4} · EDGE: {p5}', p0=_mod_snapshot['mode'], p1=_gercek_emir_sayisi, p2=_mod_snapshot['remaining_orders'], p3=_mod_snapshot['remaining_try'], p4=_mod_snapshot['expires_at'], p5='GO' if _mod_snapshot['edge_go'] else 'NO-GO'),
        icon=":material/warning:")
st.caption(i18n.m("Maker/spread gözlemi: ") + str(maker_spread.summary().get("records", 0)) +
           i18n.m(" tur kaydı. Sistem boş durmuyor; strateji kanıtı **NO-GO**."))

st.subheader(i18n.m('6) Webhook ve gece taraması'), divider="gray")
try:
    import socket as _socket

    from ui import nightly_hyperopt as _nh
    from ui import telegram_control as _tgc
    from ui import webhook_receiver as _whr

    _wh_state = _json(ROOT / "users" / "webhook_state.json")
    _sock = _socket.socket()
    _sock.settimeout(1.0)
    _wh_canli = _sock.connect_ex(("127.0.0.1", 8787)) == 0
    _sock.close()
    _ho = _nh.last_report()
    _ho_best = _ho.get("best") or {}
    _w1, _w2, _w3, _w4 = st.columns(4)
    _w1.metric(i18n.m("Webhook dinliyor"), i18n.m("EVET ✅") if _wh_canli else i18n.m("HAYIR ❌"),
               help=i18n.m("127.0.0.1:8787 — TradingView sinyalleri buraya düşer (kayıt, emir yok)."))
    _w2.metric(i18n.m("Kabul edilen sinyal"), int(_wh_state.get("accepted") or 0),
               help=f"Reddedilen (yanlış sır): {int(_wh_state.get('rejected') or 0)}")
    _w3.metric(i18n.m("Son webhook sinyali"), str(_wh_state.get("last_at") or "—"))
    _w4.metric(i18n.m("Gece taraması en iyisi"),
               f"{_ho_best.get('ad') or '—'} · %{float(_ho_best.get('net_pct') or 0):.2f}",
               help=i18n.m("03:00 taraması önerisi; config'e uygulanmadı. NO-GO."))
    st.caption(i18n.m("Webhook sinyali **emir göndermez**; tarama önerisi **uygulanmaz** — "
               "ikisi de merkezi kapıya (NO-GO) bağlıdır. Telegram kontrolü: ") +
               (i18n.m("yapılandırılmış (yalnızca izinli sohbet: /bakiye /durum /durdur)")
                if _tgc.configured() else i18n.m("kapalı (token/izin listesi yok)")) + ".")
except Exception:
    st.caption(i18n.m('Webhook/gece taraması durumu okunamadı.'))

# Tanılama paketi (Kuyruk 8/1) — sırlar maskelenir, diske yazılmaz.
from ui import tanilama as _tan  # noqa: E402

st.subheader(i18n.m("Tanılama paketi"))
st.caption(i18n.m("Sırlar maskelenir; yalnız özet, durum istatistiği ve son log satırları. Paket diske yazılmaz."))
try:
    _tan_metin = _tan.paket_olustur()
    st.download_button(i18n.m("Tanılama paketi indir"), _tan_metin,
                       file_name=f"hsc_tanilama_{time.strftime('%Y%m%d_%H%M')}.md",
                       mime="text/markdown", key="tanilama_indir")
except Exception as _tan_exc:
    st.error(i18n.m("Tanılama paketi üretilemedi: {p0}", p0=type(_tan_exc).__name__))

# A.1 — Ortam ön kontrolü kartı (Python sürümü, disk oranı, saat sapması).
from ui import ortam_kontrolu as _okart  # noqa: E402

st.subheader(i18n.m("Ortam ön kontrolü"))
try:
    _ok = _okart.kontrol()
    _om = {k["ad"]: k for k in _ok["kartlar"]}
    _oc1, _oc2, _oc3 = st.columns(3)
    _py = _om.get("python", {})
    _dk = _om.get("disk", {})
    _st = _om.get("saat", {})
    _oc1.metric(i18n.m("Python sürümü"), _py.get("deger") or i18n.m("ölçülemedi"),
                delta=None if _py.get("ok") else i18n.m("desteklenmiyor"),
                delta_color="off" if _py.get("ok") else "inverse")
    _oc2.metric(i18n.m("Boş disk oranı"),
                i18n.m("ölçülemedi") if _dk.get("deger") is None else f"%{float(_dk['deger']) * 100:.1f}")
    _oc3.metric(i18n.m("Saat sapması"),
                i18n.m("ölçülemedi") if _st.get("deger") is None else f"{float(_st['deger']):.1f} sn")
    for _k in _ok["kartlar"]:
        if not _k.get("ok"):
            st.warning(_k.get("mesaj") or i18n.m("ölçülemedi"),
                       icon=":material/warning:")
except Exception as _ok_exc:
    st.warning(i18n.m("Ortam kontrolü ölçülemedi: {p0}", p0=type(_ok_exc).__name__))


# A.7 — Sistem sağlık metrikleri kartı (son tur, son 100 ort/en uzun, 24 saat).
from ui import saglik_metrikleri as _sm  # noqa: E402

st.subheader(i18n.m("Sistem sağlık metrikleri"))
try:
    _smr = _sm.canli()
    _sc1, _sc2, _sc3, _sc4 = st.columns(4)
    _sc1.metric(i18n.m("Son tur süresi"),
                i18n.m("ölçülemedi") if _smr["son_tur_suresi"] is None else f"{_smr['son_tur_suresi']:.2f} sn")
    _sc2.metric(i18n.m("Son 100 tur ort."),
                i18n.m("ölçülemedi") if _smr["son_100_ort"] is None else f"{_smr['son_100_ort']:.2f} sn")
    _sc3.metric(i18n.m("Son 100 tur en uzun"),
                i18n.m("ölçülemedi") if _smr["son_100_en_uzun"] is None else f"{_smr['son_100_en_uzun']:.2f} sn")
    _sc4.metric(i18n.m("Son 24 saat tur"), int(_smr["son_24_saat_tur"]))
    if _smr.get("son_tur_no") is not None:
        st.caption(i18n.m("Son koruma turu: {p0}", p0=_smr["son_tur_no"]))
except Exception as _sm_exc:
    st.warning(i18n.m("Sağlık metrikleri ölçülemedi: {p0}", p0=type(_sm_exc).__name__))


# B.1 — Güvenlik öz denetimi kartı (salt okunur, sır değeri yazılmaz).
from ui import guvenlik_denetimi as _gden  # noqa: E402

st.subheader(i18n.m("Güvenlik durumu"))
try:
    _g = _gden.denetle()
    _gc1, _gc2, _gc3 = st.columns(3)
    _gc1.metric(i18n.m("Genel durum"), i18n.m("GEÇTİ") if _g["ok"] else i18n.m("KRİTİK BULGU"))
    _gc2.metric(i18n.m("Kritik bulgu"), int(_g["kritik_sayisi"]))
    _gc3.metric(i18n.m("Sır taraması"), f"{len(_g['sir_bulgulari'])} " + i18n.m("bulgu"))
    for _b in _g["bulgular"]:
        if _b["durum"] != "ok":
            st.caption(f"{_b['ad']}: {_b['durum']} — {_b['mesaj']}")
except Exception as _g_exc:
    st.warning(i18n.m("Güvenlik denetimi ölçülemedi: {p0}", p0=type(_g_exc).__name__))


# B.2 — Ağ durumu kartı: dinlenen portlar/adresler, 0.0.0.0 uyarısı, ölçülemedi.
from ui import ag_durumu as _agd  # noqa: E402

st.subheader(i18n.m("Ağ durumu"))
try:
    _ag = _agd.dinlenenler()
    if _ag.get("olculemedi"):
        st.warning(_ag.get("mesaj") or i18n.m("ölçülemedi"), icon=":material/warning:")
    else:
        _ac1, _ac2 = st.columns(2)
        _ac1.metric(i18n.m("Dinlenen soket"), len(_ag["dinlenenler"]))
        _ac2.metric(i18n.m("Tüm arayüzlere açık"), len(_ag["acik_adresler"]))
        if _ag.get("uyari"):
            st.warning(_ag["uyari"], icon=":material/warning:")
        if _ag["dinlenenler"]:
            st.dataframe(_ag["dinlenenler"], use_container_width=True, hide_index=True)
        else:
            st.caption(i18n.m("Dinlenen soket yok."))
except Exception as _ag_exc:
    st.warning(i18n.m("Ağ durumu ölçülemedi: {p0}", p0=type(_ag_exc).__name__))


# B.3 — Otomatik başlatma denetimi kartı (salt okunur; sistem değiştirilmez).
from ui import otomatik_baslatma as _obd  # noqa: E402

st.subheader(i18n.m("Otomatik başlatma denetimi"))
try:
    _ob = _obd.denetle()
    st.dataframe(_ob["kayitlar"], use_container_width=True, hide_index=True)
    st.caption(i18n.m("Açık kayıt: {p0} · ölçülemeyen: {p1} · sistem değiştirilmedi",
                      p0=_ob["acik_sayisi"], p1=_ob["olculemeyen_sayisi"]))
    if _ob.get("uyari"):
        st.warning(_ob["uyari"], icon=":material/warning:")
except Exception as _ob_exc:
    st.warning(i18n.m("Otomatik başlatma ölçülemedi: {p0}", p0=type(_ob_exc).__name__))


# B.4 — Sembol kuralları tablosu (min adet, adet/fiyat adımı, yuvarlama/ret).
from ui import emir_kurallari as _ekr  # noqa: E402

st.subheader(i18n.m("Sembol kuralları"))
st.dataframe(_ekr.kural_tablosu(), use_container_width=True, hide_index=True)


# B.5 — Kağıt emir yönetimi kartı (açık emirler, kısmi dolum, onaylı iptal).
from ui import kagit_emir as _ke_card  # noqa: E402

st.subheader(i18n.m("Kağıt emirler"))
try:
    _ke_o = _ke_card.ozet()
    _kc1, _kc2, _kc3, _kc4 = st.columns(4)
    _kc1.metric(i18n.m("Açık emir"), _ke_o["acik"])
    _kc2.metric(i18n.m("Dolan"), _ke_o["doldu"])
    _kc3.metric(i18n.m("İptal"), _ke_o["iptal"])
    _kc4.metric(i18n.m("Toplam"), _ke_o["toplam"])
    _ke_acik = _ke_card.acik_emirler()
    if _ke_acik:
        st.dataframe(_ke_acik, use_container_width=True, hide_index=True)
    else:
        st.caption(i18n.m("Açık kağıt emir yok."))
except Exception as _ke_exc:
    st.warning(i18n.m("Kağıt emirler okunamadı: {p0}", p0=type(_ke_exc).__name__))


# 1.2 — Sürüm bilgisi kartı (sır/ortam dökümü yok).
from ui import surum_bilgisi as _svb  # noqa: E402

st.subheader(i18n.m("Sürüm bilgisi"))
try:
    _sv = _svb.bilgi()
    _vc1, _vc2, _vc3 = st.columns(3)
    _vc1.metric(i18n.m("Uygulama sürümü"), _sv["uygulama_surumu"])
    _vc2.metric(i18n.m("Git commit"), _sv["git_commit"])
    _vc3.metric(i18n.m("EXE tarihi"), _sv["exe_build_tarihi"])
    _vc4, _vc5, _vc6 = st.columns(3)
    _vc4.metric(i18n.m("Python"), _sv["python_surumu"])
    _vc5.metric(i18n.m("Çalışma süresi (sn)"), _sv["calisma_suresi_sn"])
    _vc6.metric(i18n.m("Çalışma klasörü"), _sv["calisma_klasoru"])
except Exception as _sv_exc:
    st.warning(i18n.m("Sürüm bilgisi okunamadı: {p0}", p0=type(_sv_exc).__name__))


# 1.5 — Aylık performans özeti + Markdown indir.
from ui import aylik_ozet as _ao  # noqa: E402

st.subheader(i18n.m("Aylık özet"))
try:
    _aoz = _ao.ozet()
    if _aoz["veri_yok"]:
        st.info(i18n.m("Son 30 günde kapanan işlem yok — veri yok."))
    else:
        _ac1, _ac2, _ac3, _ac4 = st.columns(4)
        _ac1.metric(i18n.m("Kapanan işlem"), _aoz["islem"])
        _ac2.metric(i18n.m("Net puan"), _aoz["net_puan"])
        _ac3.metric(i18n.m("Kazanma oranı"), f"%{_aoz['kazanma_orani'] * 100:.1f}")
        _ac4.metric(i18n.m("Ortalama puan"), _aoz["ortalama_puan"])
    st.download_button(i18n.m("Aylık özeti Markdown indir"), _ao.markdown(_aoz),
                       file_name="hsc_aylik_ozet.md", mime="text/markdown", key="aylik_ozet_md")
except Exception as _ao_exc:
    st.warning(i18n.m("Aylık özet okunamadı: {p0}", p0=type(_ao_exc).__name__))


# 3.1 — Güvenli yeniden başlatma izleme modu göstergesi.
from ui import izleme_modu as _im  # noqa: E402

st.subheader(i18n.m("İzleme modu"))
st.caption(_im.panel_metni(_im.durum()))
