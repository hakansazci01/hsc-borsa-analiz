"""FCM HTTP v1 push gönderici (opsiyonel).

Mobil uygulamaya bildirim göndermek için Firebase servis hesabı gerekir:
``users/fcm_service_account.json`` (git dışı). Dosya yoksa özellik sessizce
kapalıdır (fail-soft) — uygulama çalışmaya devam eder.

Akış:
1. Servis hesabıyla RS256 imzalı JWT üret (scope: firebase.messaging).
2. JWT'yi OAuth2 token ucunda erişim token'ıyla değiştir.
3. ``projects/<project_id>/messages:send`` ucuna bildirimi gönder.

Ağ YALNIZCA gönderim sırasında; anahtar hiçbir çıktıya yazılmaz. Emir üretmez.
"""
from __future__ import annotations

import base64
import json
import pathlib
import time
import urllib.parse
import urllib.request
from typing import Any, Callable

ROOT = pathlib.Path(__file__).resolve().parents[3]
HESAP_DOSYA = ROOT / "users" / "fcm_service_account.json"
KAPSAM = "https://www.googleapis.com/auth/firebase.messaging"
TOKEN_URL = "https://oauth2.googleapis.com/token"
Opener = Callable[..., Any]


def _b64(veri: bytes) -> str:
    return base64.urlsafe_b64encode(veri).rstrip(b"=").decode("ascii")


def hesap() -> dict[str, Any] | None:
    """Servis hesabı bilgileri; dosya yok/bozuksa None (fail-soft)."""
    try:
        d = json.loads(pathlib.Path(HESAP_DOSYA).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(d, dict) or not d.get("client_email") or not d.get("private_key"):
        return None
    return d


def hazir() -> bool:
    return hesap() is not None


def _jwt(hesap_: dict[str, Any], *, simdi: float | None = None) -> str:
    an = int(simdi if simdi is not None else time.time())
    baslik = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    govde = _b64(json.dumps({
        "iss": hesap_["client_email"], "scope": KAPSAM, "aud": TOKEN_URL,
        "iat": an, "exp": an + 3600,
    }).encode())
    imzalanacak = f"{baslik}.{govde}".encode()
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding

    anahtar = serialization.load_pem_private_key(
        str(hesap_["private_key"]).encode(), password=None)
    imza = anahtar.sign(imzalanacak, padding.PKCS1v15(), hashes.SHA256())
    return f"{baslik}.{govde}.{_b64(imza)}"


def erisim_tokeni(*, opener: Opener | None = None,
                  hesap_: dict[str, Any] | None = None) -> dict[str, Any]:
    """Servis hesabıyla OAuth2 erişim token'ı al."""
    h = hesap_ if hesap_ is not None else hesap()
    if h is None:
        return {"ok": False, "reason": "hesap_yok"}
    try:
        govde = urllib.parse.urlencode({
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": _jwt(h),
        }).encode()
        req = urllib.request.Request(TOKEN_URL, data=govde, method="POST")
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
        ac = opener or urllib.request.urlopen
        with ac(req, timeout=20) as r:
            d = json.loads(r.read().decode("utf-8"))
        tok = str(d.get("access_token") or "")
        if not tok:
            return {"ok": False, "reason": "token_yok"}
        return {"ok": True, "token": tok,
                "expires_in": int(d.get("expires_in") or 0)}
    except Exception as exc:  # fail-soft
        return {"ok": False, "reason": f"token_hatasi:{type(exc).__name__}"}


def gonder(cihaz_token: str, baslik: str, govde: str,
           veri: dict[str, str] | None = None, *,
           opener: Opener | None = None,
           hesap_: dict[str, Any] | None = None) -> dict[str, Any]:
    """Tek cihaza bildirim gönder; {ok, id} veya {ok: False, reason}."""
    if not str(cihaz_token or "").strip():
        return {"ok": False, "reason": "cihaz_token_yok", "live_allowed": False}
    h = hesap_ if hesap_ is not None else hesap()
    t = erisim_tokeni(opener=opener, hesap_=h)
    if not t.get("ok"):
        return {**t, "live_allowed": False}
    proje = str((h or {}).get("project_id") or "")
    if not proje:
        return {"ok": False, "reason": "project_id_yok", "live_allowed": False}
    url = f"https://fcm.googleapis.com/v1/projects/{proje}/messages:send"
    mesaj: dict[str, Any] = {
        "message": {
            "token": str(cihaz_token),
            "notification": {"title": str(baslik)[:120], "body": str(govde)[:500]},
        }
    }
    if veri:
        mesaj["message"]["data"] = {str(k): str(v) for k, v in veri.items()}
    try:
        req = urllib.request.Request(url, data=json.dumps(mesaj).encode(),
                                     method="POST")
        req.add_header("Authorization", "Bearer " + t["token"])
        req.add_header("Content-Type", "application/json")
        ac = opener or urllib.request.urlopen
        with ac(req, timeout=20) as r:
            yanit = json.loads(r.read().decode("utf-8"))
        return {"ok": True, "id": yanit.get("name"),
                "live_allowed": False, "go": False}
    except Exception as exc:
        return {"ok": False, "reason": f"gonderim_hatasi:{type(exc).__name__}",
                "live_allowed": False}


def analiz() -> dict[str, Any]:
    return {"servis": "fcm", "hazir": hazir(),
            "hesap_dosyasi": str(HESAP_DOSYA), "cihaz": len(tokenler()),
            "verdict": "NO-GO", "live_allowed": False}


# ---------------------------------------------------------- cihaz token deposu
TOKEN_DOSYA = ROOT / "users" / "fcm_tokens.json"


def tokenler() -> dict[str, dict[str, Any]]:
    """Kayıtlı cihaz token'ları (bozuk dosya -> boş, fail-soft)."""
    try:
        d = json.loads(pathlib.Path(TOKEN_DOSYA).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def token_kaydet(token: str, *, cihaz: str = "", kullanici: str = "") -> dict[str, Any]:
    """Cihaz token'ını kaydet (tekrar kayıt üzerine yazar)."""
    t = str(token or "").strip()
    if not t:
        return {"ok": False, "reason": "token_yok", "live_allowed": False}
    d = tokenler()
    d[t] = {"cihaz": str(cihaz)[:60], "kullanici": str(kullanici)[:60],
            "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    p = pathlib.Path(TOKEN_DOSYA)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as exc:
        return {"ok": False, "reason": f"yazilamadi:{type(exc).__name__}",
                "live_allowed": False}
    return {"ok": True, "adet": len(d), "live_allowed": False, "go": False}


def gonder_hepsine(baslik: str, govde: str, veri: dict[str, str] | None = None, *,
                   opener: Opener | None = None,
                   hesap_: dict[str, Any] | None = None) -> dict[str, Any]:
    """Kayıtlı tüm cihazlara bildirim gönder (kısmi başarı dürüstçe raporlanır)."""
    hedefler = list(tokenler())
    if not hedefler:
        return {"ok": False, "reason": "kayitli_cihaz_yok", "live_allowed": False}
    sonuc = [gonder(t, baslik, govde, veri, opener=opener, hesap_=hesap_)
             for t in hedefler]
    basarili = sum(1 for x in sonuc if x.get("ok"))
    return {"ok": basarili > 0, "denenen": len(hedefler),
            "gonderildi": basarili, "sonuclar": sonuc,
            "live_allowed": False, "go": False}


__all__ = ["HESAP_DOSYA", "TOKEN_DOSYA", "hesap", "hazir", "erisim_tokeni",
           "gonder", "tokenler", "token_kaydet", "gonder_hepsine", "analiz"]
