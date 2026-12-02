# -*- coding: utf-8 -*-
"""::DEV244 — ACİL "HERŞEYİ SAT / TRY'YE GEÇ" + 72s DENETİM RAPORU.

Kullanıcı: "bir anda hepsini satıp Türk lirasına geçebileceğim düğme,
72 saatte bir inceleme raporu ve kâr/zarar panosu istiyorum."

Acil işlem YALNIZCA kullanıcının açık eylemiyle çalışır (düğme + ifade).
Sistem kendi başına bu düğmeye basmaz. Her adım denetim defterine yazılır.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from ui import (auth, binance_tr_bot as bt, bnb_public_data,
                kullanici_emir as ke, kill_switch, order_gate,
                public_klines, tr_scalper)

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "users" / "acil_islem_ledger.jsonl"
PHRASE = "ACİL-SAT"


def _yaz(row: dict[str, Any]) -> dict[str, Any]:
    payload = dict(row)
    payload["ts"] = time.time()
    try:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError:
        pass
    return payload


def _fiyat(asset: str) -> float:
    try:
        oran = float(bnb_public_data.usdtry())
        satirlar = public_klines.fetch(f"{asset}USDT", "1h", total=2)
        return float(satirlar[-1][4]) * oran if satirlar else 0.0
    except Exception:
        return 0.0


def emergency_flat(user: str, *, confirm: bool, phrase: str,
                   min_try: float = 1.0) -> dict[str, Any]:
    """Tüm satılabilir varlıkları satıp TRY'ye geç, sonra kilitle."""
    if not confirm or str(phrase).strip().upper() != PHRASE:
        return {"ok": False, "reason": "Acil onay/exphrase eksik",
                "verdict": "NO-GO"}
    try:
        ok, data = bt._request("/open/v1/account/spot", signed=True)
        varliklar = ((data.get("data") or {}).get("accountAssets")
                     if ok and isinstance(data, dict) else []) or []
    except Exception as exc:
        return {"ok": False, "reason": f"Hesap okunamadı: {type(exc).__name__}",
                "verdict": "NO-GO"}
    sonuclar: list[dict[str, Any]] = []
    try:
        for a in varliklar:
            ad = str(a.get("asset"))
            miktar = float(a.get("free") or 0)
            if ad == "TRY" or miktar <= 0:
                continue
            fiyat = _fiyat(ad)
            deger = miktar * fiyat
            if fiyat <= 0 or deger < float(min_try):
                sonuclar.append({"varlik": ad, "ok": False,
                                 "reason": "fiyat yok / çok küçük bakiye"})
                continue
            try:
                order_gate.arm_user_order(
                    symbol=f"{ad}_TRY", side="SELL", qty=miktar,
                    notional_try=deger, phrase_ok=True, ack_ok=True)
                r = tr_scalper._order(f"{ad}_TRY", 1, miktar)  # 1=SAT
            except Exception as exc:
                r = {"ok": False, "reason": type(exc).__name__}
            sonuclar.append({"varlik": ad, "miktar": miktar,
                             "fiyat": fiyat, "ok": bool(r.get("ok")),
                             "reason": str(r.get("reason", ""))[:160]})
            _yaz({"event": "ACIL_SAT", "user": user, **sonuclar[-1]})
    finally:
        # Emirdən sonra TÜM yolları kapat: yeni alım/satım yok.
        try:
            kill_switch.engage("emergency_flat", actor=user)
        except Exception:
            pass
        try:
            ke.disarm_auto(user)
        except Exception:
            pass
        _yaz({"event": "ACIL_KILIT", "user": user,
              "kill_switch": kill_switch.is_active()})
    return {"ok": True, "sonuclar": sonuclar,
            "kill_switch": kill_switch.is_active(),
            "order_sent": any(x.get("ok") for x in sonuclar),
            "verdict": "NO-GO", "live_allowed": False}


def kar_zarar(user: str) -> dict[str, Any]:
    """Gerçek emir defteri + kağıt defterden K/Z panosu."""
    def _oku(path: Path) -> list[dict[str, Any]]:
        try:
            return [json.loads(x) for x in
                    path.read_text(encoding="utf-8").splitlines() if x.strip()]
        except (OSError, ValueError):
            return []

    gercek = _oku(auth.user_dir(user) / ke.ORDERS_FILE) if hasattr(ke, "ORDERS_FILE") else []
    gercek += _oku(ROOT / "users" / "kullanici_emirler.jsonl")
    acil = _oku(LEDGER)
    kagit = _oku(ROOT / "users" / "olasilik_motor_ledger.jsonl")
    satis = [r for r in gercek if str(r.get("decision", "")).upper() == "SAT"]
    return {"ok": True,
            "gercek_emir": len(gercek), "gercek_satis": len(satis),
            "acil_emir": sum(1 for r in acil if r.get("event") == "ACIL_SAT"),
            "kagit_islem": len(kagit),
            "kagit_net_pct": round(float(sum(float(r.get("net_pct", 0))
                                              for r in kagit)), 4),
            "kill_switch": kill_switch.is_active(),
            "verdict": "NO-GO", "live_allowed": False}


def rapor_72s(user: str) -> dict[str, Any]:
    """72 saatlik inceleme özeti: durum, kanıt, K/Z, öneri."""
    kz = kar_zarar(user)
    gate = order_gate.status()
    return {"ok": True, "olusturma": time.time(),
            "kart": kz, "kapı": {x: gate.get(x) for x in
                                ("paper_only", "live_allowed", "edge_go", "verdict")},
            "oneri": ("Denetim gerekli: gerçek net kâr kanıtı yok, "
                      "kill-switch açık" if kill_switch.is_active() else
                      "Kanıt eşikleri kontrol edilmeli; acele emir yok"),
            "verdict": "NO-GO", "go": False}
