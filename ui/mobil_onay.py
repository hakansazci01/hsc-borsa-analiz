"""P0-66 — MOBİL EMİR ONAYI VE ACİL DURDURMA (varsayılan KAPALI).

- Bekleyen emir/öneri listesi; onay/reddet. Onayda önce merkezi emir kapısı
  ``ui.order_gate.guard`` çağrılır. ``allow_real_orders: false`` iken kapı
  gerçek emri engeller; onay yalnız kağıt (paper_engine) akışını tetikler.
- Acil durdurma: ``ui.kill_switch.engage`` ile users/KILL_SWITCH yazar,
  açık emirleri iptal etmeyi dener ve sonucu döndürür.
- Tüm onay/red/durdurma olayları users/mobil_onay_denetim.jsonl dosyasına
  (kim, ne zaman, ne yaptı) yazılır. Sır değeri loglanmaz.
"""
from __future__ import annotations

import contextlib
import json
import math
import os
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Callable

from ui import kill_switch, order_gate, order_gateway

ROOT = Path(__file__).resolve().parent.parent
PROPOSALS = ROOT / "users" / "mobil_onaylar.json"
AUDIT = ROOT / "users" / "mobil_onay_denetim.jsonl"
ENGINE_STATE = ROOT / "users" / "engine_state.json"
BEKLEYEN_EMIRLER = ROOT / "users" / "bekleyen_emirler.json"
#: Aynı öneriye eşzamanlı iki onay → iki emir olmasın diye süreçler arası kilit.
KILIT_BEKLE_SN = 10.0
KILIT_BAYAT_SN = 60.0


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def audit(user: str, action: str, result: str, **extra: Any) -> dict[str, Any]:
    """Denetim kaydı: kim, ne zaman, ne yaptı. Sır/anahtar yazılmaz."""
    row: dict[str, Any] = {
        "ts": time.time(), "at": _now_iso(), "user": str(user),
        "action": str(action), "result": str(result),
    }
    for k, v in extra.items():
        if k in ("proposal_id", "symbol", "side", "qty", "price",
                 "gate_allowed", "gate_reason", "paper_ok", "real_sent",
                 "cancelled", "failed", "order_id"):
            row[k] = v
    # Denetim yazılamıyorsa sessizce yutma (fail-closed): çağıran onay/red
    # işlemini denetim izi olmadan tamamlamamalıdır.
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    # Denetim defteri sır değil ama emir/onay izi taşır: dar izinle aç.
    fd = os.open(str(AUDIT), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    return row


def _denetim_yazilabilir() -> bool:
    """Yan etkiden önce denetim defterinin yazılabilir olduğunu doğrular."""
    try:
        AUDIT.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(AUDIT), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
        os.close(fd)
        return True
    except OSError:
        return False


def _load() -> list[dict[str, Any]]:
    try:
        data = json.loads(PROPOSALS.read_text(encoding="utf-8"))
        return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _save(rows: list[dict[str, Any]]) -> None:
    PROPOSALS.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=PROPOSALS.name + ".", dir=str(PROPOSALS.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, PROPOSALS)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


@contextlib.contextmanager
def _kilit():
    """Süreçler arası kısa kilit (O_CREAT|O_EXCL + bayat kilit temizleme)."""
    yol = PROPOSALS.with_suffix(PROPOSALS.suffix + ".lock")
    fd: int | None = None
    try:
        yol.parent.mkdir(parents=True, exist_ok=True)
        bitis = time.monotonic() + KILIT_BEKLE_SN
        while True:
            try:
                fd = os.open(str(yol), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                break
            except FileExistsError:
                try:
                    if time.time() - yol.stat().st_mtime > KILIT_BAYAT_SN:
                        yol.unlink()
                        continue
                except OSError:
                    pass
                if time.monotonic() >= bitis:
                    yield False
                    return
                time.sleep(0.01)
            except OSError:
                yield False
                return
        yield True
    finally:
        if fd is not None:
            with contextlib.suppress(OSError):
                os.close(fd)
            with contextlib.suppress(OSError):
                yol.unlink()


def create_proposal(symbol: str, side: str, qty: float, price: float,
                    reason: str = "", user: str = "panel") -> dict[str, Any]:
    """Bekleyen emir/öneri kaydı oluştur (emir gönderilmez)."""
    sym = str(symbol).upper().strip()
    yon = str(side).upper().strip()
    if not sym:
        raise ValueError("sembol gerekli")
    if yon not in ("BUY", "SELL", "AL", "SAT", "0", "1"):
        raise ValueError(f"gecersiz yon: {side!r}")
    try:
        q = float(qty)
        p = float(price)
    except (TypeError, ValueError) as exc:
        raise ValueError("qty/price sayisal olmali") from exc
    if not math.isfinite(q) or q <= 0:
        raise ValueError("qty sonlu ve pozitif olmali")
    if not math.isfinite(p) or p <= 0:
        raise ValueError("price sonlu ve pozitif olmali")
    row = {
        "id": uuid.uuid4().hex[:12], "symbol": sym, "side": yon,
        "qty": q, "price": p, "reason": str(reason)[:200],
        "status": "bekliyor", "created_by": str(user), "created_at": _now_iso(),
    }
    with _kilit() as k:
        if not k:
            raise TimeoutError("oneri kilidi alinamadi")
        rows = _load()
        rows.append(row)
        _save(rows)
    return row


def list_proposals(status: str | None = None) -> list[dict[str, Any]]:
    rows = _load()
    if status:
        rows = [r for r in rows if str(r.get("status")) == status]
    return sorted(rows, key=lambda r: str(r.get("created_at", "")), reverse=True)


def _side_int(side: str) -> int:
    return 1 if str(side).upper() in ("SELL", "SAT", "1") else 0


def _paper_calistir(user: str, **kw: Any) -> dict[str, Any]:
    from app.services import paper_engine
    return paper_engine.calistir(user, **kw)


def _finish(rows: list[dict[str, Any]], pid: str, **updates: Any) -> None:
    for r in rows:
        if r.get("id") == pid:
            r.update(updates)
    _save(rows)


def approve(pid: str, user: str, *, paper_fn: Callable[..., dict[str, Any]] | None = None
            ) -> dict[str, Any]:
    """Onayla: kilidi al, önce emir kapısı; kapı kapalıysa yalnız kağıt akışı."""
    if not _denetim_yazilabilir():
        return {"ok": False, "reason": "denetim_yazilamadi"}
    with _kilit() as k:
        if not k:
            audit(user, "onayla", "hata", proposal_id=pid,
                  gate_reason="kilit_zaman_asimi")
            return {"ok": False, "reason": "kilit_zaman_asimi"}
        return _approve(pid, user, paper_fn=paper_fn)


def _approve(pid: str, user: str, *, paper_fn: Callable[..., dict[str, Any]] | None = None
             ) -> dict[str, Any]:
    rows = _load()
    row = next((r for r in rows if r.get("id") == pid), None)
    if row is None:
        audit(user, "onayla", "hata", proposal_id=pid, gate_reason="onay_yok")
        return {"ok": False, "reason": "onay_yok"}
    if str(row.get("status")) != "bekliyor":
        audit(user, "onayla", "hata", proposal_id=pid, gate_reason="sonuclanmis")
        return {"ok": False, "reason": "sonuclanmis", "status": row.get("status")}
    sym = str(row.get("symbol") or "").upper()
    side = str(row.get("side") or "").upper()
    try:
        qty = float(row.get("qty"))
        price = float(row.get("price"))
    except (TypeError, ValueError):
        return {"ok": False, "reason": "gecersiz_onay"}
    if kill_switch.is_active() or kill_switch.is_halted()[0]:
        audit(user, "onayla", "red", proposal_id=pid, symbol=sym,
              gate_allowed=False, gate_reason="kill_switch/HALT aktif")
        return {"ok": False, "reason": "kill_switch/HALT aktif", "kill_switch": True}
    allowed, why = order_gate.guard(
        "POST", order_gateway.ORDER_PATH,
        intent={"symbol": sym, "side": _side_int(side), "qty": qty})
    if allowed:
        # Gerçek yol yalnız kapı açıkken (allow_real_orders=true + edge vb.).
        try:
            from ui import tr_scalper as t
            # P0-66: kapı yukarıda bir kez kontrol edildi; _order ikinci kez
            # guard çağırıp tek kullanımlık onay token'ını tüketmesin.
            rr = t._order(sym, _side_int(side), qty, gate_checked=True)
            sent = bool(rr.get("ok"))
        except Exception as exc:
            sent = False
            why = f"gonderim_hata:{type(exc).__name__}"
        _finish(rows, pid, status="onaylandi" if sent else "bekliyor",
                approved_by=user, approved_at=_now_iso(),
                gate_allowed=True, gate_reason=str(why)[:160], real_sent=sent)
        audit(user, "onayla", "ok" if sent else "hata", proposal_id=pid,
              symbol=sym, side=side, qty=qty, price=price,
              gate_allowed=True, gate_reason=str(why)[:160], real_sent=sent)
        return {"ok": sent, "real_sent": sent, "paper": False,
                "gate_allowed": True, "gate_reason": str(why)[:160]}
    # Kapı gerçek emri engelledi → yalnız kağıt akışı.
    fn = paper_fn or _paper_calistir
    try:
        pr = fn(user, symbol=sym, side=side, qty=qty, price=price,
                strategy="mobil_onay", reason=f"mobil onay {pid}")
    except Exception as exc:
        pr = {"ok": False, "mesaj": f"paper hata: {type(exc).__name__}"}
    p_ok = bool(isinstance(pr, dict) and pr.get("ok"))
    if p_ok:
        _finish(rows, pid, status="onaylandi", approved_by=user,
                approved_at=_now_iso(), gate_allowed=False,
                gate_reason=str(why)[:160], real_sent=False, paper_ok=True,
                paper_reason=str(pr.get("reason_code") or "doldu"))
    audit(user, "onayla", "ok" if p_ok else "hata", proposal_id=pid, symbol=sym,
          side=side, qty=qty, price=price, gate_allowed=False,
          gate_reason=str(why)[:160], paper_ok=p_ok, real_sent=False)
    return {"ok": p_ok, "real_sent": False, "paper": True,
            "gate_allowed": False, "gate_reason": str(why)[:160],
            "paper_reason": str((pr or {}).get("reason_code") or "")}


def reject(pid: str, user: str, reason: str = "") -> dict[str, Any]:
    if not _denetim_yazilabilir():
        return {"ok": False, "reason": "denetim_yazilamadi"}
    with _kilit() as k:
        if not k:
            audit(user, "reddet", "hata", proposal_id=pid, gate_reason="kilit_zaman_asimi")
            return {"ok": False, "reason": "kilit_zaman_asimi"}
        return _reject(pid, user, reason)


def _reject(pid: str, user: str, reason: str = "") -> dict[str, Any]:
    rows = _load()
    row = next((r for r in rows if r.get("id") == pid), None)
    if row is None:
        audit(user, "reddet", "hata", proposal_id=pid)
        return {"ok": False, "reason": "onay_yok"}
    if str(row.get("status")) != "bekliyor":
        return {"ok": False, "reason": "sonuclanmis", "status": row.get("status")}
    _finish(rows, pid, status="reddedildi", rejected_by=user,
            rejected_at=_now_iso(), reject_reason=str(reason)[:200])
    audit(user, "reddet", "ok", proposal_id=pid,
          symbol=str(row.get("symbol") or ""), side=str(row.get("side") or ""))
    return {"ok": True, "status": "reddedildi", "proposal_id": pid}


def _open_order_ids() -> list[Any]:
    ids: list[Any] = []
    try:
        st = json.loads(ENGINE_STATE.read_text(encoding="utf-8"))
        for row in (st.get("active") or {}).values():
            if isinstance(row, dict) and row.get("order_id") is not None:
                ids.append(row["order_id"])
    except (OSError, ValueError):
        pass
    try:
        bk = json.loads(BEKLEYEN_EMIRLER.read_text(encoding="utf-8"))
        for row in (bk.values() if isinstance(bk, dict) else []):
            if isinstance(row, dict) and row.get("order_id") is not None:
                ids.append(row["order_id"])
    except (OSError, ValueError):
        pass
    out: list[Any] = []
    for i in ids:
        if i not in out:
            out.append(i)
    return out


def emergency_stop(user: str, *, cancel_fn: Callable[[Any], dict[str, Any]] | None = None,
                   order_ids: list[Any] | None = None) -> dict[str, Any]:
    """Acil durdurma: KILL_SWITCH yaz, açık emirleri iptal etmeyi dene, raporla."""
    res = kill_switch.engage("manual", actor=str(user))
    ids = list(order_ids) if order_ids is not None else _open_order_ids()
    if cancel_fn is None:
        from ui import tr_scalper as t

        def cancel_fn(oid: Any) -> dict[str, Any]:
            return t.cancel_order(oid)
    cancelled: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    for oid in ids:
        try:
            c = cancel_fn(oid)
            if isinstance(c, dict) and c.get("ok"):
                cancelled.append({"order_id": oid, "status": str(c.get("status") or "CANCELLED")})
            else:
                failed.append({"order_id": oid,
                               "reason": str((c or {}).get("reason") or
                                             (c or {}).get("reason_code") or
                                             (c or {}).get("status") or "iptal_edilemedi")[:160]})
        except Exception as exc:
            failed.append({"order_id": oid, "reason": f"hata:{type(exc).__name__}"})
    surecler = [
        {"ad": ad, "durum": "kill_switch_sinyali_yazildi",
         "not": "Süreç OS tarafından öldürülmedi; KILL_SWITCH nedeniyle yeni emir açmaz."}
        for ad in ("watchdog_runner", "tr_runner", "autonomous_scheduler",
                   "autonomous", "olasilik_motor", "koruma_surucusu")
    ]
    sonuc = {
        # ok = KILL_SWITCH gerçekten etkin mi (engage hatası başarı sayılmaz).
        "ok": bool(kill_switch.is_active()),
        "kill_switch": bool(kill_switch.is_active()),
        "engage": res, "file": str(kill_switch.FILE),
        "surecler": surecler, "emirler": {"iptal_edilen": cancelled,
                                          "iptal_edilemeyen": failed},
        "at": _now_iso(),
    }
    _sonuc = "ok" if sonuc["ok"] else "hata"
    try:
        audit(user, "kill_switch", _sonuc, cancelled=len(cancelled),
              failed=len(failed))
        audit(user, "kill_switch", _sonuc,
              order_id=[x.get("order_id") for x in cancelled] or None)
        sonuc["audit_ok"] = True
    except OSError:
        # Acil durdurma güvenlik eylemidir; denetim yazılamasa da KILL_SWITCH
        # geri alınmaz, sonuç açıkça işaretlenir.
        sonuc["audit_ok"] = False
    return sonuc
