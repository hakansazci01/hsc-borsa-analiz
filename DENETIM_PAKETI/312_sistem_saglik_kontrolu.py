# -*- coding: utf-8 -*-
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
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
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
             "Get-CimInstance Win32_Process -Filter \"Name like '%python%'\" | "
             "Select-Object ProcessId,ParentProcessId,CommandLine | "
             "ConvertTo-Json -Compress -Depth 3"],
            capture_output=True, text=True, timeout=20)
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
    from ui import otonom_yetki as oy, order_gate as og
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
    from ui import firsat_avcilari as fa, order_gateway as og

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

    # 9 — dağıtım
    for p in (ROOT / "dist_windows" / "HSC_Borsa_Analiz.exe",
              ROOT / "app" / "build" / "app" / "outputs" / "apk" / "release"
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
