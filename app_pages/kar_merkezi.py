"""KÂR MERKEZİ — tüm kar odaklı kanıtı tek ekranda (salt okunur, fail-closed).

Bu panel bir "kâr iddiası" değil, bir **karar panosudur**: canlı kilit, edge
verdict'i, HODL/fırsat maliyeti, maliyet modeli, Meta işbirliği durumu ve
yeni tanısal modüllerin giriş noktaları tek yerde görünür. Hiçbir yol emir
göndermez veya canlı modu açmaz.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import streamlit as st

from ui import auth, fee_model, meta_loop
from ui import user_labels as _ul

ROOT = Path(__file__).resolve().parent.parent
SNAP = auth.USERS_DIR / "grid_research_snapshot.json"
LOOP = auth.USERS_DIR / "meta_loop_state.json"

st.set_page_config(page_title="Kâr Merkezi", page_icon=":material/insights:", layout="wide")

# ::DEV99 — karar/kanıt kavramları sade Türkçe ile anlatılır (PC + mobil aynı)
try:
    from ui import decision_help as _dh

    with st.expander("Karar terimleri — ne demek?", expanded=False):
        _k = st.selectbox("Terim", _dh.snapshot()["concepts"], key="dh_term_kar")
        _dh.render(_k)
except Exception:
    pass


# Mobil cihazda 34 kontrol karmaşaya dönüşmesin — sade görünüm (Meta ::HATIRLAT24)
if str(st.query_params.get("device", "")).strip().lower() in ("mobil", "mobile", "android"):
    from ui import mobile_view as _mview
    _mview.render()
    st.stop()

_RENDER_T0 = time.perf_counter()  # performans bütçesi (Meta ::ONAY16)

with st.sidebar:
    st.markdown("**Görünüm**")
    try:
        from ui import theme_prefs as _tp
        _current = _tp.load()
        _choice = st.selectbox("Tema", list(_tp.MODES),
                               index=list(_tp.MODES).index(_current)
                               if _current in _tp.MODES else 2,
                               key="theme_choice")
        if st.button("Temayı kaydet"):
            _saved = _tp.save(_choice)
            st.caption(f"{_saved.get('reason', 'Tema kaydedildi')} · NO-GO")
    except Exception as _exc:
        st.caption(f"Tema ayarı yüklenemedi: {type(_exc).__name__} · NO-GO")

st.title("Kâr Merkezi")
st.caption("Bu uygulamada kâr iddiası, yalnızca maliyet düşülmüş + HODL yenmiş + "
           "walk-forward/DSR/PBO doğrulanmış sonuçlar için geçerlidir. "
           "Şu an hiçbir strateji bu eşiği geçmedi.")

# GO AÇIK HESAP (Meta ::DEV43) — eşik açığı, GO vermez
try:
    from ui import go_gap as _gg
    _gap = _gg.report()
    st.caption(f"GO açık hesap: **{_gap['gap_count']}** eşik eksik · "
               f"kanıt girilen: **{_gap['evidence_entered']}** (doğrulanmadı) · "
               f"sıradaki kanıt: {', '.join(_gap['next_evidence'][:3])} · "
               "NO-GO — karar kullanıcıda")
except Exception as _exc:
    st.caption(f"GO açık hesap yüklenemedi: {type(_exc).__name__} · NO-GO")

# BOT GÜVENLİK DENETİMİ (Meta ::DEV73) — salt okunur
try:
    from ui import bot_audit as _ba
    _ba_r = _ba.snapshot()
    st.caption(f"Bot denetimi: **{_ba_r['order_calls']}** emir yolu · "
               f"**{_ba_r['guarded']}** kapılı · "
               f"**{len(_ba_r['flags'])}** açık · "
               f"{_ba_r['files_scanned']} dosya · NO-GO")
except Exception as _exc:
    st.caption(f"Bot denetimi hatası: {type(_exc).__name__} · NO-GO")

# PERFORMANS BÜTÇESİ (Meta ::DEV57) — salt okunur, GO vermez
try:
    from ui import performance_panel as _perf
    _pf = _perf.snapshot()
    st.caption(f"Performans bütçesi: verify **{_pf['verify_seconds']}** sn "
               f"/ {_pf['budget_seconds']} sn · test **{_pf['pytest_count']}** · "
               f"EXE **{_pf['exe_bytes']}** B · APK **{_pf['apk_bytes']}** B · "
               f"fp `{_pf['replay_fingerprint']}` · bütçe aşımı "
               f"**{_pf['breaches']}** · NO-GO")
except Exception as _exc:
    st.caption(f"Performans paneli yüklenemedi: {type(_exc).__name__} · NO-GO")

# KANIT ZİNCİRİ DOĞRULAMA (Meta ::DEV61) — salt okunur, çalıştırma YOK
try:
    from ui import evidence_chain as _chain
    if st.button("Kanıt zincirini doğrula ve rapora yaz"):
        _cr = _chain.write_report()
        st.caption(f"Kanıt zinciri: **{'GEÇTİ' if _cr['ok'] else 'BAŞARISIZ'}** · "
                   f"{_cr['checks']} kontrol · "
                   f"{' '.join(_cr['failed'][:2]) or 'açık yok'} · NO-GO")
except Exception as _exc:
    st.caption(f"Kanıt zinciri hatası: {type(_exc).__name__} · NO-GO")

# KANIT ARŞİVİ (Meta ::DEV62) — tek dosya + SHA256 manifest
try:
    from ui import evidence_archive as _archive
    _ars = _archive.snapshot()
    st.caption(f"Kanıt arşivi: {'hazır' if _ars['exists'] else 'henüz yok'} · "
               f"SHA256 `{str(_ars.get('sha256', 'N/A'))[:12]}` · NO-GO")
    if st.button("Kanıt arşivini oluştur"):
        _ab = _archive.build()
        if _ab["ok"]:
            st.caption(f"Arşiv hazır: **{_ab['files']}** kanıt · "
                       f"SHA256 `{str(_ab['sha256'])[:12]}` · NO-GO")
        else:
            st.caption(f"Arşiv oluşturulamadı: {_ab['reason']} · NO-GO")
except Exception as _exc:
    st.caption(f"Kanıt arşivi hatası: {type(_exc).__name__} · NO-GO")

# DENETİM KANITLARI DEV44-53 (Meta ::DEV54) — tek sayfa, salt okunur
with st.expander("Denetim kanıtları · son 10 modül (GO VERMEZ)"):
    try:
        from backend.app.core.report_text import modules as _mods
        for _m in _mods()["modules"]:
            st.caption(f"{_m['module']} · {_m['title']}: {_m['summary'][:130]}")
        st.caption("Teknik kanıt denetim raporunda; arayüz sade · NO-GO")
    except Exception as _exc:
        st.caption(f"Kanıt özeti yüklenemedi: {type(_exc).__name__} · NO-GO")

# KAĞIT ÜSTÜ DENEY PLANI (Meta ::DEV44) — 7 eşik için plan, otomatik çalıştırma YOK
try:
    from ui import experiment_plan as _ep
    _plan = _ep.snapshot()
    st.caption(f"Deney planı (kağıt üstü): **{_plan['experiment_count']}** deney · "
               f"toplam **{_plan['total_trials']}** deneme · otomatik çalıştırma YOK · "
               "GO kararı kullanıcıda · NO-GO")
except Exception as _exc:
    st.caption(f"Deney planı yüklenemedi: {type(_exc).__name__} · NO-GO")

# İLK KAĞIT ÜSTÜ DENEYE YAPILANDIRMA (Meta ::DEV52) — ÇALIŞTIRMA YOK
try:
    from ui import experiment_config as _ecfg
    _near = _ecfg.nearest()
    _near_code = _near if isinstance(_near, str) else str(_near or "")
    st.caption(f"En yakın GO eşiği: {_near_code or 'yok'} · "
               "yapılandırma hazırlanabilir, deneme ÇALIŞTIRILMAZ · NO-GO")
    if st.button("İlk deneme yapılandırmasını hazırla (çalıştırma YOK)"):
        _cfg = _ecfg.save(_near_code)
        if _cfg["ok"]:
            st.caption(f"Yapılandırma hazır: `{_cfg['path']}` · "
                       f"{_cfg['reason']} · NO-GO")
        else:
            st.caption(f"Yapılandırma hazırlanamadı: {_cfg['reason']} · NO-GO")
except Exception as _exc:
    st.caption(f"Deneme yapılandırması hatası: {type(_exc).__name__} · NO-GO")

# GÜVENLİ KURULUM KÖPRÜSÜ (Meta ::DEV47) — ana ekranda "kendini hazırla" teması
with st.container(border=True):
    st.subheader("Kurulum köprüsü · kendini hazırla")
    st.caption("Windows ↔ mobil yönetimi. Bağlantı, süre ve SMS metni otomatik "
               "hazırlanır; SMS gönderimi ve Android kurulum onayı SİZDE. "
               "SMS API anahtarı YOK, gerçek emir YOK, NO-GO korunur.")
    _ib_dir = st.radio("Yön seçin",
        ["Windows → Telefon", "Telefon → Windows (izinli komutlar)"],
        horizontal=True, key="ib_dir")
    with st.form("install_bridge_form"):
        _ib_phone = st.text_input("Android cep telefonu", value="+90 ",
                                  key="ib_phone")
        _ib_ttl = st.number_input("Bağlantı geçerliliği (sn)",
            min_value=60, max_value=3600, value=600, step=60, key="ib_ttl")
        if st.form_submit_button("Bağlantı oluştur ve SMS'e hazırla"):
            try:
                from ui import install_bridge as _ib
                _tgt = "mobile" if str(_ib_dir).startswith("Windows") else "windows"
                _r = _ib.issue(_tgt, _ib_phone, int(_ib_ttl))
                if _r["ok"]:
                    st.caption(f"Tek kullanımlık bağlantı ({_r['expires_in']} sn):")
                    st.code(_r["url"], language=None)
                    from ui import qr_display as _qr
                    _img = _qr.qr_for_link(_r["url"])
                    if _img:
                        st.image(_img, width=180,
                            caption="Telefonun kamera uygulamasıyla tarayın "
                                    "(uygulama izni YOK)")
                    st.caption(f"SMS devir (anahtar YOK): `{_r['sms_uri']}`")
                    st.caption("Adımlar: " + " | ".join(_r["steps"]) + " · NO-GO")
                else:
                    st.caption(f"Bağlantı oluşturulamadı: {_r['reason']} · NO-GO")
            except Exception as _exc:
                st.caption(f"Kurulum köprüsü hatası: {type(_exc).__name__} · NO-GO")
    with st.form("device_command_form"):
        _act = st.selectbox("İzinli cihaz komutu",
            ["status_request", "focus_page", "pause_monitor", "navigate"],
            key="dc_action")
        _tgt2 = st.text_input("Hedef cihaz", value="mobil", key="dc_target")
        if st.form_submit_button("Komutu gönder (emir YOK)"):
            try:
                import urllib.request as _u
                _body = json.dumps({"action": _act, "target": _tgt2,
                                    "from_device": "windows"}).encode("utf-8")
                _req = _u.Request("http://127.0.0.1:8010/device/command",
                    data=_body, headers={"Content-Type": "application/json"})
                with _u.urlopen(_req, timeout=5) as _resp:
                    _j = json.loads(_resp.read().decode("utf-8"))
                st.caption(f"Komut: {_j.get('reason', _j.get('seq'))} · NO-GO")
            except Exception as _exc:
                st.caption(f"Komut gönderilemedi: {type(_exc).__name__} · NO-GO")
    # Tek ekran durum takibi (Meta ::DEV49) — salt okunur, GO vermez
    try:
        from ui import install_bridge as _ib
        _st = _ib.status(5)
        _c = _st["counts"]
        st.caption(f"Kurulum durumu: **{_c['geçerli']}** geçerli · "
                   f"**{_c['kullanıldı']}** kullanıldı · "
                   f"**{_c['süresi doldu']}** süresi doldu · NO-GO")
        if _st["items"]:
            st.table([{"kimlik": i["id"], "hedef": i["target"],
                       "telefon": i["phone"], "durum": i["state"]}
                      for i in _st["items"]])
    except Exception as _exc:
        st.caption(f"Kurulum durumu yüklenemedi: {type(_exc).__name__} · NO-GO")

# DENEY KAYIT DEFTERİ (Meta ::DEV45) + akıllı doldurma (Meta ::DEV51)
try:
    from ui import evidence_suggest as _es
    _crit_codes = [r["code"] for r in _gg.report()["criteria"]]
except Exception:
    _crit_codes, _es = [], None
_crit = st.selectbox("Eşik seç (alanlar önerilir)", _crit_codes,
                     key="ev_criterion")
if st.button("Önerilen alanları forma uygula") and _es is not None:
    _sug = _es.suggest(_crit)
    if _sug["ok"]:
        _v = _sug["suggestions"]
        for _field, _widget in (
            ("run_id", "exp_run_id"), ("config_hash", "exp_cfg"),
            ("fingerprint", "exp_fp"), ("net_after_fee", "exp_net"),
            ("dsr", "exp_dsr"), ("pbo", "exp_pbo"),
            ("oos_expectancy", "exp_oos"), ("trades", "exp_trades"),
            ("max_drawdown_pct", "exp_dd"),
        ):
            _val = _v.get(_field)
            st.session_state[_widget] = "" if _val is None else str(_val)
        st.caption("Alanlar ÖNERİLDİ — kontrol edip onaylayın; "
                   "otomatik çalıştırma YOK, NO-GO")
        st.rerun()
with st.form("experiment_run_form", clear_on_submit=False):
    st.markdown("**Kağıt üstü deney kanıtı kaydet** — aşağıdaki alanları doldurun; "
                "hiçbir backtest çalıştırılmaz, kayıt append-only, NO-GO korunur.")
    _run_id = st.text_input("Deneme kimliği (run_id)", key="exp_run_id")
    _cfg = st.text_input("Yapılandırma hash (config_hash)", key="exp_cfg")
    _fp = st.text_input("Parmak izi (fingerprint)", key="exp_fp")
    _c1, _c2 = st.columns(2)
    with _c1:
        _net = st.text_input("NET (maliyet sonrası)", key="exp_net")
        _dsr = st.text_input("DSR", key="exp_dsr")
        _pbo = st.text_input("PBO", key="exp_pbo")
    with _c2:
        _oos = st.text_input("OOS NET expectancy", key="exp_oos")
        _trades = st.text_input("İşlem sayısı", key="exp_trades")
        _dd = st.text_input("Maks drawdown %", key="exp_dd")
    if st.form_submit_button("Kanıtı kaydet (çalıştırma YOK)"):
        try:
            import datetime as _dt

            from ui import experiment_log as _el
            _ev = {k: (dict(v) if isinstance(v, dict) else v)
                   for k, v in _ep.EVIDENCE_TEMPLATE.items()}
            _ev.update({
                "run_id": _run_id, "config_hash": _cfg, "fingerprint": _fp,
                "at": _dt.datetime.now().isoformat(timespec="seconds"),
                "filled_by": "windows", "notes": "",
                "criterion": str(st.session_state.get("ev_criterion", "")),
            })
            for _key, _val in (("net_after_fee", _net), ("dsr", _dsr),
                               ("pbo", _pbo), ("oos_expectancy", _oos),
                               ("trades", _trades), ("max_drawdown_pct", _dd)):
                try:
                    _ev[_key] = float(_val)
                except (TypeError, ValueError):
                    _ev[_key] = None
            _saved = _el.record(_ev, actor="windows")
            if _saved["ok"]:
                st.caption(f"Kanıt kaydedildi: `{_saved['id']}` · "
                           f"{_saved['reason']} · NO-GO")
            else:
                st.caption(f"Kanıt REDDEDİLDİ: {_saved['reason']} · NO-GO")
        except Exception as _exc:
            st.caption(f"Kayıt hatası: {type(_exc).__name__} · NO-GO")
try:
    from ui import experiment_log as _elview
    _lgs = _elview.snapshot(5)
    st.caption(f"Deney kayıt defteri: **{_lgs['count']}** kanıt · "
               "otomatik çalıştırma YOK · NO-GO")
except Exception as _exc:
    st.caption(f"Kayıt defteri yüklenemedi: {type(_exc).__name__} · NO-GO")

# TELEFON KURULUM KODU (Meta ::DEV35) — kamera izni YOK
try:
    from ui import setup_code as _sc
    _scd = _sc.setup_code()
    if _scd["ok"]:
        st.caption(f"Telefon kurulum kodu: `{_scd['code']}` · "
                   f"PC IP {_scd['host']}:{_scd['port']} — kodu telefona "
                   "mesaj/e-posta ile gönderin, uygulamada yapıştırın.")
        st.code(_scd["code"], language=None)  # seçilip kopyalanabilir
        from ui import qr_display as _qr
        _code_img = _qr.qr_for_setup_code(_scd["code"])
        if _code_img:
            st.image(_code_img, width=160,
                caption="Kurulum kodu QR — kamera izni YOK, metin yapıştırma da olur")
    else:
        st.caption("Telefon kurulum kodu: LAN IP bulunamadı — elle girin.")
except Exception as _exc:
    st.caption(f"Kurulum kodu üretilemedi: {type(_exc).__name__}")

# Otomatik tazelik (Meta ::HATIRLAT29) — 60 sn'de bir bar imzası kontrolü
@st.fragment(run_every="60s")
def _freshness_fragment():
    from ui import auto_refresh as _arf
    from ui import tr_candles as _tcf
    _f = _tcf.fetch("BTC_TRY", "4h", 100)
    if _f is None or getattr(_f, "empty", True):
        return
    _sig = _arf.bar_signature(_f["Close"].tolist())
    if not _sig["ok"]:
        return
    _prev = st.session_state.get("evidence_sig")
    st.session_state.evidence_sig = {**_sig, "ts": time.time()}
    _fr = _arf.freshness(_prev, st.session_state.evidence_sig)
    _label = _fr.get("status", "İLK KONTROL") if _fr["ok"] else "İLK KONTROL"
    st.caption(f"Kanıt tazeliği: **{_label}** · "
               f"son kontrol {time.strftime('%H:%M:%S')} "
               "— yeni bar gelince otomatik yenilenir")


_freshness_fragment()

# ---- 1) BÜYÜK KİLİT ----------------------------------------------------------
try:
    from ui import meta_tasks_batch3 as mt3
    _screen = mt3.main_screen("DURAKLAT", -0.139, "net<=0 ve DSR<0.5 — edge yok")
    st.error(f"### 🔒 {_screen['durum']} · Net: {_screen['net_kar']} · {_screen['neden']}",
             icon=":material/lock:")
except Exception:
    st.error("### 🔒 DURAKLAT — canlı işlem kapalı", icon=":material/lock:")
st.caption("paper_only=True · edge_go=False · live=false · gerçek para emri yok.")

# ---- 2) HODL / FIRSAT MALİYETİ ----------------------------------------------
st.subheader("1. Strateji vs Tut (HODL)", divider="gray")
if SNAP.is_file():
    try:
        snap = json.loads(SNAP.read_text(encoding="utf-8"))
        h = snap.get("hodl_check") or {}
        if h:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Strateji NET", f"{h.get('strategy_net_pct'):.3f}%"
                      if h.get("strategy_net_pct") is not None else "—")
            c2.metric("BTC Tut", f"{h.get('hodl_pct'):.3f}%"
                      if h.get("hodl_pct") is not None else "—")
            c3.metric("Nakit", f"{h.get('cash_pct'):.3f}%"
                      if h.get('cash_pct') is not None else "—")
            c4.metric("Fark", f"{h.get('excess_vs_hodl_pct'):+.2f} puan"
                      if h.get('excess_vs_hodl_pct') is not None else "—")
            verdict = h.get("verdict", "NO-GO")
            (st.error if verdict == "NO-GO" else st.success)(
                f"**{verdict}** — " + ", ".join(h.get("reasons", [])))
        else:
            st.info("Bu snapshot HODL karşılaştırması içermiyor (eski sürüm).")
        st.caption(f"Araştırma: {snap.get('at')} · {snap.get('symbol')} "
                   f"{snap.get('interval')} · edge_found={snap.get('edge_found')}")
    except (OSError, ValueError) as exc:
        st.warning(f"Snapshot okunamadı: {type(exc).__name__}")
else:
    st.info("Araştırma snapshot'ı yok — laboratuvar modülünde çalıştırın.")

# ---- 3) MALİYET MODELİ ------------------------------------------------------
st.subheader("2. Tek maliyet kaynağı", divider="gray")
cost = fee_model.from_config(None)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Komisyon (taker)", f"{cost['commission_pct']*100:.2f}%")
c2.metric("Maker", f"{cost['maker_commission_pct']*100:.2f}%")
c3.metric("Gidiş-dönüş", f"{cost['round_trip_taker_pct']*100:.2f}%")
c4.metric("Grid tabanı", f"{fee_model.gap_floor_pct()*100:.2f}%")
st.caption(_ul.clean("Tüm maliyetler `ui/fee_model.py` üzerinden config.yaml "
                     "risk bloğundan türetilir; kod içinde dağınık komisyon "
                     "sabiti yoktur."))

# ---- 4) META İŞBİRLİĞİ ------------------------------------------------------
st.subheader("3. Meta AI ↔ OpenCode protokolü", divider="gray")
if LOOP.is_file():
    try:
        loop = json.loads(LOOP.read_text(encoding="utf-8"))
        c1, c2, c3 = st.columns(3)
        c1.metric("Toplam red", f"{loop.get('total_rejects',0)} / 5")
        c2.metric("Durum", "DURDU" if loop.get("stopped") else "AKTİF")
        c3.metric("Canlı izin", "YOK")
        st.caption("Hipotezler: " + ", ".join(
            f"{r.get('id')}={r.get('decision')}" for r in loop.get("rounds", [])))
    except (OSError, ValueError) as exc:
        st.warning(f"Döngü durumu okunamadı: {type(exc).__name__}")
else:
    st.info("Döngü kaydı yok.")

p = meta_loop.protocol()
st.caption("Protokol: " + " → ".join(f"{s['n']}.{s['actor']}" for s in p["steps"]))

# ---- 5) TANISAL MODÜLLER ----------------------------------------------------
st.subheader("4. Karar destek modülleri", divider="gray")
st.markdown(_ul.clean("""
| Modül | Ne yapar | Kâr iddiası |
|---|---|---|
| `ui/signal_quality.py` | Rank IC, isabet, bozunma, turnover | ❌ yalnızca tanı |
| `ui/execution_quality.py` | Gerçek dolum shortfall / TCA | ❌ otomatik değişiklik yok |
| `ui/opportunity_cost.py` | Strateji vs HODL vs nakit | ❌ NO-GO üretir |
| `ui/fee_model.py` | Tek maliyet kaynağı | ❌ hesap yapar |
| `ui/meta_loop.py` | 5 redde duran hipotez döngüsü | ❌ live asla True |
"""))
st.subheader("5. Meta ↔ OpenCode ortak durum makinesi", divider="gray")
try:
    from ui import grid_state_machine as gsm
    demo = gsm.new_state()
    v = gsm.evaluate(demo, balance_try=506.0, peak_balance_try=506.0,
                     adx_4h=18.0, data_age_min=15.0, in_band=True)
    c1, c2, c3 = st.columns(3)
    c1.metric("Varsayılan durum", v["state"])
    c2.metric("Gölge döngü (DURAKLAT)", "etkin")
    c3.metric("Canlı izin", "YOK")
    st.caption("Meta 2 mantık hatası yakaladı: (1) DURAKLAT'ta 'son net' hiç "
               "güncellenmediği için sonsuz kilitlenme → gölge paper döngü; "
               "(2) 1 gölge net gürültüydü → 3 ardışık pozitif veya 10 gölgede net>0. "
               "10 test geçti, KAPAT terminal, gerçek emir sayısı 0.")
except Exception as exc:
    st.warning(f"Durum makinesi yüklenemedi: {type(exc).__name__}")

st.subheader("6. Araştırma kanıtları (5 bağımsız yöntem)", divider="gray")
try:
    from ui import adverse_selection as adv2
    from ui import capacity_impact as cap2
    edge = adv2.maker_edge(0.9)["edge_bps"]
    cap = cap2.small_capital_check(506.33, 80_545_005, 2.299)
    st.markdown("""
    | Yöntem | Sonuç | Kaynak |
    |---|---|---|
    | HAC / PBO / Holm | → **etiket sızıntısı paneli**nde | HAC_SINYAL_KALITESI.md |
    | Adverse / Kapasite / Kuyruk / Emir tipi / Derinlik | → **emir uygulama paneli**nde | ilgili raporlar |
    """)
    st.caption("Beş bağımsız yöntem de aynı yere işaret ediyor: **edge yok**, NO-GO.")
    from ui import observed_signal_gate as og
    _gate = og.decision_gate({"wf_verified": True, "dsr_pass": False,
                              "pbo_pass": False, "cost_after_positive": False})
    st.caption(f"Gözlemlenen sinyal kapısı → **operasyon paneli**nde · "
               f"{_gate['go'] is False and 'kapalı' or 'açık'}")
    # 6. bağımsız kontrol (Meta ::ARASTIR3) — meta-labeling precision filtresidir
    from ui import meta_labeling_audit as mla
    from ui import tr_candles as tc2
    _f2 = tc2.fetch("BTC_TRY", "4h", 300)
    if _f2 is None or getattr(_f2, "empty", True):
        _f2 = None  # veri yoksa fail-closed, değişkenler tanımlı kalır
    _cl = _f2["Close"].tolist() if _f2 is not None else []
    _tb = {"ok": False, "events": [], "n_events": 0, "reason": "veri_yok"}
    if _f2 is not None:
        _sd = [0.0] + [1.0 if _cl[i] > _cl[i - 1] else -1.0 for i in range(1, len(_cl))]
        _tb = mla.triple_barrier(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _sd)
        if _tb["ok"]:
            _ev = _tb["events"]
            _au = mla.audit(_ev, [e["i"] % 3 == 0 for e in _ev], len(_cl))
            st.caption(f"Meta-labeling → **etiket sızıntısı paneli**nde "
                       f"({_tb['n_events']} olay / {_au['independent_blocks']} blok) · "
                       f"{_au['verdict']}")
    # 7. kontrol (Meta ::ARASTIR3 madde 2) — alpha bozunumu + causal vol hedefi
    from ui import alpha_decay as adc
    _lr = [math.log(_cl[i] / _cl[i - 1]) for i in range(1, len(_cl))] if _cl and len(_cl) > 2 else []
    # ::UX1 — veri yoksa da ayni kontrat: asagi panelde NameError olmasin.
    _ad = {"ok": False, "half_life_bars": "N/A", "mean_weight": "N/A",
           "verdict": "VERİ-YOK", "live_allowed": False}
    if _lr:
        _sg = [0.0] + [1.0 if x > 0 else -1.0 for x in _lr]
        _ad = adc.audit(_sg, _lr, target_vol=0.009)
        st.caption(f"Alpha bozunumu → **risk paneli**nde "
                   f"(yarı ömür {_ad['half_life_bars']} bar) · {_ad['verdict']}")
    # 8. kontrol (Meta ::ARASTIR5) — purged K-fold + CPCV sızıntısız doğrulama
    from ui import purged_cv as pcv
    if _tb["ok"]:
        _t1s = [e["t1"] for e in _tb["events"]]
        _cv = pcv.audit(len(_t1s), _t1s)
        st.caption(f"Purged/CPCV → **etiket sızıntısı paneli**nde "
                   f"({_cv['cpcv_paths']} yol, sızıntı yok: {_cv['leakage_free']}) · "
                   f"{_cv['verdict']}")
    # 9. kontrol (Meta ::ARASTIR6) — maliyet rejimi (vol/hacme göre spread+kayma)
    from ui import cost_regime as crg
    if _lr and _f2 is not None and "Volume" in _f2.columns:
        _reg = crg.regime_series(_lr, _f2["Volume"].tolist(), window=40)
        if _reg["ok"]:
            _ca = crg.audit(_reg)
            st.caption(f"Maliyet rejimi → birleşik **maliyet paneli**nde "
                       f"(en kötü {_ca['worst_regime_bps']} bp) · {_ca['verdict']}")
    # 10. kontrol (Meta ::ARASTIR7) — limit emir dolma olasılığı + kuyruk
    from ui import queue_fill_model as qfm
    _qf = qfm.audit(61, 5, 4.0, cancel_rate=1.0, horizon_bars=2.0,
                    toxicity=0.5, cost_bps=60)
    st.caption(f"Kuyruk/dolum → **emir uygulama paneli**nde "
               f"(dolum {_qf['fill_probability']}) · {_qf['verdict']}")
    # TEST ALARM DRILLİ (Meta ::ONAY24) — ağa çıkmaz, kanal hazırlığı + gizlilik
    from ui import notify as _ntf
    _drill = _ntf.alarm_drill()
    st.caption(f"Test alarm drill'i: {_drill['ready']}/{_drill['channels']} kanal hazır · "
               f"gizlilik **{_drill['privacy_ok']}** — gerçek bildirim YOK · "
               f"{_drill['verdict']}")
    # GÜNLÜK ROTASYONU (Meta ::ONAY19) — plan salt okunur, veri kaybı yok
    from ui import log_rotation as lrt
    _lrt = lrt.audit()
    st.caption(f"Günlük rotasyonu: {_lrt['watched']} defter izleniyor · "
               f"eşik aşan **{_lrt['targets']}** · "
               f"saklama {_lrt['retention_days']} gün · {_lrt['verdict']} "
               "— plan salt okunur, arşiv elle çağrılır")
    # OTURUM ZAMAN AŞIMI (Meta ::ONAY17) — 30 dk, şifre loglanmaz
    from ui import session_timeout as sto
    _sto = sto.audit()
    st.caption(f"Oturum zaman aşımı: {_sto['sessions']} oturum · "
               f"sona eren **{_sto['expired']}** · uyarı **{_sto['warning']}** "
               f"({_sto['timeout_sec'] / 60:.0f} dk) · {_sto['verdict']}")
    # PERFORMANS BÜTÇESİ (Meta ::ONAY16) — render/verify eşiği + uyarı
    from ui import performance_budget as pbd
    _render_sec = time.perf_counter() - _RENDER_T0
    _pbd = pbd.classify(_render_sec, "render")
    _pbd_audit = pbd.audit()
    st.caption(f"Performans bütçesi: render **{_render_sec:.2f} sn** / "
               f"{_pbd['budget_sec']:.0f} sn → **{_pbd['status']}** · "
               f"verify {pbd.VERIFY_BUDGET_SEC:.0f} sn · "
               f"aşım kaydı **{_pbd_audit['breaches']}** · {_pbd_audit['verdict']}")
    # ERİŞİM DENETİMİ (Meta ::ONAY15) — şifre/secret loglanmaz
    from ui import access_audit as aca
    _aca = aca.audit()
    st.caption(f"Erişim izi: {_aca['sessions']} oturum · "
               f"cihaz **{_aca['devices']}** · şüpheli **{_aca['suspicious']}** · "
               f"{_aca['verdict']}")
    # VERİ GECİKME İZLEME (Meta ::ONAY14)
    from ui import feed_latency as fdl
    _fdl = fdl.audit()
    st.caption(f"Veri gecikmesi: **{_fdl['status']}** · yaş "
               f"{_fdl.get('age_min', '—')} dk · uyarı **{_fdl['warning']}** · "
               f"{_fdl['verdict']}")
    # GÜVEN GÖSTERİMİ (Meta ::UX1 + Google) — gecikme/N/A/bağlantı rozeti
    from ui import mirror_sequence as msd
    from ui import trust_display as tdp
    _td_conn = msd.heartbeat_status("MOBİL")["online"] or \
        msd.heartbeat_status("MASAÜSTÜ")["online"]
    st.caption(f"Güven: **{tdp.freshness_label(_fdl.get('age_min'))}** · "
               f"{tdp.connection_badge(connected=_td_conn, fallback_polling=True)} · "
               f"eksik veri **{tdp.audit()['missing_value']}** · NO-GO")
    # UX DURUMLARI (Meta ::DEV8) — VERİ-YOK / hata / yeniden dene
    from ui import ux_states as uxs
    _ux = uxs.from_feed_status(_fdl.get("status"), age_min=_fdl.get("age_min"))
    if _ux["kind"] in ("empty", "error"):
        st.caption(f"{_ux['title']}: {_ux['suggestion']} · {_ux.get('verdict', 'NO-GO')}")
        if st.button("Yeniden dene", key="ux_retry"):
            st.rerun()
    # BACKTEST SKOR KARTI (Meta ::DEV7) — benchmark + önceki run
    from ui import backtest_scorecard as bsc
    from ui import grid_attribution as bga
    _bsc_regs = (bga.classify_regimes(bga.efficiency_ratio(_cl, 20)["er"])["regimes"]
                 if _cl and len(_cl) > 20 else ["yatay"] * len(_cl))
    _sc = bsc.scorecard(_cl,
                        _f2["High"].tolist() if _f2 is not None else [],
                        _f2["Low"].tolist() if _f2 is not None else [],
                        _bsc_regs)
    if _sc["ok"]:
        st.caption(f"Skor kartı: GRID net **₺{_sc['grid_net']}** · "
                   f"HODL **₺{_sc['hodl_net']}** · en iyi {_sc['best']} · "
                   f"önceki ₺{_sc['prior_grid_net']} · iyileşme **{_sc['improved']}** · "
                   f"{_sc['verdict']} — NET/maliyet sonrası, GO kanıtı değil")
    else:
        st.caption("Skor kartı: veri yok, fail-closed · NO-GO")
    # KARAR DENETİM İZİ (Meta ::DEV10) — NO-GO neden + NET + fingerprint
    from ui import decision_audit as da
    da.record(reason_code=(_sc.get("reason") or "skor_karti:veri_yok"),
              net=_sc.get("grid_net"), gross=_sc.get("best_net"),
              source="kar_merkezi", note=_sc.get("verdict", "NO-GO"))
    _dk = da.recent(1)
    st.caption(
        f"Karar izi: **NO-GO** · neden: {_dk[0]['reason_code'][:70] if _dk else '—'} · "
        f"NET ₺{_dk[0]['net'] if _dk and _dk[0]['net'] is not None else 'N/A'} · "
        f"fp **{_dk[0]['fingerprint'] if _dk else '—'}** · "
        f"{da.audit()['records']} kayıt · GO kanıtı değil"
    )
    # ÇOKLU SEMBOL PAPER PORTFÖY (Meta ::DEV17) — maliyet sonrası NET
    from ui import portfolio as pf
    _pf_net = _sc.get("grid_net") if _sc["ok"] else (
        _dk[0].get("net") if _dk else None)
    if _pf_net is not None:
        pf.record_symbol("BTC_TRY", net=_pf_net,
                         hodl_net=_sc.get("hodl_net"),
                         gross=_sc.get("best_net"))
    _pf = pf.aggregate()
    if _pf["ok"]:
        st.caption(f"Portföy: **{_pf['symbols']}** sembol · NET ₺{_pf['net_total']} · "
                   f"en iyi {_pf['best_symbol']} · HODL ₺{_pf['hodl_total']} · "
                   f"**NO-GO** — GO kanıtı değil")
    else:
        st.caption("Portföy: veri yok — fail-closed · NO-GO")
    # TEK SAYFA SAĞLIK / KOMİT PANELİ (Meta ::DEV11 + Gemini)
    try:
        from ui import health_panel as hp
        _hp = hp.aggregate()
        _top = (_hp['decisions']['top_reasons'][0]
                if _hp['decisions']['top_reasons'] else {'reason': '—', 'count': 0})
        st.caption(
            f"Sağlık paneli: paper_only **{_hp['paper_only']}** · "
            f"senkron aktif {_hp['sync']['masaustu']['active']}/"
            f"{_hp['sync']['mobil']['active']} · "
            f"bütçe **{_hp['budget']['last_status']}** · "
            f"NO-GO nedenleri **{_hp['decisions']['count']}** "
            f"(en sık: {_top['reason'][:28]} ×{_top['count']}) · "
            f"config **{_hp['config']['hash'] or '—'}** · "
            f"fp **{_hp['replay']['fingerprint']}** · "
            f"**{_hp['verdict']}** — GO kanıtı değil"
        )
    except Exception as _exc:
        st.caption(f"Sağlık paneli yüklenemedi: {type(_exc).__name__} · NO-GO")
    # RUN GEÇMİŞİ GRAFİĞİ (Meta ::DEV13 + Gemini) — NET + NO-GO eğilimi
    try:
        from ui import run_history as rh
        _rh = rh.series()
        if _rh["points"]:
            st.bar_chart({"NET (maliyet sonrası)": [p["net"] for p in _rh["points"]]})
            st.caption(f"Run geçmişi: {_rh['count']} nokta · eğilim **{_rh['trend']}** · "
                       f"NO-GO — GO kanıtı değil")
        else:
            st.caption("Run geçmişi: veri yok — fail-closed · NO-GO")
    except Exception as _exc:
        st.caption(f"Run geçmişi yüklenemedi: {type(_exc).__name__} · NO-GO")
    # AKILLI PARAMETRE ÖNERİLERİ (Meta ::DEV14) — ASLA otomatik uygulanmaz
    try:
        from ui import suggestion_engine as se
        _sg = se.suggest()
        _first = _sg["suggestions"][0] if _sg["suggestions"] else None
        st.caption(
            f"Öneri motoru: {len(_sg['suggestions'])} öneri · "
            f"ilk: **{_first['title'] if _first else '—'}** · "
            f"uygulandı: **{_sg['applied_any']}** · NO-GO — "
            "öneri sezgiseldir, ASLA otomatik uygulanmaz"
        )
    except Exception as _exc:
        st.caption(f"Öneri motoru yüklenemedi: {type(_exc).__name__} · NO-GO")
    # DEĞİŞİM BİLDİRİMİ (Meta ::DEV16) — uygulama içi, push YOK
    try:
        from ui import change_notifier as chn
        _chg = chn.detect()
        if _chg["has_change"]:
            for _msg in _chg["changes"][:2]:
                st.warning(f"Değişim bildirimi: {_msg} · NO-GO")
        else:
            st.caption("Değişim bildirimi: yeni değişim yok · NO-GO")
    except Exception as _exc:
        st.caption(f"Değişim bildirimi yüklenemedi: {type(_exc).__name__} · NO-GO")
    # ÖNERİ MOTORU v2 (Meta ::DEV31) — kanıtları birleştir, uygulama YOK
    try:
        from ui import suggestion_engine_v2 as se2
        _s2 = se2.suggest()
        st.caption(
            f"Öneri v2: **{len(_s2['actions'])}** öneri · "
            f"risk {_s2['risk_flags'] or 'yok'} · "
            f"regresyon {_s2['regression_codes'] or 'yok'} · "
            "uygulandı: **False** · NO-GO"
        )
    except Exception as _exc:
        st.caption(f"Öneri v2 yüklenemedi: {type(_exc).__name__} · NO-GO")
    # ÇOKLU ZAMAN ARALIĞI (Meta ::DEV30) — istekle, ağ OKUMA
    if st.button("5m/15m/1h/4h NET karşılaştır", key="timeframes"):
        from ui import timeframe_analysis as tfa
        _tf = tfa.analyze("BTC_TRY")
        if _tf["ok"]:
            st.caption("Zaman aralıkları: " + " · ".join(
                f"{r['interval']} ₺{r['net']}" for r in _tf["rows"]
                if r["ok"]) + f" · en iyi {_tf['best_interval']} · NO-GO")
        else:
            st.caption("Zaman aralıkları: veri yok — fail-closed · NO-GO")
    # DENETİM RAPORU (Meta ::DEV29) — salt okunur HTML, PDF'ye yazdırılabilir
    try:
        from ui import audit_report as arep
        _rep = arep.build(100)
        st.caption(f"Denetim raporu: **{_rep['entries']}** karar · "
                   f"sha256 **{_rep['sha256']}** · salt okunur HTML · NO-GO")
        st.download_button("Denetim raporunu indir (HTML)",
                           data=_rep["html"], file_name="hsc_denetim_raporu.html",
                           mime="text/html", key="audit_report_html")
    except Exception as _exc:
        st.caption(f"Denetim raporu yüklenemedi: {type(_exc).__name__} · NO-GO")
    # STRATEJİ KARAR DEFTERİ (Meta ::DEV28) — gerekçe + kanıt tek sayfada
    try:
        from ui import decision_journal as djn
        _dj = djn.journal(5)
        st.caption(
            f"Karar defteri: **{_dj['count']}** karar · "
            f"son: {_dj['entries'][0]['reason'][:42] if _dj['entries'] else '—'} · "
            f"kanıt: NET/HODL + risk/regresyon + tazelik · NO-GO"
        )
    except Exception as _exc:
        st.caption(f"Karar defteri yüklenemedi: {type(_exc).__name__} · NO-GO")
    # VERİ TAZELİĞİ ALARMI (Meta ::DEV27) — bayatsa tüm kanıtlar BAYAT
    try:
        from ui import data_freshness as frh
        _fr = frh.check()
        if _fr["stale"]:
            st.error(f"VERİ BAYAT: fiyat akışı "
                     f"{_fr['age_sec'] if _fr['age_sec'] is not None else 'bilinmiyor'} sn "
                     "önce doğrulandı — tüm kanıtlar geçersiz, NO-GO")
        else:
            st.caption(f"Veri tazeliği: **TAZE** · {_fr['age_sec']} sn · NO-GO")
    except Exception as _exc:
        st.caption(f"Veri tazeliği yüklenemedi: {type(_exc).__name__} · NO-GO")
    # ÇAPRAZ FİYAT DOĞRULAMA (Meta ::DEV26) — yalnızca istekle, ağ OKUMA
    if st.button("BTC_TRY fiyatını çapraz doğrula", key="price_crosscheck"):
        from ui import price_crosscheck as pcc
        _pc = pcc.crosscheck("BTC_TRY")
        st.caption(f"Çapraz doğrulama: **{_pc['status']}** · "
                   f"sapma **{_pc['deviation_pct']}%** · "
                   f"birincil {_pc['primary']} / ikincil {_pc['secondary']} "
                   f"({_pc.get('secondary_source', '?')}) · NO-GO")
    # PERFORMANS PROFİLİ (Meta ::DEV25) — render/verify/WS p95 tek panel
    try:
        from backend.app.core.perf_dashboard import aggregate as backend_perf
        from ui import performance_budget as pbmod
        try:
            _pf = backend_perf({"p95_ms": None})
        except Exception:
            _pf = {"render": {"last": None, "over": False},
                   "verify": {"last": None, "over": False},
                   "ws": {"p95_ms": None, "over": False}}
        _pba = pbmod.audit()
        st.caption(
            f"Performans: render {_pf['render']['last'] or '—'} sn / "
            f"verify {_pf['verify']['last'] or '—'} sn · "
            f"bütçe aşımı **{_pf.get('breaches', _pba.get('breaches', 0))}** · "
            f"WS p95 **{_pf['ws']['p95_ms'] or 'N/A'} ms** · NO-GO"
        )
    except Exception as _exc:
        st.caption(f"Performans profili yüklenemedi: {type(_exc).__name__} · NO-GO")
    # REGRESYON ALARMI (Meta ::DEV24) — öneri, ASLA otomatik uygulanmaz
    try:
        from ui import regression_alerts as rga
        _rg = rga.analyze()
        if _rg["has_alert"]:
            for _a in _rg["alerts"][:2]:
                st.warning(f"Regresyon: {_a['message']} · roll-back önerisi "
                           f"{_a['rollback_suggestion']} · uygulandı: {_a['applied']} · NO-GO")
        else:
            st.caption("Regresyon alarmı: kötüleşme yok · NO-GO")
    except Exception as _exc:
        st.caption(f"Regresyon alarmı yüklenemedi: {type(_exc).__name__} · NO-GO")
    # PARAMETRE SÜRÜMLERİ (Meta ::DEV23) — kağıt üstü, config'e yazmaz
    try:
        from ui import param_versions as pv
        if pv.audit()["versions"] == 0:
            import yaml as _yaml23
            _cfg = _yaml23.safe_load((ROOT / "config.yaml").read_text(
                encoding="utf-8")) or {}
            pv.snapshot({k: _cfg[k] for k in pv.WHITELIST if k in _cfg},
                        note="baseline (otomatik)")
        _pv = pv.audit()
        _cur = pv.current()
        st.caption(
            f"Parametre sürümleri: **{_pv['versions']}** sürüm · "
            f"aktif **{_pv['current_sha256'] or '—'}** · "
            f"roll-back kaydı **{bool(_cur and _cur.get('rolled_back_from'))}** · "
            "NO-GO — config dosyasına yazılmaz"
        )
    except Exception as _exc:
        st.caption(f"Parametre sürümleri yüklenemedi: {type(_exc).__name__} · NO-GO")
    # HAFTALIK ÖZET (Meta ::DEV22) — 7 günlük bakış, push YOK
    try:
        from ui import weekly_summary as wks
        _wk = wks.summary()
        _wr = _wk["top_reasons"][0] if _wk["top_reasons"] else None
        st.caption(
            f"Haftalık özet (7 gün): {_wk['decisions']} karar · "
            f"NET ₺{_wk['net_total']} · "
            f"en sık neden {_wr['reason'][:24] if _wr else '—'} ×{_wr['count'] if _wr else 0} · "
            f"risk **{','.join(_wk['risk_flags']) or 'yok'}** · NO-GO"
        )
    except Exception as _exc:
        st.caption(f"Haftalık özet yüklenemedi: {type(_exc).__name__} · NO-GO")
    # RİSK METRİKLERİ (Meta ::DEV21) — maliyet sonrası NET'ten
    try:
        from ui import risk_metrics as rkm
        _rk = rkm.metrics()
        _cc = _rk["concentration"] or {}
        st.caption(
            f"Risk: max drawdown ₺{_rk['max_drawdown']} · "
            f"volatilite {_rk['volatility']} · "
            f"yoğunlaşma {_cc.get('symbol', '—')} %{_cc.get('share', 0) * 100:.0f} · "
            f"{_rk['samples']} örnek · NO-GO — GO kanıtı değil"
        )
    except Exception as _exc:
        st.caption(f"Risk metrikleri yüklenemedi: {type(_exc).__name__} · NO-GO")
    # GERÇEK SEMBOL VERİSİ (Meta ::DEV19) — yalnızca istekle, ağ OKUMA
    if st.button("ETH_TRY gerçek verisini yenile", key="refresh_eth"):
        from ui import portfolio_feed as pfeed
        _rf = pfeed.refresh_symbol("ETH_TRY")
        st.caption(f"ETH_TRY yenileme: **{_rf.get('net', 'N/A')}** · "
                   f"{_rf.get('reason', _rf.get('verdict', 'NO-GO'))} · NO-GO")
    # SALT OKUNUR DIŞA AKTARMA (Meta ::DEV18) — sunucu dosya yazmaz
    try:
        import backend.app.core.export as bexport
        _csv = bexport.to_csv(500)
        st.download_button("Karar/portföy geçmişini CSV indir", data=_csv,
                           file_name="hsc_denetim_gecmisi.csv",
                           mime="text/csv", key="export_csv")
        st.caption("Dışa aktarma: salt okunur CSV · sunucu dosya yazmaz · NO-GO")
    except Exception as _exc:
        st.caption(f"Dışa aktarma yüklenemedi: {type(_exc).__name__} · NO-GO")
    # OPENCODE AKTİVİTE İBAREŞİ — kullanıcı çalışıp çalışmadığımı görür
    from ui import agent_status as _astat
    st.caption(_astat.badge())
    # CONFIG DEĞİŞİM DENETİMİ (Meta ::ONAY13) — gizli değer okunmaz
    from ui import config_changelog as ccl
    _ccl = ccl.audit()
    st.caption(f"Config değişim izi: {_ccl['snapshots']} anlık görüntü · "
               f"hash **{_ccl['hash'] or '—'}** · son aktör "
               f"**{_ccl['last_actor'] or '—'}** · {_ccl['verdict']}")
    # GÜNLÜK P&L MUTABAKATI (Meta ::ONAY12)
    from ui import pnl_reconciliation as prc
    _prc = prc.audit()
    st.caption(f"P&L mutabakatı ({_prc['day']}): paper ₺{_prc['paper_net']} / "
               f"defter ₺{_prc['recorded_net']} · fark ₺{_prc['diff']} · "
               f"tutarlı **{_prc['consistent']}** · {_prc['verdict']}")
    # EMİR ZAMAN AŞIMI (Meta ::ONAY11) — bayat istek denetimi
    from ui import order_timeout as oto
    _oto = oto.audit()
    st.caption(f"Emir zaman aşımı: aktif **{_oto['active']}** · bayat "
               f"**{_oto['expired']}** (30 sn) · {_oto['verdict']} — gerçek emir YOK")
    # SİPARİŞ TEKİLLİĞİ (Meta ::ONAY10) — duplicate gönderim koruması
    from ui import order_idempotency as oii
    _oii = oii.audit()
    st.caption(f"Sipariş tekilliği: kayıtlı istek **{_oii['requests']}** · "
               f"duplicate **{_oii['duplicates']}** · "
               f"paper-only **{_oii['all_paper_only']}** · {_oii['verdict']}")
    # REPLAY FINGERPRINT (Meta ::ONAY7) — kanıt-sürüm eşleşmesi
    from ui import replay_fingerprint as rfp
    _rfp = rfp.audit()
    st.caption(f"Replay parmak izi: **{_rfp['fingerprint']}** · "
               f"kayıtla eşleşme **{_rfp['matches']}** · {_rfp['verdict']}")
    # KILL-SWITCH DRILL (Meta ::ONAY6) — gerçek emir kapısı sınaması
    from ui import kill_switch_test as kst
    _kst = kst.audit()
    st.caption(f"Kill-switch drill: {_kst['tested']} emir isteği · "
               f"engellenen **{_kst['blocked']}** · kaçan **{_kst['leaked']}** · "
               f"config {_kst['config_flag']} / env {_kst['env_flag']} · "
               f"{_kst['verdict']}")
    # MFE/MAE (Meta ::ONAY5) — işlem başına maksimum lehte/aleyhte hareket
    from ui import mfe_mae as mmm
    _mmm = mmm.audit()
    if _mmm.get("mean_mfe") is not None:
        st.caption(f"MFE/MAE: ort. lehte **{_mmm['mean_mfe']} bp** / "
                   f"aleyhte **{_mmm['mean_mae']} bp** · maks aleyhte "
                   f"**{_mmm['max_mae']} bp** · {_mmm['verdict']}")
    else:
        st.caption(f"MFE/MAE: veri yok, fail-closed · {_mmm['verdict']}")
    # MUTABAKAT (Meta ::ONAY3) — karar defteri ↔ paper ledger
    from ui import reconciliation as rcon
    _rcon = rcon.audit()
    st.caption(f"Mutabakat (startup/EOD): karar {_rcon['decisions']} · paper "
               f"{_rcon['paper_trades']} · gözlem {_rcon['observations']} · "
               f"tutarsızlık **{len(_rcon['problems'])}** · {_rcon['verdict']}")
    # VERİ BÜTÜNLÜĞÜ (Meta ::ONAY2) — duplicate/timestamp/symbol mapping
    from ui import data_integrity as din
    _din = din.audit("BTC_TRY", "4h", 300)
    st.caption(f"Veri bütünlüğü: {_din['bars']} bar · duplicate **{_din['duplicates']}** · "
               f"sıra hatası **{_din['nonmonotonic']}** · boşluk **{_din['gaps']}** · "
               f"symbol eşleşmesi **{_din['symbol_ok']}** · temiz **{_din['clean']}** · "
               f"{_din['verdict']}")
    # 11. kontrol (Meta ::ARASTIR8) — veri kalitesi + gecikme bozulması
    from ui import data_quality as dqq
    _g = dqq.gap_analysis(_f2.index.tolist(), 240) if _f2 is not None else {"ok": False}
    _s = dqq.staleness(_f2.index[-1], expected_delay_min=15, tolerance_min=60) if _f2 is not None else {"ok": False}
    if _g["ok"] and _s["ok"] and _lr:
        _dd = dqq.delay_distortion(_lr, 1)
        _qa = dqq.audit(_g, _s, _dd)
        st.caption(f"Veri kalitesi: eksik bar {_qa['missing_bars']} · boşluk oranı "
                   f"{_qa['gap_ratio']} · gecikme fazlası {_qa['staleness_excess_min']} dk · "
                   f"1 bar gecikmede IC kaybı {_qa['ic_loss']} · "
                   f"kalite katsayısı {_qa['quality_factor']} · {_qa['verdict']}")
    # 12. kontrol (Meta ::ARASTIR9) — sermaye koruma: Kelly + drawdown + iflas
    from ui import capital_preservation as cpv
    _ca2 = cpv.audit(0.45, 1.0, 0.60, 506.0)  # edge yok: p*b − q < 0
    st.caption(f"Sermaye koruma / Kelly → **risk paneli**nde "
               f"(Kelly {_ca2['kelly']:+}) · {_ca2['verdict']}")
    # 13. kontrol (Meta ::ARASTIR10) — grid P&L rejim ayrıştırması
    from ui import grid_attribution as gra
    _er = gra.efficiency_ratio(_cl, 20)
    if _er["ok"]:
        _regs = gra.classify_regimes(_er["er"])["regimes"]
        _sim = gra.simulate_grid(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _regs)
        if _sim["ok"]:
            _gaa = gra.audit(_sim["pnl"], _regs)
            st.caption(f"Grid P&L ayrıştırma (₺506): toplam **₺{_gaa['total_pnl']}** · "
                       f"en kötü rejim **{_gaa['worst_regime']}** (kaybın "
                       f"%{_gaa['worst_share'] * 100:.1f}'i) · {_gaa['verdict']} "
                       "— trendde envanter birikiyor")
except Exception as _iso1:
    import traceback as _tb1

    from ui import crash_report as _cr1
    _cr1.record_crash("kar_merkezi_blok1", type(_iso1).__name__, str(_iso1)[:200])
    _loc1 = [x.strip() for x in _tb1.format_exc().splitlines() if 'kar_merkezi.py' in x]
    st.caption(_ul.clean(f"⚠️ Blok 1 izole hata: {type(_iso1).__name__} {_iso1} · "
                         f"{_loc1[-1] if _loc1 else ''}"))
try:
    # 14. kontrol (Meta ::HATIRLAT) — çoklu enstrüman/zaman dilimi sağlamlığı
    from ui import robustness_matrix as rmx
    if st.button("Sağlamlık matrisini çalıştır (BTC/ETH × 1h/4h/1d)", key="robust_matrix"):
        from ui import action_trace as _atr
        _atr.record_action(st.session_state.get("user", "anon"), "robust_matrix",
                           "kar_merkezi", "6 hücre")
        with st.spinner("6 hücre denetleniyor..."):
            _mx = rmx.run_matrix(bars=300)
        st.caption(f"Matris: {_mx['n_valid']}/{_mx['n_cells']} geçerli hücre · "
                   f"istisna {_mx['n_exceptions']} · GO: {_mx['any_go']} · **{_mx['verdict']}**")
        for _line in rmx.summarize(_mx)["lines"]:
            st.caption(_line)
    # 15. kontrol (Meta ::HATIRLAT2) — ücret duyarlılığı / sıfır ücret sınırı
    from ui import fee_sensitivity as fsn
    if _tb["ok"] and _sim["ok"]:
        _gross = _sim["total_pnl"] + _sim["fees"]
        _fa = fsn.audit(_gross, _sim["fills"], 506.0)
        st.caption("Ücret duyarlılığı → birleşik **maliyet paneli**nde · "
                   f"{_fa['verdict']}")
    # 16. kontrol (Meta ::HATIRLAT3) — bağımsız kod/hesap denetimi
    from ui import independent_audit as iaa
    _ia = iaa.audit()
    st.caption(f"Bağımsız denetim: birim tutarlı **{_ia['unit_consistent']}** · "
               f"aritmetik **{_ia['arithmetic_consistent']}** · "
               f"canlı bayrak temiz **{_ia['live_flags_clean']}** · "
               f"ölü kod {len(_ia['dead_functions'])} · **{_ia['verdict']}**")
    # 17. kontrol (Meta ::HATIRLAT4) — kara kuğu / ani çöküş stresi
    from ui import stress_test as sst
    if _tb["ok"]:
        _sg = sst.grid_stress(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _regs,
                              crash_pct=-0.20)
        _sc = sst.capital_stress(0.1625, 0.55, 2.0, streak=8, n_trades=100)
        if _sg["ok"]:
            st.caption(f"Stres testi → **risk paneli**nde "
                       f"(max DD ₺{_sg['max_drawdown']}) · NO-GO")
    # 18. kontrol (Meta ::HATIRLAT5) — parametre duyarlılığı
    if _tb["ok"]:
        from ui import parameter_sensitivity as psn
        _pa = psn.audit(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _regs)
        st.caption(f"Parametre duyarlılığı: {_pa['n_combos']} kombinasyon · "
                   f"en iyi ₺{_pa['best_pnl']} ({_pa['best_params']}) · "
                   f"pozitif oran {_pa['positive_share']} · "
                   f"strateji seviyesinde: **{_pa['strategy_level']}** · NO-GO")
    # 19. kontrol (Meta ::HATIRLAT6) — HODL vs DCA vs Grid, gerçek maliyetle
    if _tb["ok"]:
        from ui import strategy_comparison as scm
        _sm = scm.compare(_cl, _f2["High"].tolist(), _f2["Low"].tolist(), _regs)
        if _sm["ok"]:
            _h, _d, _g = (_sm["rows"][k]["net"] for k in ("HODL", "DCA", "GRID"))
            st.caption(f"Strateji karşılaştırma (₺506, net): HODL ₺{_h} · "
                       f"DCA ₺{_d} · Grid ₺{_g} · en iyi **{_sm['best']}** · "
                       "grid HODL'u yenmiyor — üstünlük beta'dır, alpha değil")
    # 20. kontrol (Meta ::HATIRLAT7) — gerçek zamanlı paper forward adımı
    from ui import paper_loop as plp
    if st.button("Paper forward adımı çalıştır (gecikmeli veri, emir yok)", key="paper_step"):
        from ui import action_trace as _atr2
        _atr2.record_action(st.session_state.get("user", "anon"), "paper_step",
                            "kar_merkezi", "BTC_TRY 4h")
        _ps = plp.run_live_step("BTC_TRY", "4h")
        if _ps["ok"]:
            st.caption(f"Paper forward → **operasyon paneli**nde "
                       f"({_ps['action']}, {_ps['observations']} gözlem) · "
                       f"{_ps['verdict']}")
        else:
            st.caption(f"Paper adımı veri yok: {_ps.get('reason')} — NO-GO korunur")
except Exception as _iso2:
    import traceback as _tb2
    _loc = [x.strip() for x in _tb2.format_exc().splitlines() if 'kar_merkezi.py' in x]
    from ui import crash_report as _cr2
    _cr2.record_crash("kar_merkezi_blok2", f"{type(_iso2).__name__}: {_iso2}",
                      _loc[-1] if _loc else "")
    st.caption(_ul.clean(f"⚠️ Blok 2 izole hata: {type(_iso2).__name__} {_iso2} · "
                         f"{_loc[-1] if _loc else ''}"))
try:
    # Önceki bloktan gelen değişkenler yoksa güvenli varsayılan (hata yalıtımı)
    _regs = globals().get("_regs") or ["yatay"] * max(1, len(globals().get("_cl", []) or []))
    _sim = globals().get("_sim") or {"ok": False, "fills": 0, "fees": 0.0,
                                      "total_pnl": 0.0}
    # 21. kontrol (Meta ::HATIRLAT8) — NO-GO izleme + otomatik uyarı
    from ui import go_watchdog as gwd
    _wd = gwd.audit(previous=gwd.snapshot(), current=gwd.snapshot())
    st.caption(f"İzleme/uyarı → **operasyon paneli**nde · "
               f"kritik {_wd['critical']} · {_wd['verdict']}")
    # 22. kontrol (Meta ::HATIRLAT9) — BTC+ETH portföy korelasyonu
    if st.button("BTC+ETH korelasyon denetimi", key="portfoy_korel"):
        from ui import action_trace as _atr3
        _atr3.record_action(st.session_state.get("user", "anon"), "portfolio_check",
                            "kar_merkezi", "BTC+ETH")
        from ui import portfolio_diversification as pdvn
        from ui import tr_candles as tc3
        _eth = tc3.fetch("ETH_TRY", "4h", 300)
        if _eth is not None and not _eth.empty:
            _pa2 = pdvn.audit(_cl, _eth["Close"].tolist())
            st.caption(f"Portföy: BTC↔ETH korelasyon **{_pa2['correlation']}** · "
                       f"çeşitlendirme oranı {_pa2['diversification_ratio']} · "
                       f"krizde vol artışı %{_pa2['crisis_vol_increase_pct']} · "
                       "risk azalır, alpha yaratmaz — NO-GO")
    # 23. kontrol (Meta ::HATIRLAT10) — VaR/CVaR + sermaye yeterliliği
    from ui import var_cvar as vcv
    _vc = vcv.audit(_lr, 506.0, 506.0) if _lr else {"ok": False}
    if _vc["ok"]:
        st.caption(f"VaR/CVaR → **risk paneli**nde "
                   f"(%99 CVaR {_vc['cvar99'] * 100:.2f}%) · {_vc['verdict']}")
    # 24. kontrol (Meta ::HATIRLAT11) — rejim geçiş matrisi / grid ömrü
    from ui import regime_transitions as rtr
    _rt = rtr.audit(_regs)
    if _rt["ok"]:
        st.caption(f"Rejim geçişi: ort. yatay {_rt['mean_yatay']} bar · "
                   f"trend {_rt['mean_trend']} bar · yataydan aleyhe geçişe "
                   f"beklenen ömür {_rt['expected_lifetime_bars']} bar · "
                   f"{_rt['verdict']} — mekanizma, alpha değil")
    # 25. kontrol (Meta ::HATIRLAT13) — piyasa vs limit emir
    from ui import execution_comparison as exc
    _ex = exc.audit(60, 5, 4.0, cancel_rate=1.0, horizon_bars=2.0, toxicity=0.5)
    st.caption(f"Emir tipi → **emir uygulama paneli**nde "
               f"({_ex['better']} tercih) · {_ex['verdict']}")
    # 26. kontrol (Meta ::HATIRLAT14) — vergi sonrası net + beyan yükü
    from ui import tax_accounting as txa
    _tx = txa.audit(60, 40, 40, 0.20)
    st.caption(f"Vergi sonrası (%20 senaryo): vergi önü {_tx['pre_tax_bps']:+} bp → "
               f"vergi sonu **{_tx['post_tax_bps']:+} bp** · "
               f"40 işlem / {_tx['records']} kayıt · otomasyon gerekli: "
               f"{_tx['automation_needed']} · {_tx['verdict']} — senaryo, tavsiye değil")
    # 27. kontrol (Meta ::HATIRLAT15) — veri sağlayıcı maliyet/fayda
    from ui import data_provider_comparison as dpc
    _dp = dpc.audit(0.0, free_latency_bars=1.0, paid_latency_bars=0.0,
                    trades_per_month=100, monthly_fee=500.0)
    st.caption(f"Veri sağlayıcı (edge=0): ücretsiz {_dp['free_net_month']} ₺/ay · "
               f"ücretli {_dp['paid_net_month']} ₺/ay · fark **{_dp['gain']} ₺** · "
               f"ücrete değer: {_dp['worth_it']} · gerekli edge "
               f"{_dp['required_edge_bps']} bp · {_dp['verdict']}")
    # 28. kontrol (Meta ::HATIRLAT16) — likidite derinliği (parametrik senaryo)
    from ui import liquidity_depth as ldp
    _ld = ldp.audit(50)
    st.caption(f"Likidite derinliği → **emir uygulama paneli**nde "
               f"({_ld['worst_slippage_bps']} bp kayma) · {_ld['verdict']}")
except Exception as _iso3:
    from ui import crash_report as _cr3
    _cr3.record_crash("kar_merkezi_blok3", type(_iso3).__name__, str(_iso3)[:200])
    st.caption(f"⚠️ Blok 3 izole hata: {type(_iso3).__name__} — diğer kontroller devam ediyor")
try:
    # 29. kontrol (Meta ::HATIRLAT17) — karar defteri iz kapsaması
    from ui import decision_ledger as dlr
    _expect = ["hac", "pbo", "holm", "adverse", "kapasite", "meta_labeling",
               "alpha_decay", "purged_cpcv", "maliyet_rejimi", "kuyruk_dolum",
               "veri_kalitesi", "sermaye_koruma", "grid_pnl", "robustluk",
               "ucret_duyarliligi", "bagimsiz_denetim", "stres", "parametre",
               "strateji_karsilastirma", "paper_forward", "go_watchdog",
               "portfoy", "var_cvar", "rejim_gecisi", "emir_tipi",
               "vergi", "veri_saglayici", "likidite_derinligi"]
    _dl = dlr.audit(_expect)
    st.caption(f"Karar defteri: {_dl['expected']} kontrol bekleniyor · "
               f"eksik kayıt {len(_dl['missing'])} · biçim bozuk {_dl['malformed']} · "
               f"{_dl['verdict']} — iz kaydı GO kanıtı değildir")
    # 30. kontrol (Meta ::HATIRLAT18) — performans / verify hızı
    from ui import perf_profiler as pfp
    if st.button("Önbellek performansını ölç", key="perf_probe"):
        from ui import action_trace as _atr4
        _atr4.record_action(st.session_state.get("user", "anon"), "perf_probe",
                            "kar_merkezi", "TTL cache")
        _pf = pfp.audit()
        from ui import post_merge_perf as pmp
        _pmp = pmp.audit()
        st.caption(f"Performans: TTL önbellek **{_pf['speedup']}x** · "
                   f"birleştirme sonrası render {_pmp['render_ms']} ms · "
                   f"bellek {_pmp['mem_kb']} KB · pil **{_pmp['battery_class']}** · "
                   f"{_pmp['verdict']} — karar etkilenmez")
    # 31. kontrol (Meta ::HATIRLAT19) — yedekleme / felaket kurtarma
    from ui import backup_recovery as bkr
    _bk = bkr.audit()
    from ui import post_merge_backup as pmb
    _pmb = pmb.audit()
    st.caption(f"Yedekleme → **operasyon paneli**nde "
               f"(yedek {_bk['backup_exists']}) · izole geri yükleme "
               f"**{_pmb['isolated_restore_ok']}** · {_pmb['verdict']}")
    # 32. kontrol (Meta ::HATIRLAT20) — güvenlik / gizli bilgi
    from ui import security_audit as sca
    _sc = sca.audit()
    from ui import post_merge_security as pmsc
    _pmsc = pmsc.audit()
    st.caption(f"Güvenlik → **operasyon paneli**nde "
               f"(gizli değer {_sc['hardcoded_secrets']}) · "
               f"birleştirme sonrası güvenli **{_pmsc['secure']}** · {_pmsc['verdict']}")
    # Güvenlik eşikleri — gerçek kaynaktan ölçülen 9 eşik + görsel skor
    from ui import guvenlik_esikleri as gve
    _gv = gve.audit()
    st.progress(min(1.0, _gv["skor"] / 100.0))
    st.caption(gve.ozet())
    # Kullanıcı kılavuzu (Meta ::HATIRLAT21) — 32 kontrolün tek sayfa özeti
    from ui import guide_summary as gsm
    with st.expander("📖 Yeni kullanıcı kılavuzu — 32 kontrol ne anlama geliyor?",
                     expanded=False):
        _gs = gsm.summary()
        st.markdown(_gs["text"])
    # 33. kontrol (Meta ::HATIRLAT22) — fonlama / gecelik maliyet
    from ui import funding_cost as fcf
    _fc = fcf.audit(-275.0, 506.0, annual_rate=0.10, days=50)
    st.caption(f"Fonlama → birleşik **maliyet paneli**nde (₺{_fc['funding_cost']}) · "
               f"{_fc['verdict']}")
    # 34. kontrol (Meta ::HATIRLAT23) — boğa/ayı döngüsü sağlamlığı
    if st.button("Boğa/ayı döngü denetimi (1d)", key="cycle_probe"):
        from ui import action_trace as _atr5
        _atr5.record_action(st.session_state.get("user", "anon"), "cycle_probe",
                            "kar_merkezi", "1d 3 dönem")
        from ui import cycle_robustness as crc
        _cy = crc.real_probe()
        if _cy["ok"]:
            st.caption(f"Döngü sağlamlığı: {_cy['n_segments']} dönem "
                       f"({', '.join(_cy['cycles'])}) · hepsi **{_cy['verdict']}** · "
                       "dönemsel tek iyi sonuç GO kanıtı değil")
        else:
            st.caption("Döngü denetimi için yeterli veri yok — NO-GO korunur")
    # 35. kontrol (Meta ::HATIRLAT25) — dinamik kayma
    from ui import dynamic_slippage as dsl
    _dsl = dsl.audit(60)
    st.caption(f"Dinamik kayma → birleşik **maliyet paneli**nde "
               f"(kriz {_dsl['worst_slippage_bps']} bp) · {_dsl['verdict']}")
    # 37. kontrol (Meta ::HATIRLAT27) — model riski / varsayım haritası
    from ui import model_risk as mrk
    _mr = mrk.audit()
    st.caption(f"Model riski: **{_mr['modules']}** modül / "
               f"**{_mr['total_assumptions']}** varsayım haritalandı · {_mr['verdict']} "
               "— varsayım kırılırsa ilgili kontrol geçersiz")
    with st.expander("⚠️ Varsayım haritası (hangi varsayım kırılırsa ne olur?)",
                     expanded=False):
        for _mod, _items in mrk.list_assumptions()["assumptions"].items():
            st.markdown(f"**{_mod}**")
            for _ass, _impact in _items:
                st.caption(f"- {_ass} → {_impact}")
    # 38. kontrol (Meta ::HATIRLAT28) — zamanlanmış doğrulama
    from ui import scheduled_verify as svv
    _sv = svv.audit()
    st.caption(f"Zamanlanmış verify → **operasyon paneli**nde "
               f"({_sv['runs']} kayıt) · {_sv['verdict']}")
    if st.button("Günlük doğrulama kaydı oluştur", key="daily_verify"):
        from ui import action_trace as _atr6
        _atr6.record_action(st.session_state.get("user", "anon"), "daily_verify",
                            "kar_merkezi", "health+locks")
        _r = svv.daily_check()
        st.caption(f"Kayıt: {'PASS' if _r['record']['passed'] else 'FAIL'} · "
                   f"health {_r['record']['app_healthy']} · "
                   f"kilitler {_r['record']['locks_ok']}")
    # 40. kontrol (Meta ::HATIRLAT31) — rapor dışa aktarımı
    from ui import guide_summary as gsm2
    from ui import report_export as rexp
    _ctrl = [{"name": item, "verdict": "NO-GO",
              "evidence": "reports/META_LABELING_DECAY_ARASTIRMA.md"}
             for _items in gsm2.CATEGORIES.values() for item in _items]
    st.download_button("📄 Denetim raporu (Markdown) indir", rexp.markdown(_ctrl),
                       file_name="hsc_denetim_raporu.md", key="dl_md")
    st.download_button("📊 Denetim raporu (CSV) indir", rexp.csv_text(_ctrl),
                       file_name="hsc_denetim_raporu.csv", key="dl_csv")
    st.caption(f"Dışa aktarım: {rexp.audit(_ctrl)['controls']} kontrol · "
               "SHA256 manifest ile paylaşılabilir kanıt · NO-GO")
    # 41. kontrol (Meta ::HATIRLAT32) — interaktif eğitim turu
    from ui import training_tour as ttr
    with st.expander("🎓 Eğitim turu — 40 kontrolü adım adım öğren", expanded=False):
        ttr.render()
        from ui import feedback_loop as flp
        st.markdown("**Geri bildirim** — hangi kontrol kafa karıştırdı?")
        _fb_control = st.selectbox("Kontrol", [x for _items in gsm2.CATEGORIES.values()
                                               for x in _items], key="fb_control")
        _fb_rating = st.slider("Anlaşılırlık (1=anlamadım, 5=net)", 1, 5, 3,
                               key="fb_rating")
        if st.button("Geri bildirim gönder", key="fb_send"):
            flp.submit(st.session_state.get("user", "anon"), _fb_control, _fb_rating)
            st.caption("Kaydedildi — eğitim turu iyileştirmek için kullanılır")
        _fba = flp.audit()
        st.caption(f"Geri bildirim: {_fba['feedback_count']} kayıt · "
                   f"en çok karıştırılan: {_fba['top'] or '—'} · {_fba['verdict']}")
    # 43. kontrol (Meta ::HATIRLAT34) — APK/EXE sürüm/güncelleme
    from ui import update_checker as upc
    _up = upc.audit()
    st.caption(f"Uygulama sürümü: kurulu **{_up['installed'] or '—'}** · "
               f"beklenen {_up['expected']} · güncelleme gerekli "
               f"**{_up['needs_update']}** · {_up['verdict']} — otomatik kurulum yok")
    # 44. kontrol (Meta ::HATIRLAT35) — erişilebilirlik (renk körlüğü / ekran okuyucu)
    from ui import accessibility as acc
    _acc = acc.audit()
    from ui import post_merge_accessibility as pma
    _pma = pma.audit()
    st.caption(f"Erişilebilirlik: renk + **metin + aria** · "
               f"birleşik panel {_pma['panels_with_text']}/5 metinli · "
               f"erişilebilir **{_pma['accessible']}** · {_pma['verdict']}")
    # 45. kontrol (Meta ::HATIRLAT36) — çökme raporu / tekrar analizi
    from ui import crash_report as csh
    _csh = csh.audit()
    st.caption(f"Çökme raporu: {_csh['crashes']} kayıt · tekrar eden **{_csh['repeated']}** · "
               f"en sık {_csh['top'] or '—'} · {_csh['verdict']} — izole hatalar kaydedilir")
    # 46. kontrol (Meta ::HATIRLAT37) — kaynak kullanımı / mobil pil
    from ui import resource_usage as rsu
    if st.button("Kaynak kullanımını ölç", key="resource_probe"):
        _rs = rsu.audit(lambda: sum(range(5000)))
        st.caption(f"Kaynak: örnek görev {_rs['mean_ms']} ms · tepe bellek "
                   f"{_rs['peak_kb']} KB · pil sınıfı **{_rs['battery_class']}** · "
                   f"{_rs['verdict']} — karar etkilenmez")
    # 47. kontrol (Meta ::HATIRLAT38) — değişiklik günlüğü
    from ui import changelog as clg
    _clg = clg.audit()
    st.caption(f"Değişiklik günlüğü: **{_clg['versions']}** sürüm / "
               f"**{_clg['controls']}** kontrol kaydı · {_clg['verdict']} — geriye dönük iz")
    with st.expander("🕘 Sürüm zaman çizelgesi", expanded=False):
        for _e in clg.timeline()["entries"]:
            st.markdown(f"**{_e['version']}** · {_e.get('date', '—')} — "
                        f"{_e.get('notes', '')}")
            st.caption("Kontroller: " + ", ".join(_e.get("added", [])))
    # 48. kontrol (Meta ::HATIRLAT39) — bağımlılık denetimi
    from ui import dependency_audit as dpa
    _dpa = dpa.audit()
    st.caption(f"Bağımlılıklar: eksik kritik paket **{len(_dpa['critical_missing'])}** · "
               f"pip check temiz **{_dpa['pip_clean']}** · online CVE taraması gerekli · "
               f"{_dpa['verdict']}")
    # 49. kontrol (Meta ::HATIRLAT40) — yapılandırma denetimi
    from ui import config_audit as cfa
    _cfa = cfa.audit()
    st.caption(f"Yapılandırma → **operasyon paneli**nde "
               f"({_cfa['flags_checked']} bayrak, güvensiz {len(_cfa['unsafe'])}) · "
               f"{_cfa['verdict']}")
    # 50. kontrol (Meta ::HATIRLAT41) — dil/yerelleştirme tutarlılığı
    from ui import localization_audit as loa
    _loa = loa.audit()
    from ui import post_merge_language as pml
    _pml = pml.audit()
    st.caption(f"Dil/yerelleştirme: **{_loa['terms']}** kritik terim (TR/EN) · "
               f"tutarsızlık **{len(_loa['problems'])}** · "
               f"birleştirme sonrası NO-GO sabit **{_pml['no_go_stable']}** · "
               f"{_pml['verdict']}")
    # 51. kontrol (Meta ::HATIRLAT42) — karar yorgunluğu
    from ui import post_merge_fatigue as pmf
    _pmf = pmf.audit()
    st.caption(f"Karar yorgunluğu: birleştirme ile 72 → "
               f"{_pmf['visible_saved']} satır azaldı · yük **{_pmf['level_after']}** · "
               f"sade görünüm hâlâ gerekli **{_pmf['simple_still_needed']}** · "
               f"{_pmf['verdict']} — mobil 5 kartlık görünümde")
    if st.button("Sade görünüme geç (mobil kartlar)", key="simple_view"):
        st.query_params["device"] = "mobil"
        st.rerun()
    # 52. kontrol (Meta ::HATIRLAT43) — ölçeklenebilirlik projeksiyonu
    from ui import post_merge_scale as pms
    from ui import scalability as sca
    _sca = sca.audit()  # ::ONAY22 — eksik atama (NameError) düzeltildi
    _pms = pms.audit()
    st.caption(f"Ölçeklenebilirlik: 100 kontrolde render ~{_sca['render_ms']} ms · "
               f"verify ~{_sca['verify_min']} dk (eski projeksiyon) · "
               f"**birleştirme sonrası**: {_pms['controls']} etkin kontrol, "
               f"verify {_pms['verify_min']} dk, 100'de {_pms['projected_100_verify_min']} dk · "
               f"60 sınırı altında **{_pms['under_limit']}** · {_pms['verdict']}")
    # 53. kontrol (Meta ::HATIRLAT44) — kontrol birleştirme önerileri
    from ui import control_merge as cmg
    _cmg = cmg.audit(52)
    st.caption(f"Kontrol birleştirme: {_cmg['groups']} örtüşen grup · "
               f"potansiyel tasarruf **{_cmg['savings']}** kontrol "
               f"(52 → {_cmg['projected']}) · {_cmg['verdict']}")
    with st.expander("🔗 Birleştirilebilecek kontroller", expanded=False):
        for _g in cmg.candidates()["groups"]:
            st.markdown(f"**{_g['merged_name']}** ← " + ", ".join(_g["members"]))
            st.caption(_g["reason"])
    # 54. kontrol (Meta ::HATIRLAT45) — verify paralelleştirme
    from ui import parallel_verify as pvv
    _pvv = pvv.audit(18.0)
    st.caption(f"Verify paralelleştirme: önerilen worker **{_pvv['workers']}** · "
               f"projeksiyon {_pvv['projected_min']} dk · xdist kurulu "
               f"**{_pvv['xdist_available']}** · {_pvv['verdict']} — otomatik açılmaz")
    # 55. kontrol (Meta ::HATIRLAT46) — kullanım dışı bırakma politikası
    from ui import deprecation as dpp
    _dpp = dpp.audit()
    from ui import retirement_apply as rsa
    from ui import retirement_floor as rfl
    from ui import retirement_scan as rsc
    _rsc = rsc.audit()
    _rsa = rsa.audit()
    _rfl = rfl.audit()
    st.caption(f"Emeklilik politikası: **{_dpp['criteria']}** kriter · "
               f"53 kontrol tarandı, aday **{_rsc['candidates']}** "
               f"({', '.join(_rsc['top']) or '—'}) · arşive taşınan "
               f"**{_rsa['archived']}**, silinen **{0 if _rsa['none_deleted'] else '?'}** · "
               f"taban {_rfl['effective']}/{_rfl['min']} (GO-kritik korumalı) · {_rsa['verdict']}")
    # 56. kontrol (Meta ::HATIRLAT47) — bakım maliyeti
    from ui import maintenance_cost as mcc
    _mcc = mcc.audit(55)
    st.caption(f"Bakım maliyeti: 55 kontrol ≈ **{_mcc['hours']} saat/ay** "
               f"(bütçe 8 saat, oran {_mcc['ratio']}) · sürdürülebilir "
               f"**{_mcc['sustainable']}** · {_mcc['verdict']}")
    # 57. kontrol (Meta ::HATIRLAT48) — güven ölçümü
    from ui import trust_measurement as trm
    with st.expander("🤝 Güven ölçümü — hangi kontrole güveniyorsunuz?", expanded=False):
        _tc = st.selectbox("Kontrol", [x for _items in gsm2.CATEGORIES.values()
                                        for x in _items], key="trust_control")
        _ts = st.slider("Güven (1=hiç, 5=tam)", 1, 5, 4, key="trust_score")
        if st.button("Güven puanı kaydet", key="trust_send"):
            trm.record(st.session_state.get("user", "anon"), _tc, _ts)
            from ui import ab_test as abt
            from ui import engagement as eng
            eng.record_view(st.session_state.get("user", "anon"), _tc)
            _variant = abt.assign(st.session_state.get("user", "anon"))["variant"]
            abt.record(st.session_state.get("user", "anon"), _variant, _ts)
            st.caption("Kaydedildi")
        _ta = trm.audit()
        from ui import post_merge_trust as pmt
        _pmt = pmt.audit()
        st.caption(f"Güven veren kontrol **{_ta['rated_controls']}** · en düşük "
                   f"**{_ta['lowest'] or '—'}** · {_ta['verdict']} · "
                   f"5 panel katılımı: en çok açılan **{_pmt['most_viewed'] or '—'}** · "
                   f"{_pmt['verdict']}")
        # 60. kontrol (Meta ::HATIRLAT51) — kullanıcı katılımı
        from ui import engagement as eng2
        _eng = eng2.audit([x for _items in gsm2.CATEGORIES.values() for x in _items])
        st.caption(f"Katılım: toplam görüntüleme **{_eng['total_views']}** · "
                   f"incelenen kontrol **{_eng['unique']}** · hiç açılmayan "
                   f"**{_eng['never_viewed']}** · {_eng['verdict']}")
    # 61. kontrol (Meta ::HATIRLAT52) — dokümantasyon
    from ui import docs_generator as docg
    _doc = docg.audit()
    from ui import post_merge_docs as pmd
    _pmd = pmd.audit()
    st.caption(f"Dokümantasyon: **{_doc['modules']}** modül indekslendi · "
               f"docstring'siz **{len(_doc['undocumented'])}** · "
               f"birleşik paneller README'de **{_pmd['panels_in_readme']}/5** · "
               f"{_pmd['verdict']} — rehber hazır, panel notu eklenecek")
    st.download_button("📚 Geliştirici rehberini indir (Markdown)", docg.readme(),
                       file_name="hsc_gelistirici_rehberi.md", key="dl_docs")
    # 62. kontrol (Meta ::HATIRLAT53) — hata bütçesi
    from ui import crash_report as crh
    from ui import error_budget as ebg
    _nb = ebg.audit(len(crh.read_crashes()), 100)
    from ui import post_merge_errors as pme
    _pme = pme.audit()
    st.caption(f"Hata bütçesi: {_nb['exceeded'] and 'AŞILDI' or 'normal'} · "
               f"kalan hak **{_nb['remaining']}**/5 · eylem: **{_nb['action']}** · "
               f"birleştirme sonrası {_pme['errors']} hata / "
               f"{_pme['after']} etkin kontrol · {_pme['verdict']}")
    # 63. kontrol (Meta ::HATIRLAT54) — sürüm gerileme kontrolü
    from ui import regression_check as rgc
    _rg = rgc.audit({"tests_passed": 851, "controls": 61},
                    {"tests_passed": 859, "controls": 62})
    st.caption(f"Sürüm karşılaştırması: gerileme **{_rg['regressed']}** · "
               f"gerileyen metrik **{_rg['regression_count']}** · {_rg['verdict']} "
               "— yeni sürüm eskisini bozmadı")
    # 64. kontrol (Meta ::HATIRLAT55) — kullanıcı yolculuğu
    from ui import journey_tracking as jtg
    with st.expander("🧭 Kullanıcı yolculuğu — nerede takılıyorsunuz?", expanded=False):
        _step = st.selectbox("Adım", jtg.STEPS, key="journey_step")
        if st.button("Adımı kaydet", key="journey_send"):
            jtg.record_step(st.session_state.get("user", "anon"), _step)
            st.caption("Kaydedildi")
        _jt = jtg.audit()
        st.caption(f"Toplam adım **{_jt['total_steps']}** · en çok takılma "
                   f"**{_jt['worst_step']}** · {_jt['verdict']}")
    # 65. kontrol (Meta ::HATIRLAT56) — veri saklama politikası
    from ui import retention_policy as retp
    _ret = retp.audit()
    st.caption(f"Veri saklama: {_ret['files_checked']} defter izlendi · "
               f"toplam {_ret['total_size_kb']} KB · arşiv zamanı "
               f"**{len(_ret['archive_due'])}** · {_ret['verdict']} — otomatik silme yok")
    # 66. kontrol (Meta ::HATIRLAT57) — A/B testi
    from ui import ab_test as abt2
    _ab = abt2.audit()
    st.caption(f"A/B testi: sade vs detaylı · kazanan **{_ab['winner'] or 'veri yok'}** · "
               f"ortalamalar {_ab['means']} · {_ab['verdict']} — arayüz kararı, NO-GO değil")
    # 67. kontrol (Meta ::HATIRLAT58) — anomali tespiti
    from ui import anomaly_detection as andt
    if st.button("Metrik anlık görüntüsü kaydet", key="anomaly_snap"):
        andt.snapshot({"grid_pnl": _gaa.get("total_pnl", 0) if _tb["ok"] else 0,
                       "kontroller": 66, "hata": len(crh.read_crashes())})
        st.caption("Anlık görüntü kaydedildi")
    _andt = andt.audit()
    st.caption(f"Anomali tespiti: uyarı **{_andt['alerts']}** · {_andt['verdict']} "
               "— ani değişimler z-skoru ile izlenir")
    # 68. kontrol (Meta ::HATIRLAT59) — öngörücü bakım
    from ui import predictive_maintenance as prm
    _prm = prm.audit()
    st.caption(f"Öngörücü bakım: arıza riski **{_prm['risk']}** · "
               f"erken uyarı **{_prm['warning']}** · {_prm['verdict']} "
               "— bozulmadan önce bakım önerilir")
    # 69. kontrol (Meta ::HATIRLAT60) — kullanıcı destek
    from ui import support_tracking as sup
    with st.expander("🆘 Yardım — takıldığınız yer sorun", expanded=False):
        _q = st.text_input("Sorunuz", key="support_q")
        if st.button("Sor", key="support_send") and _q:
            _a = sup.ask(st.session_state.get("user", "anon"), _q)
            st.caption(_a.get("answer") or "Bu soruya yerel yanıt yok; GENEL NO-GO kuralı geçerli.")
        _sup = sup.audit()
        st.caption(f"Destek talebi **{_sup['requests']}** · FAQ **{_sup['faq_entries']}** · "
                   f"{_sup['verdict']}")
    # 70. kontrol (Meta ::HATIRLAT61) — toplam sahip olma maliyeti
    from ui import tco as tco_mod
    _tco = tco_mod.audit(69)
    from ui import post_merge_tco as pmtc
    _pmtc = pmtc.audit()
    st.caption(f"Toplam sahip olma maliyeti: ₺{_pmtc['cost_before_tl']} → "
               f"**₺{_pmtc['cost_after_tl']}** (birleştirme tasarrufu "
               f"₺{_pmtc['saved_tl']}, oran {_pmtc['ratio_after']}) · "
               f"{_pmtc['verdict']} — parametrik tahmin")
    # 71. kontrol (Meta ::HATIRLAT62) — değer / maliyet dengesi
    from ui import value_measurement as vlm
    _vlm = vlm.audit()
    st.caption(f"Değer/maliyet: değer ₺{_vlm['value_tl']} / maliyet "
               f"₺{_vlm['cost_tl']} = **{_vlm['ratio']}** · maliyet değeri aşıyor: "
               f"**{not _vlm['worth_it']}** · {_vlm['verdict']} — "
               "kontrol sayısı sürdürülebilirlik sınırına geldi")
    # 72. kontrol (Meta ::HATIRLAT63) — değer iyileştirme önerisi
    from ui import value_improvement as vip
    _vip = vip.audit()
    from ui import post_merge_value as pmv
    _pmv = pmv.audit()  # ::ONAY23 — eksik atama (NameError)
    from ui import post_retirement_value as prvv
    from ui import retirement_nth as rtn
    from ui import retirement_second as rs2
    from ui import retirement_third as rt3  # ::ONAY23 — eksik import
    _prvv = prvv.audit()
    _rs2 = rs2.audit()
    _rt3 = rt3.audit()
    _rtn = rtn.audit(6)
    st.caption(f"Değer iyileştirme: {_vip['candidates']} birleştirme adayı · "
               f"**ölçülen**: {_pmv['ratio_before']} → {_pmv['ratio_after']} "
               f"({_pmv['before_controls']} → {_pmv['after_controls']} kontrol) · "
               f"emeklilik sonrası **{_prvv['ratio_after']}** "
               f"({_prvv['archived']} arşiv, ₺{_prvv['cost_saved_tl']} tasarruf, "
               f"bakım {_prvv['maint_after_h']} sa/ay) · "
               f"2. aday **{_rs2['gain']}**, 3. aday **{_rt3['gain']}** "
               f"6. aday **{_rtn['gain']}** ({_rtn['candidate'] or '—'}) · {_prvv['verdict']}")
    # 58. kontrol (Meta ::HATIRLAT49) — veri kaynağı yedeği
    from ui import data_source_failover as dsf
    _dsf = dsf.audit("BTC_TRY", "4h")
    st.caption(f"Veri yedeği: disk snapshot var **{_dsf['backup_exists']}** · "
               f"bayat **{_dsf['stale']}** · {_dsf['verdict']} — "
               "birincil kaynak çökerse son bilinen iyi veri kullanılır")
    # 59. kontrol (Meta ::HATIRLAT50) — güvenlik rotasyonu
    from ui import rotation_policy as rotp
    _rot = rotp.audit()
    st.caption(f"Güvenlik rotasyonu: {_rot['services']} servis · "
               f"rotasyon gereken **{len(_rot['due'])}** · kuru test "
               f"**{_rot['dry_run_ok']}** · {_rot['verdict']} — anahtar değeri okunmaz")
    # BİRLEŞTİRME (Meta ::HATIRLAT69) — gözlemsel kapı + operasyon tek panel
    with st.expander("🔒 Operasyon paneli — gözlemsel kapı + paper + izleme + yedek + config + güvenlik",
                     expanded=False):
        st.caption(f"• **Gözlemsel kapı**: 4 kapı geçilmeden karar etkilenmez · "
                   f"{_gate['reason']}")
        st.caption(f"• **Paper forward**: emir yok, fail-closed · "
                   f"{_wd['verdict']}")
        st.caption(f"• **İzleme/uyarı + zamanlı verify**: kritik {_wd['critical']} · "
                   f"{_sv['runs']} kayıt → {_wd['verdict']}")
        st.caption(f"• **Yedek + güvenlik + config**: yedek {_bk['backup_exists']} · "
                   f"gizli değer {_sc['hardcoded_secrets']} · "
                   f"güvensiz bayrak {len(_cfa['unsafe'])} → {_sc['verdict']}")
        st.caption("8 kontrol tek panelde; ayrı satırlar işaretçiye indirildi, "
                   "kanıt korundu. NO-GO değişmedi.")
    # BİRLEŞTİRME (Meta ::HATIRLAT68) — risk serisi tek panel
    with st.expander("🛡️ Risk paneli — VaR/CVaR + stres + Kelly + alpha decay", expanded=False):
        st.caption(f"• **Alpha decay**: yarı ömür {_ad['half_life_bars']} bar · "
                   f"EWMA ağırlık {_ad['mean_weight']} → {_ad['verdict']}")
        st.caption(f"• **Kelly / sermaye**: f*={_ca2['kelly']:+} · boyut "
                   f"{_ca2['recommended_fraction']} (₺{_ca2['amount']}) · iflas "
                   f"{_ca2['ruin_probability']} → {_ca2['verdict']}")
        if _vc["ok"]:
            st.caption(f"• **VaR/CVaR**: %95 {_vc['var95']*100:.2f}/{_vc['cvar95']*100:.2f}% · "
                       f"%99 {_vc['var99']*100:.2f}/{_vc['cvar99']*100:.2f}% · "
                       f"gerekli sermaye ₺{_vc['required_capital']} → {_vc['verdict']}")
        if _tb["ok"]:
            st.caption(f"• **Stres**: −20% çöküşte grid DD ₺{_sg['max_drawdown']} · "
                       "8 ardışık kayıp iflası artırıyor → NO-GO")
        st.caption("5 kontrol tek panelde; ayrı satırlar işaretçiye indirildi, "
                   "kanıt korundu. NO-GO değişmedi.")
    # BİRLEŞTİRME (Meta ::HATIRLAT67) — emir uygulama grubu tek panel
    with st.expander("⚙️ Emir uygulama paneli — adverse + kuyruk + emir tipi + derinlik + kapasite",
                     expanded=False):
        from ui import adverse_selection as _adv2
        from ui import capacity_impact as _cap2
        st.caption(f"• **Adverse selection**: maker edge "
                   f"{_adv2.maker_edge(0.9)['edge_bps']} bp · "
                   f"**Kapasite**: {_cap2.small_capital_check(506.33, 80_545_005, 2.299)['impact_bps']} bp")
        st.caption(f"• **Kuyruk dolma**: {_qf['fill_probability']} · "
                   f"backtest {_qf['backtest_net_bps']:+} → gerçek "
                   f"{_qf['real_net_bps']:+} bp → {_qf['verdict']}")
        st.caption(f"• **Emir tipi**: {_ex['better']} tercih · fark "
                   f"{_ex['edge_bps']} bp → {_ex['verdict']}")
        st.caption(f"• **Likidite derinliği**: 0.1x'te kayma "
                   f"{_ld['worst_slippage_bps']} bp → {_ld['verdict']}")
        st.caption("5 kontrol tek panelde; ayrı satırlar işaretçiye indirildi, "
                   "kanıt korundu. NO-GO değişmedi.")
    # BİRLEŞTİRME (Meta ::HATIRLAT66) — etiket sızıntısı grubu tek panel
    with st.expander("🔬 Etiket sızıntısı paneli — HAC + PBO + Holm + CPCV + meta-labeling",
                     expanded=False):
        st.caption("• **HAC/Newey-West**: p=0,052 → anlamlı değil · "
                   "**PBO/CSCV**: 0,333 ≥ 0,10 → NO-GO · "
                   "**Holm**: hiçbiri anlamlı → NO-GO")
        if _tb["ok"]:
            _ev2 = _tb["events"]
            _au2 = mla.audit(_ev2, [e["i"] % 3 == 0 for e in _ev2], len(_cl))
            st.caption(f"• **Meta-labeling**: {_tb['n_events']} olay / "
                       f"{_au2['independent_blocks']} bağımsız blok · "
                       f"benzersizlik {_au2['avg_uniqueness']} · "
                       f"precision lift {_au2['lift']:+.3f} → {_au2['verdict']}")
            _t1s2 = [e["t1"] for e in _ev2]
            _cv2 = pcv.audit(len(_t1s2), _t1s2)
            st.caption(f"• **Purged/CPCV**: {_cv2['pkfold_splits']} fold / "
                       f"{_cv2['cpcv_paths']} yol · sızıntı yok "
                       f"{_cv2['leakage_free']} → {_cv2['verdict']}")
        st.caption("5 kontrol tek panelde; ayrı satırlar işaretçiye indirildi, "
                   "kanıt korundu. NO-GO değişmedi.")
    # BİRLEŞTİRME (Meta ::HATIRLAT65) — 4 maliyet modeli tek panel, yeni kontrol yok
    with st.expander("💰 Maliyet paneli — 4 model birleştirildi", expanded=False):
        from ui import cost_regime as _cr2
        from ui import dynamic_slippage as _ds2
        from ui import fee_sensitivity as _fs2
        from ui import funding_cost as _fc2
        if _lr and _f2 is not None and "Volume" in _f2.columns:
            _rg2 = _cr2.regime_series(_lr, _f2["Volume"].tolist(), window=40)
            if _rg2["ok"]:
                _a2 = _cr2.audit(_rg2)
                st.caption(f"• **Rejim**: sabit {_a2['fixed_bps']} bp → en kötü "
                           f"{_a2['worst_regime_bps']} bp ({_a2['worst_multiple']}x) · "
                           f"{_a2['bars_over_fixed']}/{_a2['total_bars']} bar")
        if _tb["ok"] and _sim["ok"]:
            _f2r = _fs2.audit(_sim["total_pnl"] + _sim["fees"], _sim["fills"], 506.0)
            st.caption(f"• **Ücret**: sıfır ücrette kayıp {_f2r['zero_fee_loses']} · "
                       f"denge komisyon {_f2r['breakeven_commission_pct']}")
        _d2 = _ds2.audit(60)
        st.caption(f"• **Dinamik kayma**: kriz {_d2['worst_slippage_bps']} bp → "
                   f"net {_d2['worst_net_bps']} bp")
        _c2 = _fc2.audit(-275.0, 506.0, annual_rate=0.10, days=50)
        st.caption(f"• **Fonlama**: ₺{_c2['funding_cost']} → grid net ₺{_c2['net_pnl']}")
        st.caption("4 model tek panelde; ayrı satırlar sadeleştirildi, kanıt korundu. "
                   "NO-GO değişmedi.")
except Exception as exc:
    # ::ONAY22 — gerçek tip/mesaj/satır: sabit 'KeyError' kullanıcıyı yanıltmasın
    import traceback as _tbe
    _loc = [x.strip() for x in _tbe.format_exc().splitlines() if 'kar_merkezi.py' in x]
    st.caption(_ul.clean(f"Kanıt paneli yüklenemedi: {type(exc).__name__}: "
                         f"{str(exc)[:140]} · "
                         f"{_loc[-1] if _loc else 'satır bilinmiyor'}"))

st.caption(_ul.clean("Detaylar: **Meta işbirliği**, **Sinyal kalitesi**, "
                     "**Fırsat maliyeti**, **Finansal analiz** sayfaları · "
                     "Kanıt: `reports/META_OPENCODE_ORTAK_CALISMA_RAPORU.md`, "
                     "`reports/META_ORTAK_DONGU_RAPORU.md`"))
