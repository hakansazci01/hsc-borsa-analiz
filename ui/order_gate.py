"""
MERKEZİ EMİR KAPISI — GERÇEK PARA EMİRLERİNİ VARSAYILAN OLARAK ENGELLER.

Bu modül projenin TEK emir kapısıdır. Tüm aracı kurum/borsa yazma istekleri
(ALIM, SATIM, İPTAL, değiştirme) buradan geçmek zorundadır. Aşağıdaki
kaynaklardan BİRİ açık değilse hiçbir emir ağa çıkmaz:

    1) config.yaml -> security.allow_real_orders: true
       VE ortam değişkeni HSC_ALLOW_REAL_ORDERS=YES (insan yolu)
    2) users/otonom_yetki.json -> makine tarafından kanıta bağlı arme edilmiş
       otonom yetki (ui/otonom_yetki.py; insan tıklaması YOK)

Üçüncü ve her zaman üstün otorite: kill-switch / HALT. Bunlar varsa hiçbir
yol emir geçirmez. Yalnızca okuma istekleri (bakiye, fiyat, mum, emir
sorgulama) serbesttir; sistem analiz/fiyat takibi yapmaya devam eder.

ÖNEMLİ: Bu dosya modül düzeyinde hiçbir ui.* modülünü import etmez — döngüsel
import yoktur. İmza denetimi (``ui.edge_sign``) ve denetim kaydı
(``ui.state_store``) FONKSİYON İÇİNDE lazy import edilir.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import time
from pathlib import Path
from typing import Any

import yaml

_log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
CONFIG_FILE = ROOT / "config.yaml"
# Edge kanıtı dosyası — ui/trial_ledger.py + Strateji laboratuvarı tarafından
# üretilir. YOKSA veya bozuksa FAIL-CLOSED (NO-GO) sayılır.
EDGE_FILE = ROOT / "users" / "edge_verdict.json"
# ::DEV — OTONOM YETKİ: kanıta bağlı öz-yetkilendirme dosyaları.
# ui/otonom_yetki.py yazar; burada yalnızca okunur (döngüsel import yok).
OTONOM_FILE = ROOT / "users" / "otonom_yetki.json"
OTONOM_DENETIM_FILE = ROOT / "users" / "otonom_denetim.json"
# ::DEV86 — kill-switch / HALT dosyaları (ui.kill_switch import EDİLMEZ; döngü yok).
KILL_FILE = ROOT / "users" / "KILL_SWITCH"
LEGACY_KILL_FILES = (ROOT / "users" / "STOP", ROOT / "users" / "TR_SCALPER_STOP")
HALT_FILE = ROOT / "users" / "HALT_STATE"
EDGE_THRESHOLDS = {
    "dsr_min": 0.95,
    "pbo_max": 0.10,
    "oos_expectancy_min": 0.0,
    "min_trades": 30,
    "max_drawdown_pct": 20.0,
}

# ::DEV233 — KULLANICI ONAYLI TEK EMIR.
# Varsayılan DEĞİŞMEZ: paper-only, edge şart, çift kilit. Yalnızca kullanıcının
# açık eylemi (ifade + risk onayları) bu tek kullanımlık izni armar.
# Kill-switch/HALT her zaman üstünlük sağlar; onay süresi dolmazsa geçersizdir.
_USER_ORDER: dict[str, Any] | None = None
USER_ORDER_MAX_TRY = 10000.0   # üst teknik tavan; kullanıcı limiti ayrıca uygulanır
USER_ORDER_TTL_SEC = 900.0


def arm_user_order(*, symbol: str, side: str, qty: float,
                   notional_try: float, phrase_ok: bool,
                   ack_ok: bool, user: str = "",
                   override_reason: str = "") -> tuple[bool, str]:
    """Kullanıcı onayıyla TEK emirlik izin. Kalıcı kilitleri değiştirmez.

    F1 — EDGE KAPISI ARTIK ATLANMIYOR:
      * AL (BUY): maliyet sonrası kanıt (edge GO) ZORUNLUDUR. Yalnızca
        kullanıcının açıkça verdiği ve kaydedilen `override_reason` bu kontrolü
        geçebilir (KULLANICI KARARI sayfası).
      * SAT (SELL): sermaye korumasıdır, edge'e BAĞLI DEĞİLDİR.
    """
    global _USER_ORDER
    if not phrase_ok or not ack_ok:
        return False, "Onay ifadesi veya risk onayları eksik"
    if side not in ("BUY", "SELL"):
        return False, "Yön yalnızca AL veya SAT olabilir"
    # F10 — sayısal kontroller: NaN/Inf/non-numeric arm-time RED.
    try:
        _qty = float(qty)
        _notional = float(notional_try)
    except (TypeError, ValueError):
        return False, "Miktar/tutar sayısal değil"
    if not math.isfinite(_qty) or not math.isfinite(_notional):
        return False, "Miktar/tutar sonlu sayı olmalı"
    if _qty <= 0 or _notional <= 0:
        return False, "Miktar geçersiz"
    qty = _qty
    notional_try = _notional
    # Satışta üst tavan UYGULANMAZ: büyüyen pozisyonun satışı engellenmesin.
    if side == "BUY" and notional_try > USER_ORDER_MAX_TRY:
        return False, f"Kullanıcı emir limiti aşıldı (≤ {USER_ORDER_MAX_TRY:.0f} ₺)"
    if trip_reason():
        return False, "Kill-switch / HALT aktif"
    edge_ok = edge_status()["go"]
    if side == "BUY" and not edge_ok:
        if not override_reason:
            return False, "GERÇEK ALIM ENGELLENDİ (edge kanıtı yok — verdict NO-GO)"
        # F5 — açık per-order NO-GO override yalnızca bilinen insan-kararı
        # etiketiyle; herhangi boş olmayan string kabul edilmez.
        if str(override_reason).strip() != "KULLANICI_KARARI":
            return False, ("GERÇEK ALIM ENGELLENDİ (NO-GO override yalnızca "
                           "açık KULLANICI_KARARI insan kararıyle; verdict NO-GO)")
    from ui import consent_guard

    token = consent_guard.issue(
        user=user, symbol=symbol, side=side, qty=qty,
        notional=notional_try, edge_ok=edge_ok,
        override_reason=override_reason, ttl=USER_ORDER_TTL_SEC)
    _USER_ORDER = {
        "symbol": str(symbol), "side": str(side), "qty": float(qty),
        "notional_try": float(notional_try), "user": str(user or ""),
        "edge_ok": bool(edge_ok), "override_reason": str(override_reason or ""),
        "token": token,
        "expires": time.time() + USER_ORDER_TTL_SEC,
    }
    return True, "Tek emir onaylandı (15 dk, tek kullanımlık, HMAC'li)"


def user_order_context() -> dict[str, Any] | None:
    return dict(_USER_ORDER) if _USER_ORDER else None


def clear_user_order() -> None:
    global _USER_ORDER
    _USER_ORDER = None

# Yazma/emir yolları. Bunlardan biri bir POST/PUT/DELETE/PATCH isteğinde
# görülürse emir sayılır ve kapı kontrolü uygulanır.
_ORDER_MARKERS = (
    "/orders", "/order", "/order/", "/orders/",
    "/open/v1/order", "/api/v3/order", "/v2/order",
)
# Para hareketi doğurabilecek DİĞER yollar — bunlar da çift kilit + edge ister.
_FUND_MARKERS = (
    "/withdraw", "/withdrawal", "/transfer", "/payout",
    "/payment", "/redeem", "/trade",
)
# Yazma yöntemiyle çağrılan ama SALT OKUMA/ABONELİK olan_endpoint'ler.
# Bunlar dışındaki tüm write istekleri DEFAULT-DENY.
_READONLY_WRITE_PATHS = (
    "/open/v1/user-listen-token", "/open/v1/stream", "/open/v1/user-stream",
)
_WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

BLOCK_MESSAGE = (
    "GERÇEK PARA EMİRİ ENGELLENDİ (paper-only): "
    "config.yaml -> security.allow_real_orders=false veya "
    "HSC_ALLOW_REAL_ORDERS=YES ortam değişkeni ayarlı değil."
)


def _config_canli() -> dict[str, Any]:
    """config.yaml'ı TEK yerde okur; hata/bozuk dosyada boş (KAPALI) döner."""
    try:
        data: Any = yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8")) or {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def canli_bayraklar(*, config: dict[str, Any] | None = None) -> dict[str, Any]:
    """P0-12 — canlı yetkiyi besleyen TÜM insan bayrakları (TEK okuyucu).

    İki grup, ikisi de kendi içinde ``VE`` (biri kapalı → o yol kapalı):
      * ``insan``    : security.allow_real_orders + HSC_ALLOW_REAL_ORDERS=YES
      * ``gateway``  : trading.live + trading.armed + BOT_LIVE_CONFIRM=1 + BOT_LIVE_ARM=1
    Grup içinde kısmi açıklık ``celiskiler`` listesine yazılır ve o yol KAPALI
    kalır (fail-closed: çelişkide kapalı kazanır). Başka hiçbir modül bu
    bayrakları doğrudan okumaz; karar ``ui.otonom_yetki.canli_yetki`` verir.
    """
    cfg = _config_canli()
    sec = cfg.get("security") or {}
    # Çağıran kendi okuduğu trading bölümünü verebilir (gateway.limits gibi);
    # aksi halde tek okuyucu config.yaml'dan alır.
    trading = dict(config) if isinstance(config, dict) else (cfg.get("trading") or {})
    if trading.get("_unreadable"):
        trading = {}
    env = {
        "allow_real_orders": os.environ.get("HSC_ALLOW_REAL_ORDERS", "") == "YES",
        "live_confirm": os.environ.get("BOT_LIVE_CONFIRM", "") == "1",
        "live_arm": os.environ.get("BOT_LIVE_ARM", "") == "1",
    }
    config = {
        "allow_real_orders": bool(sec.get("allow_real_orders", False)),
        "live": bool(trading.get("live", False)),
        "armed": bool(trading.get("armed", False)),
    }
    # Her kaynak kendi içinde VE: config tarafı ile ENV tarafı AYNI şeyi
    # söylemiyorsa çelişki vardır ve o yol KAPALI kalır (kapalı kazanır).
    insan_cfg = config["allow_real_orders"] is True
    insan_env = env["allow_real_orders"] is True
    gateway_cfg = bool(config["live"] and config["armed"])
    gateway_env = bool(env["live_confirm"] and env["live_arm"])
    insan = bool(insan_cfg and insan_env)
    gateway = bool(gateway_cfg and gateway_env)
    celiskiler: list[str] = []
    if insan_cfg != insan_env:
        celiskiler.append("insan: config=" + ("açık" if insan_cfg else "kapalı")
                          + " / ENV=" + ("açık" if insan_env else "kapalı")
                          + " → kapalı")
    if gateway_cfg != gateway_env:
        celiskiler.append("gateway: config=" + ("açık" if gateway_cfg else "kapalı")
                          + " / ENV=" + ("açık" if gateway_env else "kapalı")
                          + " → kapalı")
    onay = str(((cfg.get("live_trading") or {}).get("confirmation_phrase"))
               or "CANLI-EMIR-ONAYLIYORUM")
    return {"config": config, "env": env, "insan": insan, "gateway": gateway,
            "celiskiler": celiskiler, "onay_ifadesi": onay,
            "kaynak_dosya": "ui/order_gate.py:canli_bayraklar"}


def _config_flag() -> bool:
    """config.yaml içindeki güvenli anahtarı okur; hata varsa KAPALı kabul eder."""
    return bool(canli_bayraklar()["config"]["allow_real_orders"])


def canli_yetki() -> dict[str, Any]:
    """P0-12 — TEK canlı yetki kararı. Tüm yollar buradan geçer."""
    try:
        from ui import otonom_yetki

        return otonom_yetki.canli_yetki()
    except Exception as exc:
        return {"acik": False, "kaynak": None, "insan": False, "otonom": False,
                "gateway_insan": False,
                "celiskiler": [f"yetki okunamadı: {type(exc).__name__}"],
                "nedenler": ["fail-closed: yetki okunamadı"],
                "karar_dosya": "ui/order_gate.py:canli_yetki"}


def _dosya_sha(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def _otonom_state() -> dict[str, Any]:
    """Otonom yetki dosyasını oku (bozuk/eksik → boş = kapalı)."""
    try:
        value = json.loads(OTONOM_FILE.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _edge_data() -> dict[str, Any]:
    """edge_verdict.json içeriğini okur (bozuk/yok → boş = fail-closed)."""
    try:
        loaded = json.loads(EDGE_FILE.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, ValueError):
        return {}


def _edge_imza_denetimi(data: dict[str, Any]) -> list[str]:
    """P0-10 — kanıtın IMZASINI/şemasını/tazeliğini doğrular (fail-closed).

    Geçmezse gerekçe listesi döner: `go` alanı elle değiştirilmiş bir dosya
    kapıyı AÇAMAZ. Ret gerekçesi loglanır + state_store'a denetim kaydı yazılır.
    """
    try:
        from ui import edge_sign
    except Exception:
        return ["edge imza denetimi yapılamadı (ui.edge_sign yüklenemedi)"]
    gecerli, neden = edge_sign.dogrula(data)
    if gecerli:
        return []
    neden = neden or "bilinmeyen imza hatası"
    _log.warning("edge kanıtı imzası GEÇERSİZ — kapı KAPALI: %s", neden)
    try:
        from ui import state_store

        state_store.audit("EDGE_VERDICT_SIGNATURE", {"ok": False, "reason": neden})
    except Exception:
        pass
    return [f"edge kanıtı imzası geçersiz: {neden}"]


def otonom_armed() -> bool:
    """Otonom yetki ŞU AN geçerli mi? (P0-12: tek karar noktası)"""
    return bool(canli_yetki().get("otonom"))


def _otonom_kanit_denetimi(st: dict[str, Any]) -> tuple[bool, str]:
    """Yetki durumunun kanıt zincirini denetler (dosya okumaz, STATE alır).

    Dönen: (gecerli, neden). ``canli_yetki`` bunu TEK yetki kararı içinde
    çağırır; başka hiçbir yol kendi başına "armed" yorumu yapmaz.
    """
    if st.get("armed") is not True or str(st.get("verdict")) != "GO":
        return False, "armed/verdict geçersiz"
    try:
        if float(st.get("expires") or 0) <= time.time():
            return False, "süre doldu"
    except (TypeError, ValueError):
        return False, "süre okunamadı"
    kanit = str(st.get("edge_sha256") or "")
    if not (kanit and kanit == _dosya_sha(EDGE_FILE)):
        return False, "kanıt dosyası bağı (SHA256) tutmuyor"
    # Kademe C (kâr merkezli keşif) portföy denetimine BAĞLI DEĞİL; kendi
    # sembol kanıtı + kod sürümü + hash + TTL zinciriyle yetkilidir.
    if str(st.get("kademe") or "") == "C":
        try:
            from ui import trial_ledger

            ok = str(st.get("code_version") or "") == str(
                trial_ledger.code_version())
            if not ok:
                return False, "kod sürümü uyuşmuyor"
        except Exception:
            return False, "kod sürümü okunamadı"
        # F3 — Kademe C paper NO-GO + `paper_reason_codes` + `failed_criteria`
        # + `paper_go` + edge imza + paper checks'ten ayrı bağımsız doğrulama.
        data = _edge_data()
        if not data:
            return False, "edge kanıtı yok"
        paper_neden = _paper_nogo_gerekceleri(data)
        if paper_neden:
            return False, "Kademe C paper NO-GO: " + ", ".join(paper_neden)[:160]
        if _edge_imza_denetimi(data):
            return False, "edge kanıtı imzasız/geçersiz"
        paper_codes = data.get("paper_reason_codes")
        if isinstance(paper_codes, list) and paper_codes:
            return False, "Kademe C paper_reason_codes dolu"
        return True, ""
    # A/B için makine denetimi zorunlu: edge dosyası + 24 saat tazelik + kod.
    data = _edge_data()
    if not data:
        return False, "edge kanıtı yok"
    if _edge_imza_denetimi(data):
        return False, "edge kanıtı imzasız/geçersiz"
    if not _makine_denetim_gecti(data):
        return False, "makine denetimi geçmedi"
    return True, ""


def _makine_denetim_gecti(data: dict[str, Any]) -> bool:
    """İnsan imzası yerine geçen MAKİNE denetimi — kanıta hash ile bağlı.

    Yetki yalnızca `users/otonom_denetim.json` bu edge dosyasının tam
    SHA256'sı için `ok:true` ürettiyse ve 24 saatten taze ise kabul edilir.
    """
    try:
        st = json.loads(OTONOM_DENETIM_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    if not isinstance(st, dict) or st.get("ok") is not True:
        return False
    # G2 — denetim dosyası HMAC imzalı olmalı; elle yazılan `ok:true` geçmez.
    try:
        from ui import yetki_sign

        imza_ok, imza_neden = yetki_sign.dogrula(st)
    except Exception as exc:
        imza_ok, imza_neden = False, f"imza denetimi yapılamadı ({type(exc).__name__})"
    if not imza_ok:
        _log.warning("makine denetimi imzası GEÇERSİZ — kapı KAPALI: %s",
                     imza_neden or "bilinmeyen")
        return False
    try:
        if float(st.get("ts") or 0) <= 0:
            return False
        if abs(time.time() - float(st["ts"])) > 24 * 3600:
            return False
    except (TypeError, ValueError):
        return False
    if str(st.get("edge_sha256") or "") != _dosya_sha(EDGE_FILE):
        return False
    if not data.get("code_version"):
        return False
    return str(st.get("code_version") or "") == str(data.get("code_version"))


def allow_real_orders() -> bool:
    """P0-12 — gerçek emir yetkisi: TEK karar fonksiyonundan."""
    return bool(canli_yetki().get("acik"))


def insan_kilidi() -> bool:
    """İnsan çift kilidi (config + ortam) — TEK bayrak okuyucusundan."""
    return bool(canli_bayraklar()["insan"])


def is_order_request(method: str, path: str) -> bool:
    """Bu istek para hareketi doğurabilir mi? (writes + fund/order marker)"""
    if str(method or "").upper() not in _WRITE_METHODS:
        return False
    value = str(path or "")
    return any(m in value for m in (_ORDER_MARKERS + _FUND_MARKERS))


def trip_reason() -> str:
    """Kill-switch veya aktif HALT varsa neden döner; yoksa ''.

    Bozuk/okunamayan HALT_STATE fail-closed sayılır (yazma emirleri bloklu).
    """
    for p in (KILL_FILE,) + LEGACY_KILL_FILES:
        try:
            if p.exists():
                return "kill_switch"
        except OSError:
            return "kill_switch"
    try:
        if not HALT_FILE.exists():
            return ""
        data = json.loads(HALT_FILE.read_text(encoding="utf-8"))
        # F9 — varsayılan eksik/bozuk `until`, NaN/Inf, `{}`, `null`, invalid
        # numeric FAIL-CLOSED. Geçerli sayısal `until` + süre dolmuş ise kapalı.
        if not isinstance(data, dict):
            return "halt_state_okunamadı"
        if "until" not in data:
            return "halt_state_okunamadı"
        until_raw = data.get("until")
        if until_raw is None:
            return "halt_state_okunamadı"
        until = float(until_raw)
        if not math.isfinite(until):
            return "halt_state_okunamadı"
        if until > time.time():
            return "halt:" + str(data.get("reason") or "")
    except Exception:
        return "halt_state_okunamadı"
    return ""


def guard(method: str, path: str,
          *, intent: dict[str, Any] | None = None) -> tuple[bool, str]:
    """Tek kontrol noktası. (izin_verildi, engel_nedeni) döndürür.

    - GET/HEAD okuma istekleri serbesttir.
    - Bilinen salt-okuma POST'ları (WS abonelik token'ı) serbesttir.
    - EmIR/PARA yazma istekleri iki anahtar + edge kanıtı ister.
    - Diğer TÜM yazma istekleri DEFAULT-DENY (fail-closed).
    - `intent` verilirse onay token'ının sembol/yön/miktar eşleşmesi de
      doğrulanır (0=AL, 1=SAT — tr_scalper gösterimi).
    """
    if str(method or "").upper() not in _WRITE_METHODS:
        return True, ""
    value = str(path or "")
    if not is_order_request(method, path):
        if any(p in value for p in _READONLY_WRITE_PATHS):
            return True, ""
        return False, "BİLİNMEYEN YAZMA ENDPOINT'İ ENGELLENDİ (default-deny): " + value[:120]
    # İki kilit + edge'den ÖNCE tek otorite: insan açmış kill-switch / HALT.
    trip = trip_reason()
    if trip:
        return False, f"GERÇEK PARA EMİRİ ENGELLENDİ ({trip}) — elle kaldırılmalı"
    # KULLANICI ONAYLI TEK EMIR: HMAC'li token zorunlu; süre, alan eşleşmesi
    # ve tek kullanımlık nonce doğrulanır. Edge politikası token'da taşınır.
    if _USER_ORDER is not None:
        if float(_USER_ORDER.get("expires", 0)) > time.time() and not _USER_ORDER.get("used"):
            tok = _USER_ORDER.get("token")
            if tok is not None:
                from ui import consent_guard

                # F1/G1 — TOKEN NİYETE BAĞLI: sembol + yön + miktar birlikte
                # doğrulanmadan onay GEÇERSİZ. Niyet eksikse fail-closed'dur;
                # bir SELL onayı başka sembolde ALIM yetkilendiremez.
                if (not isinstance(intent, dict)
                        or intent.get("symbol") is None
                        or intent.get("side") is None
                        or intent.get("qty") is None):
                    clear_user_order()
                    return False, "ONAY TOKENI GEÇERSİZ (emir niyeti eksik — fail-closed)"
                exp_symbol = str(intent.get("symbol"))
                try:
                    exp_side = "BUY" if int(intent["side"]) == 0 else "SELL"
                except (TypeError, ValueError):
                    clear_user_order()
                    return False, "ONAY TOKENI GEÇERSİZ (yön okunamadı)"
                try:
                    exp_qty = float(intent["qty"])
                except (TypeError, ValueError):
                    clear_user_order()
                    return False, "ONAY TOKENI GEÇERSİZ (miktar okunamadı)"
                if not consent_guard.check(
                        tok, user=_USER_ORDER.get("user") or None,
                        symbol=exp_symbol, side=exp_side, qty=exp_qty):
                    clear_user_order()
                    return False, "ONAY TOKENI GEÇERSİZ (imza/süre/alan eşleşmedi)"
                if not consent_guard.consume(tok, reason=value[:120]):
                    clear_user_order()
                    return False, "ONAY TOKENI ZATEN KULLANILDI (çift emir engellendi)"
            else:
                # Token yoksa onay GEÇERSİZ: fail-closed.
                clear_user_order()
                return False, "ONAY TOKENI YOK (fail-closed)"
            _USER_ORDER["used"] = True
            return True, "KULLANICI ONAYLI TEK EMIR (HMAC'li)"
        clear_user_order()
    if not allow_real_orders():
        return False, BLOCK_MESSAGE
    # İki kilit açık olsa BİLE maliyet sonrası edge kanıtı şart.
    edge_ok, edge_why = edge_gate()
    if not edge_ok:
        return False, "GERÇEK PARA EMİRİ ENGELLENDİ (edge kanıtı yok): " + edge_why
    return True, ""


def event_blackout_durumu() -> dict[str, Any]:
    """P0-11 — panel/karar ekranı için olay blackout verisi (fail-closed)."""
    try:
        from ui import event_risk

        return event_risk.blackout()
    except Exception as exc:
        return {"durum": "unavailable", "yeni_giris_engelli": True,
                "kod": "event_data_unavailable", "olay": None,
                "kalan_dk": None, "sonraki": None, "pencere_dk": 0,
                "veri": "okunamadi",
                "mesaj": f"olay verisi okunamadı ({type(exc).__name__}: {exc})"}


def status() -> dict[str, Any]:
    """Panel/denetim için görünür durum."""
    edge = edge_status()
    trip = trip_reason()
    human = insan_kilidi()
    otonom_st = _otonom_state()
    otonom = otonom_armed()
    # İnsan yolunda edge kanıtı şart. Otonom yolda yetki kendi kanıt/maliyet
    # kapılarını taşır (ui/otonom_yetki.py); burada yalnızca kill/HALT üstündür.
    real = not trip and (otonom or (human and edge["go"]))
    kaynak = ("otonom" if otonom else "insan" if human else "kapalı")
    return {
        "paper_only": not allow_real_orders(),
        "config_flag": _config_flag(),
        "env_flag": os.environ.get("HSC_ALLOW_REAL_ORDERS", "") == "YES",
        "edge_go": edge["go"],
        "kill_switch": trip or False,
        "message": BLOCK_MESSAGE,
        # ::DEV170 REVİZYON — sabit değil, GERÇEK kapı durumundan türetilir.
        "live_allowed": real,
        "go": real,
        "verdict": "GO" if real else "NO-GO",
        "kaynak": kaynak,
        # P0-11 — olay blackout'u: girişler engelli mi, sonraki olay ne zaman?
        "event_blackout": event_blackout_durumu(),
        "otonom": {
            "armed": otonom,
            "verdict": otonom_st.get("verdict") if otonom else "NO-GO",
            "kademe": otonom_st.get("kademe") if otonom else "KAPALI",
            "sembol": otonom_st.get("sembol") if otonom else None,
            "expires": otonom_st.get("expires"),
            "son_kontrol": otonom_st.get("last_check_iso"),
        },
    }


def _paper_nogo_gerekceleri(data: dict[str, Any]) -> list[str]:
    """F3/F4 — paper NO-GO kanıtı: paper_reason_codes/paper_go/failed_criteria.

    Boş/eksik `paper_reason_codes` + `paper_go` + temiz `failed_criteria`
    üçü birden olmadan Kademe C + order_gate akışı kapalı. Bozuk tipler
    fail-closed sayılır. Dönüş boş liste = paper tarafında NO-GO kaydı yok.
    """
    nedenler: list[str] = []
    paper_codes = data.get("paper_reason_codes")
    if isinstance(paper_codes, list):
        nedenler.extend(str(x) for x in paper_codes if str(x))
    elif paper_codes:
        nedenler.append(str(paper_codes))
    if data.get("paper_go") is not True:
        nedenler.append("paper_go_NO_GO")
    ihlal = data.get("failed_criteria")
    if isinstance(ihlal, list):
        if ihlal:
            nedenler.append("failed_criteria_non_empty")
    elif ihlal:
        nedenler.append("failed_criteria_invalid")
    return nedenler


def edge_status() -> dict[str, Any]:
    """Edge kanıtı durumunu okur. Eksik/bozuk/herhangi eşik failing = NO-GO."""
    reasons: list[str] = []
    data: dict[str, Any] = {}
    try:
        loaded = json.loads(EDGE_FILE.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            data = loaded
        else:
            reasons.append("edge_verdict.json geçersiz format")
    except Exception:
        reasons.append("edge_verdict.json YOK — maliyet sonrası kanıt üretilmedi")

    # P0-10 — ÖNCE imza/şema/tazelik; geçmezse `go=true` olsa bile kapı KAPALI.
    if data:
        reasons.extend(_edge_imza_denetimi(data))

    # P0-1 — MUAFİYET YOK: `go` + `human_audit_ok` + boş `failed_criteria` +
    # `paper_go` alanlarının dördü birlikte dolu olsa BİLE DSR/PBO/OOS/maxDD
    # testleri zorunludur. Bu dört alan tek başına kapıyı AÇAMAZ; aşağıdaki
    # eşik döngüsü her zaman çalışır ve her eksik test gerekçe üretir.
    if data and data.get("go") is not True:
        reasons.append("edge verdict GO değil")
    # ::DEV180 — edge_verdict.json düz bir dosya; `go` alanı tek başına
    # değiştirilebilir. Kendi kanıt alanlarıyla tutarlı OLMAK ZORUNDA.
    if data:
        failed = data.get("failed_criteria")
        if not isinstance(failed, list):
            reasons.append("verdict failed_criteria listesi geçersiz/boş değil")
        elif failed:
            reasons.append("verdict kendi failed_criteria listesiyle çelişiyor")
        if data.get("paper_go") is not True:
            reasons.append("paper-forward kanıtı GO değil")
        # F4 — paper NO-GO gerekçeleri doluysa (paper_reason_codes) kapı KAPALI.
        paper_codes = data.get("paper_reason_codes")
        if isinstance(paper_codes, list):
            _paper_neden = [str(x) for x in paper_codes if str(x)]
        elif paper_codes:
            _paper_neden = [str(paper_codes)]
        else:
            _paper_neden = []
        if _paper_neden:
            reasons.append("paper NO-GO: " + ", ".join(_paper_neden)[:160])
        # ::DEV — OTONOM: insan imzası yerine, aynı kanıt dosyasının SHA256'sına
        # bağlı MAKİNE denetimi kabul edilir (ui/otonom_yetki.makine_denetimi).
        if not (data.get("human_audit_ok") is True
                or _makine_denetim_gecti(data)):
            reasons.append("insan denetimi yok — makine denetimi de onaylamadı")
    measured_keys = {
        "dsr_min": "dsr", "pbo_max": "pbo",
        "oos_expectancy_min": "oos_expectancy",
        "min_trades": "trades", "max_drawdown_pct": "max_drawdown_pct",
    }
    for key, limit in EDGE_THRESHOLDS.items():
        label = {
            "dsr_min": "DSR", "pbo_max": "PBO",
            "oos_expectancy_min": "OOS net expectancy",
            "min_trades": "işlem sayısı", "max_drawdown_pct": "maks drawdown",
        }[key]
        value = data.get(measured_keys[key])
        try:
            v = float(value)
        except (TypeError, ValueError):
            reasons.append(f"{label} eksik/geçersiz")
            continue
        # NaN/Inf json.loads ile gelebilir; TÜM karşılaştırmalar True/False döndürür.
        if not math.isfinite(v):
            reasons.append(f"{label} sonlu değil (NaN/Inf) — fail-closed")
            continue
        if key.endswith("_min"):
            if key == "oos_expectancy_min":
                # F4 — OOS strictly `oos_expectancy > limit`.
                if v <= limit:
                    reasons.append(f"{label} {v:.3f} ≤ {limit} eşiği")
            elif v < limit:
                reasons.append(f"{label} {v:.3f} < {limit} eşiği")
        elif key.endswith("_max"):
            # compute_verdict ile aynı sınır davranışı: >= limit RED.
            if v >= limit:
                reasons.append(f"{label} {v:.3f} ≥ {limit} eşiği")
            if key == "pbo_max" and (v < 0 or v > 1):
                reasons.append(f"{label} {v:.3f} sınır dışı [0,1]")
        elif key == "min_trades":
            if v < limit or v != float(int(v)):
                reasons.append(f"{label} {int(v)} < {int(limit)} eşiği"
                               if v < limit else f"{label} {v} tam sayı değil")
        elif key == "max_drawdown_pct" and abs(v) > limit:
            reasons.append(f"{label} %{abs(v):.1f} > %{limit:.0f} eşiği")

    # Kanıt tazeliği ve izlenebilirlik — eski verdict asla kalıcı GO vermez.
    try:
        import datetime as _dt

        ts = _dt.datetime.fromisoformat(str(data.get("measured_at", "")))
        # ::DEV179 — saat dilimi bilgisiyle gelen damgalar da doğru okunur;
        # karşılaştırma aynı tz bilgisiyle yapılmazsa TypeError → yanlış RED.
        now = _dt.datetime.now(ts.tzinfo) if ts.tzinfo is not None \
            else _dt.datetime.now()
        age_h = (now - ts).total_seconds() / 3600
        if age_h < -1.0:  # ::DEV179 gelecek tarihli kanıt asla taze sayılmaz
            reasons.append("edge kanıtı gelecek tarihli — fail-closed")
        elif age_h > 168:  # 7 gün
            reasons.append(f"edge kanıtı {age_h:.0f} saat önce — bayat")
    except Exception:
        reasons.append("measured_at eksik/geçersiz")
    if not data.get("code_version"):
        reasons.append("code_version eksik — hangi kodla üretildiği belirsiz")

    if reasons:
        _log.warning("edge kapısı KAPALI (fail-closed): %s", "; ".join(reasons))

    return {
        "go": not reasons,
        "reasons": reasons,
        "thresholds": dict(EDGE_THRESHOLDS),
        "data": data,
    }


def edge_gate() -> tuple[bool, str]:
    """Emir öncesi EDGE kontrolü: kanıt yoksa NO-GO (fail-closed)."""
    st = edge_status()
    if st["go"]:
        return True, "edge kanıtı var ✅"
    return False, "EDGE YOK: " + "; ".join(st["reasons"][:4])
