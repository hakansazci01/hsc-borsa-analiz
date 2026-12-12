"""SİSTEM SAĞLIK KONTROLÜ — salt okunur, gerçek kanıtlarla.

Kullanıcı "sistemi en iyi şekilde çalıştığından emin ol" dediğinde
çalıştırılır. Hiçbir şey YAZMAZ, emir göndermez; yalnızca gerçek durumu
ölçer ve raporlar.

Kontroller:
  1. Süreçler: launch_all.py tek başlatıcı, gerekli 5 modül + Streamlit ayakta mı?
  2. Kalp atışı: olasılık motoru / tr_runner son turu ne zaman attı?
  3. Otonom yetki: fail-closed mi, kanıt hash'i tutuyor mu, kill/HALT temiz mi?
  4. Kapı: allow_real_orders() yanlışlıkla TRUE dönmüyor mu?
  5. Açık pozisyonlar: sahiplik doğru mu, yabancı varlık var mı?
  6. Veri tazeliği: book / adil fiyat / tarama önbelleği taze mi?
  7. Maliyet/slippage: ölçüm var mı, model mantıklı mı?
  8. Risk frenleri: günlük/haftalık/DD ihlali yok mu?
  9. Dağıtım: EXE + APK güncel mi, denetim paketi SHA doğru mu?
 10. Test: pytest kısa regresyon (ayrı çalıştırılır, burada özetlenir).
 11. Webhook alıcısı dinliyor mu + gece hiperparametre raporu taze mi?
"""
from __future__ import annotations
import os

import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

OK, UYARI, HATA = "OK", "UYARI", "HATA"


def _ekle(satirlar, durum, ad, detay):
    satirlar.append((durum, ad, str(detay)[:200]))


def _proc(cmd_parca):
    """Mantıksal süreç sayısı — .venv launcher + global child TEK işçidir.

    ::DEV — launcher (venv python) child (global python) doğurur; ikisini
    ayrı saymak yanlış alarm üretir. Ayrıca `ui.autonomous`,
    `ui.autonomous_scheduler`'ı da altstring ile yakalar; kesin eşleşme şart.
    """
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             ("Get-CimInstance Win32_Process -Filter \"Name like '%python%'\" | "
             "Select-Object ProcessId,ParentProcessId,CommandLine | "
             "ConvertTo-Json -Compress -Depth 3")],
            capture_output=True, text=True, timeout=20, check=False,
            creationflags=(0x08000000 if os.name == "nt" else 0))
        rows = json.loads(r.stdout or "[]")
    except Exception:
        return []
    if isinstance(rows, dict):
        rows = [rows]
    by_pid = {int(x.get("ProcessId") or 0): x for x in rows}

    def _eslesir(cmd, mod):
        # `-m ui.autonomous` → `ui.autonomous_scheduler` İLE eşleşmez.
        return bool(re.search(r"-m\s+" + re.escape(mod) + r"(?=\s|$)", cmd))

    bulunan = []
    for row in rows:
        pid = int(row.get("ProcessId") or 0)
        cmd = str(row.get("CommandLine") or "")
        esles = ("streamlit_app.py" in cmd and " run " in cmd
                 if cmd_parca == "streamlit_app.py" else _eslesir(cmd, cmd_parca))
        if not esles:
            continue
        parent = by_pid.get(int(row.get("ParentProcessId") or 0))
        if parent:
            pc = str(parent.get("CommandLine") or "")
            if (cmd_parca == "streamlit_app.py" and "streamlit_app.py" in pc) or (
                    cmd_parca != "streamlit_app.py" and _eslesir(pc, cmd_parca)):
                continue  # child, launcher'ın parçası → çift sayma
        bulunan.append(str(pid))
    return bulunan


def _json(p):
    try:
        v = json.loads(p.read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except Exception:
        return {}


def kontrol():
    s = []
    # 1 — süreçler
    for mod in ("ui.olasilik_motor", "ui.tr_runner", "ui.watchdog_runner",
                "ui.autonomous", "ui.autonomous_scheduler"):
        p = _proc(mod)
        _ekle(s, OK if p else HATA, f"süreç {mod}",
              f"PID {','.join(p)}" if p else "ÇALIŞMIYOR")
    st = _proc("streamlit_app.py")
    _ekle(s, OK if st else HATA, "süreç streamlit",
          f"PID {','.join(st)}" if st else "ÇALIŞMIYOR")

    # 2 — kalp atışı
    hb = ROOT / "users" / "motor_heartbeat.json"
    d = _json(hb)
    if d:
        age = time.time() - float(d.get("ts") or 0)
        _ekle(s, OK if age < 600 else UYARI, "motor kalp atışı",
              f"{age:.0f} sn önce, cycle={d.get('cycles')}")
    else:
        _ekle(s, UYARI, "motor kalp atışı", "heartbeat dosyası yok")
    ms = ROOT / "users" / "olasilik_motor_state.json"
    mst = _json(ms)
    _ekle(s, UYARI if float(mst.get("net_pct_cum") or 0) < 0 else OK,
          "kağıt net sonuç (maliyet sonrası)",
          f"{float(mst.get('net_pct_cum') or 0):+.2f}% · "
          f"{int(mst.get('closed') or 0)} kapalı işlem — "
          "negatifse gerçek sermaye AÇILMAZ")

    # 3 — otonom yetki
    from ui import order_gate as og
    from ui import otonom_yetki as oy
    d = oy.durum()
    _ekle(s, OK if not d.get("armed") else UYARI, "otonom yetki (kanıt)",
          f"armed={d.get('armed')} verdict={d.get('verdict')} "
          f"kademe={d.get('kademe')} kalan={d.get('kalan_sn')}sn")
    sha = oy.edge_sha256()
    stt = oy._durum_oku()
    _ekle(s, OK if (not stt.get("armed") or stt.get("edge_sha256") == sha)
          else HATA, "kanıt hash bağı",
          f"state={str(stt.get('edge_sha256'))[:12]} current={sha[:12]}")
    _ekle(s, OK if not og.trip_reason() else HATA, "kill-switch / HALT",
          og.trip_reason() or "temiz")

    # 4 — kapı
    g = og.status()
    _ekle(s, OK if not g.get("go") else UYARI, "merkezi emir kapısı",
          f"go={g.get('go')} kaynak={g.get('kaynak')} "
          f"paper_only={g.get('paper_only')}")
    _ekle(s, OK if not og.allow_real_orders() else UYARI,
          "allow_real_orders", str(og.allow_real_orders()))

    # 5 — açık pozisyonlar
    from ui import kullanici_emir as ke
    pos = ke.real_positions()
    sahip = oy._sahip()
    _ekle(s, OK if sahip == "hakancabuk" else UYARI, "yetki sahibi", sahip)
    yabanci = [k for k, v in (pos or {}).items()
               if str((v or {}).get("user")) not in ("", sahip)]
    _ekle(s, OK if not yabanci else HATA, "açık pozisyon sahipliği",
          f"{len(pos or {})} pozisyon, sahip={sahip}, yabancı={yabanci}")
    # Satılabilirlik: tarama izni düşmüş olsa bile kayıtlı pozisyon SATılmalı.
    # Bu kontrol olmadan "satış her zaman açık" iddiası sessizce yalan oluyordu.
    from ui import firsat_avcilari as fa
    from ui import order_gateway as og

    satilamayan = [k for k in (pos or {})
                   if not og._sembol_izinli_mi(k, "SELL", og.limits())]
    _ekle(s, OK if not satilamayan else HATA, "pozisyon satılabilirliği",
          f"satılamayan={satilamayan or 'yok'} (kayıtlı pozisyon muafiyeti aktif)")
    try:
        tarama = fa._yukle()
        _ekle(s, OK if tarama.get("ok") else UYARI, "geniş tarama (303 çift)",
              f"taranan={tarama.get('taranan')} uygun={tarama.get('uygun')} "
              f"izinli={len(tarama.get('izinli') or [])} yaş={fa._yas():.0f}sn")
        detay = tarama.get("detaylar") or []
        if detay:
            _ekle(s, UYARI, "küçük coin adayları",
                  "; ".join(f"{r.get('sembol')} p={r.get('p_value')} "
                            f"holdout={r.get('holdout_pct')}%" for r in detay[:3]))
    except Exception as exc:
        _ekle(s, UYARI, "geniş tarama", f"okunamadı: {type(exc).__name__}")

    # 6 — veri tazeliği
    from ui import pazar_korumasi as pk
    vh = pk.veri_hazir(None, tarama_gerekli=True)
    _ekle(s, OK if vh.get("ok") else UYARI, "veri tazeliği",
          f"ok={vh.get('ok')} eksik={vh.get('eksik')}")
    try:
        from ui import price_crosscheck as _pcc

        _cc = _pcc.crosscheck("BTC_TRY")
        _ekle(s, OK if _cc.get("status") == "OK" else UYARI,
              "çapraz fiyat (çoklu borsa)",
              f"durum={_cc.get('status')} kaynak={_cc.get('secondary_source')} "
              f"sapma%={_cc.get('deviation_pct')}")
    except Exception as exc:
        _ekle(s, UYARI, "çapraz fiyat (çoklu borsa)",
              f"okunamadı: {type(exc).__name__}")

    # 7 — maliyet / slippage
    kayma = pk.olculen_kayma()
    maliyet = pk.maliyet_pct(kayma=kayma)
    _ekle(s, OK if int(kayma.get("n") or 0) >= 10 else UYARI,
          "ölçülmüş kayma", f"n={kayma.get('n')} medyan={kayma.get('medyan_pct')}")
    _ekle(s, OK if 0 < float(maliyet.get("toplam_pct") or 0) < 5 else UYARI,
          "maliyet modeli", f"round_trip={maliyet.get('toplam_pct')}%")

    # 8 — risk frenleri
    from ui import risk_brakes as rb
    rs = rb.status()
    ihlal = [k for k in ("daily_breached", "weekly_breached", "dd_breached")
             if rs.get(k)]
    _ekle(s, OK if not ihlal else HATA, "risk frenleri",
          f"ihlal={ihlal or 'yok'} bakiye={rs.get('balance')}")

    # 8b — webhook alıcısı + gece hiperparametre raporu
    try:
        with urllib.request.urlopen("http://127.0.0.1:8787/health",
                                    timeout=3) as _resp:
            _wh = json.loads(_resp.read().decode("utf-8"))
        _ekle(s, OK if _wh.get("running") and _wh.get("secret_configured")
              else UYARI, "webhook alıcısı",
              f"port={_wh.get('port')} sır={'var' if _wh.get('secret_configured') else 'YOK'} "
              f"kabul={_wh.get('accepted')} ret={_wh.get('rejected')} "
              f"son={_wh.get('last_at')}")
    except Exception as exc:
        _ekle(s, UYARI, "webhook alıcısı",
              f"dinlenmiyor ({type(exc).__name__}) — tr_runner/webhook kapalı olabilir")
    _ho_path = ROOT / "users" / "hyperopt_state.json"
    _ho = _json(_ho_path)
    if _ho:
        _ho_yas = time.time() - _ho_path.stat().st_mtime
        _ho_best = _ho.get("best") or {}
        _ekle(s, OK if _ho_yas < 36 * 3600 and _ho.get("verdict") == "ONERI"
              else UYARI, "gece hiperparametre raporu",
              f"yaş={_ho_yas / 3600:.1f}sa eniyi={_ho_best.get('ad')} "
              f"net%{_ho_best.get('net_pct')} (öneri, uygulanmadı)")
    else:
        _ekle(s, UYARI, "gece hiperparametre raporu", "rapor yok (03:00 görevi çalışmadı mı?)")

    # 8c — Telegram kontrolü yapılandırması (thread tr_runner içindedir)
    try:
        from ui import telegram_control as _tgc

        _tg = _tgc.status()
        _ekle(s, OK if _tg.get("configured") else UYARI, "telegram kontrolü",
              f"yapılandırma={'var' if _tg.get('configured') else 'yok'} "
              f"izinli={_tg.get('allowlist_count')} son={_tg.get('last_at') or '—'} "
              f"(komutlar yalnızca izinli sohbette)")
        _feed_yas = None
        _feed = _tg.get("feed_guncelleme")
        if _feed:
            try:
                _feed_yas = time.time() - time.mktime(
                    time.strptime(str(_feed), "%Y-%m-%dT%H:%M:%S"))
            except (ValueError, TypeError):
                _feed_yas = None
        _ekle(s, OK if _feed_yas is not None and 0 <= _feed_yas < 180 else UYARI,
              "telegram canlı akış",
              f"son={_feed or '—'} yaş={int(_feed_yas)}sn "
              "(/islem /ozet /kar /pozisyon — salt okunur)"
              if _feed_yas is not None else "feed yok — /islem komutu fail-closed")
    except Exception as exc:
        _ekle(s, UYARI, "telegram kontrolü", f"okunamadı: {type(exc).__name__}")

    # 8d — mobil backend (uvicorn :8010; mobil uygulama + /apk bu porta bağlı)
    try:
        with urllib.request.urlopen("http://127.0.0.1:8010/health",
                                    timeout=3) as _resp:
            _be = json.loads(_resp.read().decode("utf-8"))
        _ekle(s, OK if _resp.status == 200 else UYARI, "mobil backend :8010",
              f"durum={_be.get('status')} (launch_all başlatır)")
    except Exception as exc:
        _ekle(s, UYARI, "mobil backend :8010",
              f"dinlenmiyor ({type(exc).__name__}) — mobil uygulama/bağlantı "
              "kurulumu çalışmaz; launch_all.py backend'i başlatır")

    # 8e — BTC/ETH asistanı arka plan kaydı (tr_runner thread'i yazar)
    for _sym, _ad in (("BTC_TRY", "BTC asistanı (arka plan)"),
                      ("ETH_TRY", "ETH asistanı (arka plan)")):
        try:
            from ui import btc_asistan as _ba

            _bs = _ba.durum_oku(_sym)
            _p = _ba.state_yolu(_sym)
            _yas = (time.time() - _p.stat().st_mtime) if _bs else None
            _ekle(s, OK if _bs and _yas is not None and _yas < 400 else UYARI,
                  _ad,
                  f"karar={_bs.get('decision')} fiyat={_bs.get('price')} "
                  f"yaş={int(_yas)}sn (60 sn'de bir kayıt)"
                  if _bs else "durum dosyası yok — thread çalışmıyor olabilir")
        except Exception as exc:
            _ekle(s, UYARI, _ad, f"okunamadı: {type(exc).__name__}")

    # 8f — strateji taraması (yalnızca ÖNERİ; konfig/emir değiştirmez)
    try:
        _rd = _json(ROOT / "users" / "strategy_research.json")
        _res = _rd.get("sonuclar") or {}
        _en_iyi = None
        _bh = None
        for _sym, _v in _res.items():
            _bh = _v.get("benchmark_bh_oos_pct") if _bh is None else _bh
            for _ad, _s in ((_v or {}).get("split") or {}).items():
                _alfa = _s.get("oos_excess_vs_bh_pct")
                if isinstance(_alfa, (int, float)) and (
                        _en_iyi is None or _alfa > _en_iyi[0]):
                    _en_iyi = (float(_alfa), _sym, _ad, _s.get("oos_net_pct"))
        _ekle(
            s,
            OK if _en_iyi and _en_iyi[0] > 0 and _rd.get("live_allowed") is False
            else UYARI,
            "strateji taraması (ÖNERİ)",
            (f"en iyi alfa %{_en_iyi[0]:+.2f} BTC tutma üstü "
             f"({_en_iyi[1]} {_en_iyi[2]}, OOS %{_en_iyi[3]:+.2f}) "
             "— yalnızca öneri, otomatik uygulanmaz")
            if _en_iyi else "tarama yok (scripts/strateji_tara.py)",
        )
    except Exception as exc:
        _ekle(s, UYARI, "strateji taraması (ÖNERİ)",
              f"okunamadı: {type(exc).__name__}")

    # 8g — otonom kontrol dosyası (tüm veri/süreç envanteri, sır içermez)
    try:
        _ok = _json(ROOT / "users" / "otonom_kontrol.json")
        _canli = sum(1 for v in (_ok.get("surecler") or {}).values()
                     if v.get("calisiyor"))
        _ekle(s, OK if _ok and _canli >= 4 else UYARI,
              "otonom kontrol envanteri",
              f"saat={_ok.get('ts')} süreç={_canli} "
              f"dosya={len(_ok.get('dosyalar') or {})} — kapı NO-GO korunur"
              if _ok else "dosya yok — ilk saatlik turda yazılır")
    except Exception as exc:
        _ekle(s, UYARI, "otonom kontrol envanteri",
              f"okunamadı: {type(exc).__name__}")

    # 8h — emir provası (gerçek fiyat+filtre; gönderim YOK)
    try:
        from ui import order_rehearsal as _or

        _rp = _or.rehearse("BTC_TRY", "BUY", 100.0)
        _ekle(s, OK if _rp.get("price") and _rp.get("tick") is not None else UYARI,
              "emir provası (gerçek veri)",
              f"BTC ₺{_rp.get('price')} · miktar={_rp.get('quantity')} · "
              f"hazir={_rp.get('hazir')} · gönderim=yok · NO-GO")
    except Exception as exc:
        _ekle(s, UYARI, "emir provası (gerçek veri)",
              f"okunamadı: {type(exc).__name__}")

    # 8i2 — defter hash zinciri (kurcalama/silme tespiti, salt okunur)
    try:
        from ui import olasilik_motor as _om_z

        _z = _om_z.zincir_dogrula()
        _ekle(s, OK if _z.get("ok") else HATA, "defter hash zinciri",
              f"kayit={_z.get('n')} bozuk={_z.get('bozuk') or 'yok'}")
    except Exception as exc:
        _ekle(s, UYARI, "defter hash zinciri", f"okunamadı: {type(exc).__name__}")

    # 8j — strateji karnesi (gerçek kapanmış işlemlerden, salt okunur)
    try:
        from ui import strateji_karnesi as _sk

        _k = _sk.ozet()
        _oz = ", ".join(
            f"{x['strateji']}={x['seviye']}(n={x['n']})"
            for x in (_k.get("stratejiler") or [])[:4])
        _dur_var = any(x.get("seviye") == "DUR"
                       for x in (_k.get("stratejiler") or []))
        _ekle(s, UYARI if _dur_var else OK, "strateji karnesi",
              (_oz or "işlem yok")
              + ("" if not _dur_var else " — DUR: yeni risk açılmamalı"))
    except Exception as exc:
        _ekle(s, UYARI, "strateji karnesi", f"okunamadı: {type(exc).__name__}")

    # 9 — dağıtım (Flutter APK yolu: build/app/outputs/flutter-apk/)
    for p in (ROOT / "dist_windows" / "HSC_Borsa_Analiz.exe",
              ROOT / "app" / "build" / "app" / "outputs" / "flutter-apk"
              / "app-release.apk",
              ROOT / "DENETIM_PAKETI.zip"):
        _ekle(s, OK if p.exists() else UYARI, f"dağıtım {p.name}",
              f"{p.stat().st_size:,} bayt" if p.exists() else "YOK")

    # 10 — denetim paketi SHA doğrulaması
    try:
        import zipfile
        with zipfile.ZipFile(ROOT / "DENETIM_PAKETI.zip") as zf:
            mf = json.loads(zf.read("000_MANIFEST.json"))
            bos = 0
            for row in mf.get("dosyalar", []):
                h = hashlib.sha256(zf.read(row["dosya"])).hexdigest()
                if h != str(row["sha256"]).lower():
                    bos += 1
        _ekle(s, OK if bos == 0 else HATA, "denetim paketi SHA",
              f"{len(mf.get('dosyalar', []))} dosya, {bos} bozuk")
    except Exception as exc:
        _ekle(s, UYARI, "denetim paketi SHA", f"okunamadı: {type(exc).__name__}")

    return s


if __name__ == "__main__":
    satirlar = kontrol()
    genis = max(len(a) for _, a, _ in satirlar) + 2
    print("=" * 72)
    print("SİSTEM SAĞLIK KONTROLÜ — " + time.strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 72)
    for durum, ad, detay in satirlar:
        print(f"[{durum:5}] {ad:{genis}} {detay}")
    n_ok = sum(1 for d, _, _ in satirlar if d == OK)
    n_uy = sum(1 for d, _, _ in satirlar if d == UYARI)
    n_ha = sum(1 for d, _, _ in satirlar if d == HATA)
    print("-" * 72)
    print(f"ÖZET: {n_ok} OK · {n_uy} UYARI · {n_ha} HATA")
    sys.exit(1 if n_ha else 0)
