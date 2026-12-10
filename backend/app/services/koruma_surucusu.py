"""P0-27 — SÜREÇTEN BAĞIMSIZ KORUMA SÜRÜCÜSÜ.

Sorun: `ui.oco.bacak_doldu`, `ui.oco.status`, `ui.emir_defteri.mutabakat`
çağrıları yalnız panel/tarayıcı döngüsünden tetikleniyordu; süreç çökerse
koruma izlemesi duruyordu.

Bu modül tek turu ayrı süreçte (cron/zamanlayıcı) çalıştırır; çökme sonrası
ilk turda BORSA durumunu okur, yerel kayıt ile uyuşmazsa BORSAYI doğru kabul
eder, yerel kaydı düzeltir ve farkı `ui.audit_log`a yazar.

Borsa okuma yolu: deprecated/doğrulanmamış bir uç UYDURULMAZ. Çağıran
`borsa_acik_emirler(symbol) -> set[order_id] | None` ve
`bacak_sorgu(order_id) -> {"durum": "dolduruldu"|"acik"|"yok"|"hata"}`
fonksiyonlarını verir. Verilmezse sürücü bunu raporda `borsa_okunamadi`
olarak yazar ve yerel kayda DOKUNMAZ (fail-safe).

Kullanım (ayrı süreç):
    PYTHONPATH="backend;." python -m app.services.koruma_surucusu --tek-tur
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from pathlib import Path
from typing import Any, Callable

_log = logging.getLogger(__name__)

STATE = Path(__file__).resolve().parents[3] / "users" / "koruma_surucusu.json"
KOD_BORSA_OKUNAMADI = "borsa_okunamadi"


def _denetim(olay: str, veri: dict[str, Any]) -> None:
    """Uyuşmazlık/karar izi — `ui.audit_log` (panel denetim defteri)."""
    try:
        from ui import audit_log

        audit_log.append("system", olay, {
            "decision": "KORUMA", "gate": olay.lower(), "code": olay.lower(),
            "reason": str(veri.get("neden") or veri.get("sebep") or "")[:120],
            "source": "app.services.koruma_surucusu",
            "symbol": str(veri.get("symbol") or ""),
            "idempotency_key": "koruma:" + str(veri.get("anahtar")
                                               or veri.get("key") or ""),
        })
    except Exception:
        return


def _durum_yaz(veri: dict[str, Any]) -> None:
    try:
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(veri, ensure_ascii=False, indent=2),
                         encoding="utf-8")
    except OSError:
        return


def durum() -> dict[str, Any]:
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "reason_code": "durum_yok", "tur": 0}


# ------------------------------------------------------------------ toparlama
def toparla(*, sembol: str | None = None,
            borsa_acik_emirler: Callable[[str], set[str] | None] | None = None,
            bacak_sorgu: Callable[[str], dict[str, Any]] | None = None,
            state_path: Any = None) -> dict[str, Any]:
    """Borsa ile yerel bracket kaydını karşılaştır; BORSA doğrudur."""
    from ui import oco

    acik = oco.acik_bracketler(sembol, state_path)
    rapor: dict[str, Any] = {"ok": True, "bracket": len(acik),
                             "duzeltilen": 0, "dolan": 0,
                             "borsa_okunamadi": 0, "ayrinti": []}
    for anahtar, kayit in acik.items():
        sym = str(kayit.get("symbol") or "")
        if str(kayit.get("mod") or "") != oco.MOD_BORSA:
            continue                       # yerel mod borsada emir tutmaz
        bacaklar = [b for b in (kayit.get("bacaklar") or [])
                    if b.get("order_id") not in (None, "")]
        if not bacaklar:
            continue
        durumlar: list[str] = []
        for bacak in bacaklar:
            cevap = None
            if bacak_sorgu is not None:
                try:
                    cevap = bacak_sorgu(str(bacak["order_id"])) or {}
                except Exception:
                    cevap = {"durum": "hata"}
            durumlar.append(str((cevap or {}).get("durum") or "bilinmiyor"))
        if "dolduruldu" in durumlar:
            taraf = bacaklar[durumlar.index("dolduruldu")].get("taraf") or "hedef"
            oco.bacak_doldu(anahtar, taraf=taraf, state_path=state_path)
            rapor["dolan"] += 1
            _denetim("KORUMA_BACAK_DOLDU", {"anahtar": anahtar, "symbol": sym,
                                            "neden": taraf})
            rapor["ayrinti"].append({"anahtar": anahtar, "karar": "doldu",
                                     "taraf": taraf})
            continue
        # Borsadaki emir listesi ile yerel bacak kimlikleri kesişiyor mu?
        borsa = None
        if borsa_acik_emirler is not None:
            try:
                borsa = borsa_acik_emirler(sym)
            except Exception:
                borsa = None
        if borsa is None:
            rapor["borsa_okunamadi"] += 1
            rapor["ayrinti"].append({"anahtar": anahtar,
                                     "karar": KOD_BORSA_OKUNAMADI})
            continue
        yerel = {str(b.get("order_id")) for b in bacaklar}
        if yerel & {str(x) for x in borsa}:
            rapor["ayrinti"].append({"anahtar": anahtar, "karar": "uyumlu"})
            continue
        # Borsada yok, doldurulmuş da değil → BORSA doğru: yerel kayıt düzelt.
        oco.bracket_iptal(anahtar, reason="borsa_toparlama",
                          cancel_fn=lambda *a, **k: {"ok": True},
                          state_path=state_path)
        rapor["duzeltilen"] += 1
        _denetim("KORUMA_UYUMSUZ", {
            "anahtar": anahtar, "symbol": sym,
            "neden": "borsada acik emir yok, yerel kayit acikti",
            "yerel": sorted(yerel), "borsa": sorted(str(x) for x in borsa)})
        rapor["ayrinti"].append({"anahtar": anahtar, "karar": "duzeltildi"})
    return rapor


# ------------------------------------------------------------------ tek tur
def tek_tur(*, sembol: str | None = None, fiyat: Any = None,
            borsa_acik_emirler: Callable[[str], set[str] | None] | None = None,
            bacak_sorgu: Callable[[str], dict[str, Any]] | None = None,
            emir_sorgu: Callable[[str, str], dict[str, Any]] | None = None,
            kontrol_fn: Callable[..., Any] | None = None,
            state_path: Any = None, simdi: float | None = None) -> dict[str, Any]:
    """Bir koruma turu: toparla + bacak kontrolü + niyet mutabakatı."""
    tur = int(durum().get("tur") or 0) + 1
    rapor: dict[str, Any] = {"ok": True, "tur": tur,
                             "at": round(simdi if simdi is not None else time.time(), 3)}
    rapor["toparlama"] = toparla(sembol=sembol,
                                 borsa_acik_emirler=borsa_acik_emirler,
                                 bacak_sorgu=bacak_sorgu, state_path=state_path)

    if fiyat is not None and sembol:
        try:
            from ui import oco

            rapor["yerel_izleme"] = (kontrol_fn or oco.kontrol)(sembol, fiyat,
                                                              state_path=state_path)
        except Exception as exc:
            rapor["yerel_izleme"] = {"ok": False,
                                     "reason_code": type(exc).__name__}

    if emir_sorgu is not None:
        try:
            from ui import emir_defteri

            rapor["mutabakat"] = emir_defteri.mutabakat(emir_sorgu,
                                                       path=state_path)
        except Exception as exc:
            rapor["mutabakat"] = {"ok": False,
                                  "reason_code": type(exc).__name__}
    else:
        rapor["mutabakat"] = {"ok": True, "atlandi": "emir_sorgu yok"}

    _durum_yaz({**rapor, "ok": True})
    return rapor


def baslat(*, aralik_sn: float = 30.0, tek_tur_sn: int = 1,
           dur: Callable[[], bool] | None = None, **kw: Any) -> dict[str, Any]:
    """Sürücü döngüsü: BAŞLANGIÇTA BİR KEZ toparla, sonra aralıkla tekrar et."""
    ilk = tek_tur(**kw)          # çökme sonrası ilk tur = borsadan toparlama
    turlar = [ilk]
    while dur is None or not dur():
        if len(turlar) >= tek_tur_sn:
            break
        time.sleep(max(float(aralik_sn), 0.0))
        turlar.append(tek_tur(**kw))
    return {"ok": True, "tur_sayisi": len(turlar), "ilk": ilk,
            "son": turlar[-1]}


# --------------------------------------------------- giriş + stop (fail-closed)
def koruma_ile_ac(*, giris_fn: Callable[[], dict[str, Any]],
                  bracket_fn: Callable[[], dict[str, Any]],
                  kapat_fn: Callable[[str], dict[str, Any]],
                  simdi: float | None = None) -> dict[str, Any]:
    """Pozisyonu aç, stop borsaya gitsin; bracket reddedilirse poziyonu KAPAT.

    Gerekçe: borsa OCO'yu reddediyorsa pozisyon korumasız kalır. Fail-closed
    seçildi: korumasız pozisyon tutulmaz, hemen piyasa emriyle kapatılır ve
    olay denetime yazılır.
    """
    giris = giris_fn() or {}
    if not giris.get("ok"):
        return {"ok": False, "reason_code": "giris_basarisiz", "giris": giris}
    bracket = bracket_fn() or {}
    if bracket.get("ok"):
        return {"ok": True, "reason_code": "stop_borsada", "giris": giris,
                "bracket": bracket}
    kapatma = kapat_fn(str(bracket.get("reason_code") or "bracket_olusturulamadi")) or {}
    _denetim("KORUMA_YOK_KAPATILDI", {
        "symbol": str(giris.get("symbol") or ""),
        "neden": f"bracket_red: {bracket.get('reason_code')}",
        "sebep": str(simdi if simdi is not None else time.time())})
    return {"ok": False, "reason_code": "stop_reddedildi_kapatildi",
            "giris": giris, "bracket": bracket, "kapatma": kapatma}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="P0-27 koruma sürücüsü (tek tur)")
    ap.add_argument("--tek-tur", action="store_true")
    ap.add_argument("--aralik", type=float, default=30.0)
    ap.add_argument("--tur", type=int, default=1)
    ns = ap.parse_args(argv)
    if ns.tek_tur:
        rapor = tek_tur()
        print(json.dumps(rapor, ensure_ascii=False, indent=2)[:2000])
        return 0
    rapor = baslat(aralik_sn=ns.aralik, tek_tur_sn=max(ns.tur, 1))
    print(json.dumps(rapor["son"], ensure_ascii=False, indent=2)[:2000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
