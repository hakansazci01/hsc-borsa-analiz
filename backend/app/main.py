# -*- coding: utf-8 -*-
"""HSC Borsa Analiz — FastAPI backend iskeleti (ANAYASA v1.0, ADIM 1).

Kapsam: /health, /health/ready, /ws echo, TimescaleDB + Redis bağlantı
yapılandırması. Henüz Binance, grid, UI YOK. Canlı işlem KAPALI.
"""
from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path

from fastapi import FastAPI, Form, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import (HTMLResponse, PlainTextResponse, FileResponse,
                               RedirectResponse, Response, StreamingResponse)
from pydantic import BaseModel

from backend.app.core.command_ttl import CommandReplayGuard
from backend.app.core.decision_audit import snapshot as decision_snapshot
from backend.app.core.run_history import history as run_history
from backend.app.core.suggestions import suggest as suggest_params
from backend.app.core.change_notifier import detect as detect_changes
from backend.app.core.portfolio import snapshot as portfolio_snapshot
from backend.app.core.export import to_csv as export_csv, to_json as export_json
from backend.app.core.resilience import RetryPolicy, retry as resilient_retry
from backend.app.core.risk_metrics import metrics as risk_metrics
from backend.app.core.weekly_summary import summary as weekly_summary
from backend.app.core.param_versions import versions as param_versions
from backend.app.core.regression_alerts import analyze as regression_alerts
from backend.app.core.perf_dashboard import aggregate as perf_dashboard
from backend.app.core.price_crosscheck import snapshot as price_crosscheck
from backend.app.core.data_freshness import (
    snapshot as freshness_snapshot,
    check_timeframe as freshness_timeframe,
    retry_policy as freshness_retry_policy,
)
from backend.app.core.decision_journal import journal as decision_journal
from backend.app.core.setup_code import snapshot as setup_code_snapshot
from backend.app.core.report_text import (
    build as report_text, modules as report_modules,
)
from backend.app.core.archive_status import snapshot as archive_status
from backend.app.core.system_overview import snapshot as system_overview
from backend.app.core.daily_digest import digest as daily_digest
from backend.app.core.go_gap import snapshot as go_gap
from backend.app.core.experiment_plan import snapshot as experiment_plan
from backend.app.core.global_markets import (
    snapshot as global_markets, fetch as global_market_fetch,
    validate as global_market_validate,
)
from backend.app.core.bot_audit import snapshot as bot_audit
from backend.app.core.action_feedback import (
    card as action_card, snapshot as action_feedback_snapshot,
)
from backend.app.core.evidence_archive import (
    snapshot as evidence_archive, build as evidence_archive_build,
)
from backend.app.core.evidence_chain import (
    verify as evidence_chain_verify, write_report as evidence_chain_report,
)
from backend.app.core.performance_panel import snapshot as performance_panel
from backend.app.core.experiment_config import (
    ConfigIn, build as experiment_config_build, save as experiment_config_save,
    load as experiment_config_load, nearest as experiment_config_nearest,
)
from backend.app.core.evidence_suggest import suggest as evidence_suggest
from backend.app.core.install_bridge import (
    InstallLinkIn, DeviceCommandIn,
    snapshot as install_bridge, manifest as install_manifest,
    status as install_status,
    issue as install_issue, verify as install_verify,
    consume as install_consume, apk_path as install_apk_path,
)
from backend.app.core.experiment_log import (
    ExperimentRunIn, record as experiment_log_record,
    snapshot as experiment_log, audit as experiment_log_audit,
)
from backend.app.core.audit_report import build as audit_report
from backend.app.core.timeframe_analysis import snapshot as timeframe_snapshot
from backend.app.core.config import get_settings, safe_summary
from backend.app.core.latency import LatencyTracker
from backend.app.core.protocol import SequenceTracker, build_ack
from backend.app.db.connections import ping_redis, ping_timescale

app = FastAPI(title="HSC Borsa Analiz Backend", version="1.0")

# ::DEV141 — sunucu tarafı alarm döngüsü (yalnızca gerçek çalışma ortamında).
_ALERT_TASK: asyncio.Task | None = None


async def _alert_loop(immediate: bool = False) -> None:
    first = True
    while True:
        if not (immediate and first):
            await asyncio.sleep(60)
        first = False
        try:
            from ui import alert_scheduler

            await asyncio.to_thread(alert_scheduler.run_once)
        except asyncio.CancelledError:
            raise
        except Exception:
            pass  # fail-closed: tek hata döngüyü durdurmaz


@app.on_event("startup")
async def _start_alert_scheduler() -> None:
    global _ALERT_TASK
    if os.environ.get("PYTEST_CURRENT_TEST") or os.environ.get(
            "HSC_ALERT_SCHEDULER") == "0":
        return
    # ::DEV150 — açılışta 60 sn beklemeden bir kontrol (ardından 60 sn döngü).
    _ALERT_TASK = asyncio.create_task(_alert_loop(immediate=True))


@app.on_event("shutdown")
async def _stop_alert_scheduler() -> None:
    global _ALERT_TASK
    if _ALERT_TASK is not None:
        _ALERT_TASK.cancel()
        _ALERT_TASK = None
_tracker = SequenceTracker()
_CONNECTED: dict[str, int] = {}
_CONNECTIONS: dict[str, set] = {}
_LATENCY = LatencyTracker()
_REPLAY_GUARD = CommandReplayGuard()
ALLOWED_ACTIONS = ("navigate", "status_request", "focus_page", "pause_monitor",
                   "alert_notify")  # ::DEV103 salt bildirim, emir DEĞİL


@app.get("/health")
async def health() -> dict[str, object]:
    return {"ok": True, "status": "ok", "live_allowed": False,
            **safe_summary(get_settings())}


class ParamSnapshotIn(BaseModel):
    params: dict[str, object] = {}
    note: str = ""


@app.get("/timeframes")
async def timeframes(symbol: str = Query(default="BTC_TRY"),
                     limit: int = Query(default=100, ge=10, le=500)):
    """Meta ::DEV30 — 5m/15m/1h/4h NET karşılaştırması (salt okuma)."""
    return timeframe_snapshot(symbol, limit)


@app.get("/experiment-config/nearest")
async def experiment_config_nearest_endpoint():
    """Meta ::DEV52 — hedefe en yakın GO eşiği (salt okunur)."""
    return experiment_config_nearest()


@app.get("/experiment-config")
async def experiment_config_endpoint(criterion: str = Query(default="")):
    """Meta ::DEV52 — yapılandırma + boş kanıt iskeleti (çalıştırma YOK)."""
    return experiment_config_build(criterion)


@app.post("/experiment-config")
async def experiment_config_save_endpoint(payload: ConfigIn):
    """Meta ::DEV52 — yapılandırmayı dosyaya yazar, deneme ÇALIŞTIRMAZ."""
    return experiment_config_save(payload.criterion)


@app.get("/experiment-config/load")
async def experiment_config_load_endpoint(criterion: str = Query(default="")):
    """Meta ::DEV52 — kaydedilmiş yapılandırmayı okur."""
    return experiment_config_load(criterion)


@app.get("/evidence/suggest")
async def evidence_suggest_endpoint(criterion: str = Query(default="")):
    """Meta ::DEV51 — kanıt formu alan önerileri (yalnızca öneri, GO YOK)."""
    return evidence_suggest(criterion)


@app.get("/evidence-archive")
async def evidence_archive_endpoint():
    """Meta ::DEV62 — kanıt arşivi durumu (salt okunur)."""
    return evidence_archive()


@app.post("/evidence-archive/build")
async def evidence_archive_build_endpoint():
    """Meta ::DEV62 — arşiv + SHA256 manifest üretir (çalıştırma YOK)."""
    return evidence_archive_build()


@app.get("/evidence-chain")
async def evidence_chain_endpoint():
    """Meta ::DEV61 — kanıt zinciri bütünlüğü (salt okunur, GO vermez)."""
    return evidence_chain_verify()


@app.post("/evidence-chain/report")
async def evidence_chain_report_endpoint():
    """Meta ::DEV61 — doğrulama sonucunu rapora yazar (çalıştırma YOK)."""
    return evidence_chain_report()


@app.get("/performance/panel")
async def performance_panel_endpoint():
    """Meta ::DEV57 — performans bütçesi (salt okunur, GO vermez)."""
    return performance_panel()


@app.get("/bot/audit")
async def bot_audit_endpoint():
    """Meta ::DEV73 — bot emir güvenliği denetimi (salt okunur)."""
    return bot_audit()


@app.get("/global/markets")
async def global_markets_endpoint():
    """Meta ::DEV74 — dünya borsaları iç içe listesi (salt okunur)."""
    return global_markets()


@app.get("/global/validate")
async def global_validate_endpoint():
    """Meta + Gemini ::DEV82 — sembol haritası temizlik kanıtı (salt okunur)."""
    return global_market_validate()


@app.get("/global/fetch")
async def global_fetch_endpoint(symbol: str = Query(default="")):
    """Meta ::DEV74 — isteğe bağlı fiyat okuma (anahtar YOK, emir YOK)."""
    return global_market_fetch(symbol)


class LoginIn(BaseModel):
    username: str = ""
    password: str = ""


class WatchIn(BaseModel):
    token: str = ""
    symbol: str = ""
    direction: str = ""
    threshold: float | None = None


def _watch_user(token: str) -> str | None:
    from ui import mobile_session as _ms

    return _ms.verify_token(token)


@app.get("/watchlist")
async def watchlist_snapshot_endpoint(token: str = Query(default="")):
    """::DEV98 — kullanıcıya özel liste; PC ve telefon aynı veriyi görür."""
    from ui import watch_alerts

    user = _watch_user(token)
    if not user:
        return {"ok": False, "reason": "oturum_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return watch_alerts.snapshot(user)


@app.post("/watchlist/symbol")
async def watchlist_symbol_endpoint(payload: WatchIn):
    from ui import watch_alerts

    user = _watch_user(payload.token)
    if not user:
        return {"ok": False, "reason": "oturum_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return watch_alerts.add_symbol(user, payload.symbol)


@app.post("/watchlist/alert")
async def watchlist_alert_endpoint(payload: WatchIn):
    from ui import watch_alerts

    user = _watch_user(payload.token)
    if not user:
        return {"ok": False, "reason": "oturum_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    # ::DEV123 — API, arayüzle aynı doğrulamayı uygular (sessiz kayıt yok).
    valid, message = watch_alerts.validate(payload.symbol, payload.direction,
                                           payload.threshold)
    if not valid:
        return {"ok": False, "reason": "gecersiz_alarm", "message": message,
                "go": False, "verdict": "NO-GO", "live_allowed": False}
    return watch_alerts.add_alert(user, payload.symbol, payload.direction,
                                  payload.threshold)


@app.get("/watchlist/history")
async def watchlist_history_endpoint(token: str = Query(default="")):
    """::DEV104 — tetiklenen alarm geçmişi (salt okunur, kullanıcıya özel)."""
    from ui import watch_alerts

    user = _watch_user(token)
    if not user:
        return {"ok": False, "reason": "oturum_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "history": watch_alerts.history(user), "go": False,
            "verdict": "NO-GO", "live_allowed": False}


@app.get("/watchlist/export")
async def watchlist_export_endpoint(token: str = Query(default="")):
    from ui import watch_alerts

    user = _watch_user(token)
    if not user:
        return {"ok": False, "reason": "oturum_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "csv": watch_alerts.to_csv(user), "go": False,
            "verdict": "NO-GO", "live_allowed": False}


@app.post("/watchlist/symbol/remove")
async def watchlist_symbol_remove_endpoint(payload: WatchIn):
    from ui import watch_alerts

    user = _watch_user(payload.token)
    if not user:
        return {"ok": False, "reason": "oturum_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return watch_alerts.remove_symbol(user, payload.symbol)


@app.post("/watchlist/alert/remove")
async def watchlist_alert_remove_endpoint(payload: WatchIn):
    from ui import watch_alerts

    user = _watch_user(payload.token)
    if not user:
        return {"ok": False, "reason": "oturum_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return watch_alerts.remove_alert(user, payload.symbol)


@app.post("/watchlist/clear-triggered")
async def watchlist_clear_endpoint(payload: WatchIn):
    from ui import watch_alerts

    user = _watch_user(payload.token)
    if not user:
        return {"ok": False, "reason": "oturum_yok", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return watch_alerts.clear_triggered(user)


@app.post("/auth/login")
async def auth_login_endpoint(payload: LoginIn):
    """::DEV93 — kullanıcı adı+şifre ile imzalı mobil oturum anahtarı."""
    from ui import mobile_session

    return mobile_session.login(payload.username, payload.password)


@app.get("/auth/verify")
async def auth_verify_endpoint(token: str = Query(default="")):
    """::DEV93 — oturum anahtarını doğrular (salt okunur, fail-closed)."""
    from ui import mobile_session

    user = mobile_session.verify_token(token)
    return {"ok": bool(user), "user": user or "", "go": False,
            "verdict": "NO-GO", "live_allowed": False}


@app.get("/gate/status")
async def gate_status_endpoint():
    """Meta + Gemini ::DEV86 — merkezi emir kapısı durumu (salt okunur)."""
    from ui import order_gate as _gate

    state = _gate.status()
    state["go"] = False
    state["verdict"] = "NO-GO"
    state["live_allowed"] = False
    return state


@app.get("/deploy/checklist")
async def deploy_checklist_endpoint():
    """Meta + Gemini ::DEV89 — dağıtım öncesi hızlı kontrol (salt okunur)."""
    from ui import deploy_checklist

    return deploy_checklist.snapshot()


@app.get("/alerts/scheduler-status")
async def alert_scheduler_status_endpoint():
    """::DEV153 — sunucu alarm döngüsünün gözlemlenebilir durumu (salt okunur)."""
    from ui import alert_scheduler

    return alert_scheduler.status()


@app.get("/gate/alerts")
async def gate_alerts_endpoint():
    """Meta + Gemini ::DEV89 — kilit alarm/log kuralları (salt okunur)."""
    from ui import gate_alerts

    return gate_alerts.snapshot()


@app.get("/action/feedback")
async def action_feedback_endpoint(action: str = Query(default=""),
                                   ok: bool = Query(default=True),
                                   detail: str = Query(default="")):
    """Meta + Gemini ::DEV80 — her işlem için dört alanlı geri bildirim."""
    return action_card(action, ok, detail)


@app.get("/install/bridge")
async def install_bridge_endpoint(limit: int = Query(default=20, ge=1, le=100)):
    """Meta ::DEV47 — kurulum köprüsü durumu (salt okunur)."""
    return install_bridge(limit)


@app.get("/install/status")
async def install_status_endpoint(limit: int = Query(default=20, ge=1, le=100)):
    """Meta ::DEV49 — kurulum köprüsü token durumları (salt okunur)."""
    return install_status(limit)


@app.get("/install/manifest")
async def install_manifest_endpoint():
    """Meta ::DEV47 — APK SHA256 manifesti (salt okunur)."""
    return install_manifest()


@app.post("/install/link")
async def install_link_endpoint(payload: InstallLinkIn):
    """Meta ::DEV47 — tek kullanımlık bağlantı üretir; SMS GÖNDERMEZ."""
    return install_issue(payload.target, payload.phone,
                         payload.ttl_sec, payload.port)


@app.get("/install/verify")
async def install_verify_endpoint(t: str = Query(default="")):
    """Meta ::DEV47 — belirteci doğrular, TÜKETMEZ."""
    return install_verify(t)


def _apk_response(path: Path, range_header: str = "") -> Response:
    """::DEV90 — Range/206 destekli, 'attachment' indirme yanıtı."""
    media = "application/vnd.android.package-archive"
    size = path.stat().st_size
    base = {"Accept-Ranges": "bytes",
            "Content-Disposition": f'attachment; filename="{path.name}"'}
    if range_header:
        try:
            unit, spec = range_header.split("=", 1)
            if unit.strip() != "bytes":
                raise ValueError
            start_s, _, end_s = spec.strip().partition("-")
            start = int(start_s) if start_s else 0
            end = int(end_s) if end_s else size - 1
            if start < 0 or end < start or start >= size:
                raise ValueError
            end = min(end, size - 1)
        except (ValueError, AttributeError):
            return Response(status_code=416,
                            headers={"Content-Range": f"bytes */{size}"})
        with path.open("rb") as fh:
            fh.seek(start)
            data = fh.read(end - start + 1)
        headers = {**base, "Content-Range": f"bytes {start}-{end}/{size}",
                   "Content-Length": str(len(data))}
        return Response(content=data, status_code=206, media_type=media,
                        headers=headers)
    headers = {**base, "Content-Length": str(size)}

    def _chunks():
        with path.open("rb") as fh:
            while True:
                chunk = fh.read(1024 * 1024)
                if not chunk:
                    break
                yield chunk

    return StreamingResponse(_chunks(), media_type=media, headers=headers)


@app.get("/apk")
async def apk_direct(request: Request):
    """SÜRESİZ doğrudan APK indirme — token yok, tüketim yok, etkileşim yok.

    Kullanıcı isteği: verilen bağlantı sınırsız olsun ve APK doğrudan insin.
    Yalnızca yerel imzalı APK sunulur; secret/emir/GO içermez (NO-GO).
    """
    from ui import install_bridge as ib

    p = ib.apk_path()
    if p is None:
        return {"ok": False, "reason": "apk_bulunamadi", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return _apk_response(p, request.headers.get("range", ""))


@app.get("/install/download")
async def install_download_page(t: str = Query(default="")):
    """::DEV90 — kodu TÜKETMEZ; POST form'lu sade indirme sayfası döner.

    Tarayıcı/chat uygulamaları GET/HEAD ile önizleme yaparken kodu yakmasın.
    """
    from ui import install_bridge as ib

    v = ib.verify(t)
    if not v.get("ok"):
        return HTMLResponse(
            "<h2>Bağlantı geçersiz veya süresi dolmuş</h2>"
            "<p>Yeni bir kurulum bağlantısı oluşturun. Gerçek emir gönderilmez · NO-GO</p>",
            status_code=200)
    return HTMLResponse(f"""<!doctype html><html lang="tr"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HSC kurulum</title></head><body style="font-family:system-ui;background:#0b1220;color:#e2e8f0;padding:20px">
<h2>Telefona kurulum</h2>
<p>APK boyutu yaklaşık 51 MB. Aynı Wi-Fi'de olduğunuzdan emin olun.</p>
<form method="post" action="/install/download">
<input type="hidden" name="t" value="{t}">
<button type="submit" style="background:#2563eb;color:white;border:0;border-radius:8px;padding:14px 20px;font-size:16px">APK'yı indir</button>
</form>
<p style="font-size:13px;color:#94a3b8">Bağlantı tek kullanımlıktır. Kurulum onayı sizdedir; gerçek emir gönderilmez · NO-GO</p>
</body></html>""")


@app.post("/install/download")
async def install_download_commit(t: str = Form(default="")):
    """::DEV90 — kodu TEK kez tüketir, rastgele dosya anahtarına yönlendirir."""
    from ui import install_bridge as ib

    s = ib.open_file_session(t)
    if not s.get("ok"):
        return {"ok": False, "reason": s.get("reason"), "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    # 303: form POST sonrası tarayıcı/indirme yöneticisi GET'e geçer.
    return RedirectResponse(url=f"/install/file/{s['key']}", status_code=303)


@app.get("/install/file/{key}")
async def install_file_endpoint(key: str, request: Request):
    """::DEV90 — 15 dk geçerli anahtarla APK'yı Range/206 destekli sunar."""
    from ui import install_bridge as ib

    s = ib.file_session(key)
    if not s.get("ok"):
        return {"ok": False, "reason": s.get("reason"), "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    return _apk_response(Path(s["path"]), request.headers.get("range", ""))


@app.post("/device/command")
async def device_command_endpoint(payload: DeviceCommandIn):
    """Meta ::DEV47 — Windows→mobil izinli komut (emir YOK, NO-GO)."""
    action = str(payload.action)
    if action not in ALLOWED_ACTIONS:
        return {"ok": False, "reason": "izinli_olmayan_komut", "go": False,
                "verdict": "NO-GO", "live_allowed": False}
    event = _tracker.publish({"action": action, "target": payload.target,
                              "from": payload.from_device}, fencing_token=1)
    for connected in list(_CONNECTIONS.values()):
        for target_ws in list(connected):
            try:
                await target_ws.send_json(event)
            except Exception:
                pass
    return {"ok": True, "seq": event["seq"], "effect": True, "go": False,
            "verdict": "NO-GO", "live_allowed": False,
            "reason": "yalnızca izinli komut; emir YOK"}


@app.get("/experiment-log")
async def experiment_log_endpoint(limit: int = Query(default=20, ge=1, le=200)):
    """Meta ::DEV45 — deney kanıt kayıtları (salt okunur, NO-GO)."""
    return experiment_log(limit)


@app.post("/experiment-log")
async def experiment_log_record_endpoint(payload: ExperimentRunIn):
    """Meta ::DEV45 — kullanıcı kanıtını kaydet (backtest çalıştırılmaz)."""
    return experiment_log_record(payload.evidence, payload.actor)


@app.get("/experiment-log/audit")
async def experiment_log_audit_endpoint():
    """Meta ::DEV45 — kayıt defteri güvenlik denetimi."""
    return experiment_log_audit()


@app.get("/experiment-plan")
async def experiment_plan_endpoint():
    """Meta ::DEV44 — kağıt üstü deney planı (salt okunur, otomatik çalıştırma YOK)."""
    return experiment_plan()


@app.get("/go-gap")
async def go_gap_endpoint():
    """Meta ::DEV43 — GO eşik açığı (salt okunur, GO vermez)."""
    return go_gap()


@app.get("/digest")
async def digest(limit: int = Query(default=500, ge=1, le=2000)):
    """Meta ::DEV42 — günün özeti (uygulama içi, e-posta YOK)."""
    return daily_digest(limit)


@app.get("/overview")
async def overview():
    """Meta ::DEV41 — tek sayfa sistem özeti (salt okunur)."""
    return system_overview()


@app.get("/archive/status")
async def archive_status_endpoint():
    """Meta ::DEV40 — arşiv + SHA256 kanıt zinciri (salt okunur)."""
    return archive_status()


@app.get("/report/modules")
async def report_modules_endpoint():
    """Meta ::DEV54 — DEV44-53 kanıt özetleri (salt okunur, GO vermez)."""
    return report_modules()


@app.get("/report/text")
async def report_plain(limit: int = Query(default=50, ge=1, le=500)):
    """Meta ::DEV39 — panoya kopyalanabilir düz metin rapor."""
    return report_text(limit)


@app.get("/setup-code")
async def setup_code(port: int = Query(default=8010, ge=1, le=65535)):
    """Meta ::DEV35 — telefon kurulum kodu (salt okunur, kamera YOK)."""
    return setup_code_snapshot(port)


@app.get("/report")
async def report(limit: int = Query(default=100, ge=1, le=1000)):
    """Meta ::DEV29 — salt okunur HTML denetim raporu (PDF'ye yazdırılabilir)."""
    return audit_report(limit)


@app.get("/journal")
async def journal(limit: int = Query(default=20, ge=1, le=200)) -> dict[str, object]:
    """Meta ::DEV28 — strateji karar defteri (salt okunur)."""
    return decision_journal(limit)


@app.get("/data/freshness/policy")
async def data_freshness_policy_endpoint():
    """Meta + Gemini ::DEV81 — zaman dilimi tazelik politikası (salt okunur)."""
    return freshness_retry_policy()


@app.get("/data/freshness/check")
async def data_freshness_check_endpoint(interval: str = Query(default="15m"),
                                        age_sec: float | None = Query(default=None)):
    """Meta + Gemini ::DEV81 — bayat veri GO vermez, fail-closed."""
    return freshness_timeframe(interval, age_sec)


@app.get("/freshness")
async def freshness() -> dict[str, object]:
    """Meta ::DEV27 — veri tazeliği alarmı (salt okunur)."""
    return freshness_snapshot()


@app.get("/price/check")
async def price_check(symbol: str = Query(default="BTC_TRY")) -> dict[str, object]:
    """Meta ::DEV26 — ikinci fiyat kaynağı (salt okuma, NO-GO)."""
    return price_crosscheck(symbol)


@app.get("/perf")
async def perf() -> dict[str, object]:
    """Meta ::DEV25 — render/verify/WS p95 tek panel (salt okunur)."""
    return perf_dashboard(_LATENCY.report())


@app.get("/suggestions/v2")
async def suggestions_v2():
    """Meta ::DEV31 — birleştirilmiş öneriler (ASLA otomatik uygulanmaz)."""
    from ui.suggestion_engine_v2 import suggest as suggest_v2
    return suggest_v2()


@app.get("/regressions")
async def regressions(limit: int = Query(default=200, ge=1, le=1000)):
    """Meta ::DEV24 — regresyon alarmları (öneri, ASLA otomatik uygulanmaz)."""
    return regression_alerts(limit)


@app.get("/params/versions")
async def params_versions(limit: int = Query(default=20, ge=1, le=100)):
    """Meta ::DEV23 — parametre sürümleri (salt okunur, kağıt üstü)."""
    return {"ok": True, "versions": param_versions(limit),
            "verdict": "NO-GO", "live_allowed": False}


@app.post("/params/snapshot")
async def params_snapshot(body: ParamSnapshotIn):
    """Yeni parametre sürümü kaydeder (config dosyasına YAZMAZ)."""
    from ui import param_versions as pv
    return pv.snapshot(body.params, note=body.note)


@app.post("/params/rollback/{version}")
async def params_rollback(version: int):
    """Hedef sürümü YENİ sürüm olarak geri yükler (append-only)."""
    from ui import param_versions as pv
    r = pv.rollback(version, note="backend roll-back")
    r["verdict"] = "NO-GO"
    return r


@app.get("/weekly")
async def weekly(limit: int = Query(default=500, ge=1, le=2000)) -> dict[str, object]:
    """Meta ::DEV22 — haftalık özet (salt okunur, push YOK)."""
    return weekly_summary(limit)


@app.get("/risk")
async def risk(limit: int = Query(default=200, ge=1, le=2000)) -> dict[str, object]:
    """Meta ::DEV21 — portföy risk metrikleri (salt okunur)."""
    return risk_metrics(limit)


@app.get("/health/resilient")
async def health_resilient() -> dict[str, object]:
    """Meta ::DEV20 — kendini iyileştiren health kontrolü (backoff + jitter)."""
    async def probe():
        try:
            r = await health()
            return {"ok": r.get("status") == "ok", "health": r}
        except Exception as exc:
            return {"ok": False, "reason": type(exc).__name__}

    return await resilient_retry(
        probe, RetryPolicy(max_attempts=3, sleeper=lambda _s: asyncio.sleep(0)))


@app.get("/health/ready")
async def ready() -> dict[str, object]:
    s = get_settings()
    db = await ping_timescale(s.timescale_dsn)
    cache = await ping_redis(s.redis_url)
    return {"ok": bool(db and cache), "timescaledb": db, "redis": cache,
            "paper_only": True, "live_allowed": False}


@app.websocket("/ws")
async def ws_echo(websocket: WebSocket) -> None:
    """Tek bağlantı, çift yönlü echo. seq'li mesaj sözleşmesi Adım 2'de."""
    await websocket.accept()
    try:
        while True:
            text = await websocket.receive_text()
            await websocket.send_json({"type": "echo", "data": text,
                                       "ts": time.time(),
                                       "live_allowed": False})
    except WebSocketDisconnect:
        return


@app.websocket("/ws/seq")
async def ws_sequence(websocket: WebSocket) -> None:
    """ORK-2 — seq'li çift yönlü kanal. done yalnızca etki sonrası."""
    await websocket.accept()
    device = str(websocket.query_params.get("device", "bilinmeyen"))
    _CONNECTED[device] = int(_CONNECTED.get(device, 0)) + 1
    _CONNECTIONS.setdefault(device, set()).add(websocket)
    try:
        for event in _tracker.catch_up(device):
            await websocket.send_json(event)
        while True:
            msg = await websocket.receive_json()
            if not isinstance(msg, dict) or msg.get("type") != "command":
                await websocket.send_json({"type": "error", "reason": "gecersiz_mesaj",
                                           "live_allowed": False})
                continue
            # Meta ::DEV9 — bayat/tekrar komut: yan etki OLUŞMADAN reddet.
            guard = await _REPLAY_GUARD.guard(msg)
            if not guard["ok"]:
                await websocket.send_json({
                    "type": "ack", "seq": int(msg.get("seq", 0) or 0),
                    "status": "rejected", "effect": guard["reason"],
                    "live_allowed": False})
                continue
            t0 = time.perf_counter()
            action = str(msg.get("action", ""))
            effect_ok = action in ALLOWED_ACTIONS
            event = _tracker.publish({"action": action,
                                      "target": msg.get("target", ""),
                                      "from": device}, fencing_token=1)
            # Fan-out: aynı seq'li olay TÜM bağlı cihazlara gider (SSOT).
            for connected_ws in list(_CONNECTIONS.values()):
                for target_ws in list(connected_ws):
                    try:
                        await target_ws.send_json(event)
                    except Exception:
                        pass  # kopan bağlantı catch-up ile telafi edilir
            await websocket.send_json(build_ack(
                event["seq"], effect_ok,
                f"{action}:{msg.get('target', '')}").model_dump())
            _LATENCY.add(device, (time.perf_counter() - t0) * 1000.0)
    except WebSocketDisconnect:
        return
    finally:
        _CONNECTED[device] = max(0, int(_CONNECTED.get(device, 1)) - 1)
        if device in _CONNECTIONS:
            _CONNECTIONS[device].discard(websocket)


@app.post("/portfolio/refresh")
async def portfolio_refresh() -> dict[str, object]:
    """Meta ::DEV19 — gerçek BTC/ETH verisiyle portföyü yenile (salt OKUMA)."""
    from ui.portfolio_feed import refresh_all
    return refresh_all()


@app.get("/export")
async def export(format: str = Query(default="json"),
                 limit: int = Query(default=500, ge=1, le=5000)):
    """Meta ::DEV18 — salt okunur CSV/JSON dışa aktarma (dosya yazılmaz)."""
    if str(format).lower() == "csv":
        return PlainTextResponse(export_csv(limit), media_type="text/csv")
    return PlainTextResponse(export_json(limit), media_type="application/json")


@app.get("/portfolio")
async def portfolio() -> dict[str, object]:
    """Meta ::DEV17 — çoklu sembol paper portföy (salt okunur, NET sonrası)."""
    return portfolio_snapshot()


@app.get("/varliklar")
async def varliklar() -> dict[str, object]:
    """GERÇEK varlıklar: alış/satış, alınmış vs anlık değer, komisyon.
    Windows Streamlit ve Android aynı şemayı kullanır (salt okunur)."""
    from ui.gercek_varliklar import snapshot as gercek_varlik_snapshot

    return gercek_varlik_snapshot()


@app.get("/changes")
async def changes(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, object]:
    """Meta ::DEV16 — uygulama içi değişim uyarıları (push YOK)."""
    return detect_changes(limit)


@app.get("/suggestions")
async def suggestions(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, object]:
    """Meta ::DEV14 — parametre önerileri (salt okunur, ASLA uygulanmaz)."""
    return suggest_params(limit)


@app.get("/history")
async def history(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, object]:
    """Meta ::DEV13 — run geçmişi (NET + NO-GO nedenleri), salt okunur."""
    return run_history(limit)


@app.get("/health/panel")
async def health_panel() -> dict[str, object]:
    """Meta ::DEV11 — tek sayfa sağlık paneli (salt okunur). NO-GO korunur."""
    ds = decision_snapshot(100)
    counts: dict[str, int] = {}
    for d in ds.get("decisions", []):
        k = str(d.get("reason_code") or "bilinmeyen")
        counts[k] = counts.get(k, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "paper_only": True,
            "latency": _LATENCY.report(),
            "sync": {"head_seq": _tracker.head_seq,
                     "connected": dict(_CONNECTED)},
            "decisions": {"count": ds.get("count", 0),
                          "top_reasons": [{"reason": r, "count": n}
                                          for r, n in ranked]}}


@app.get("/decisions")
async def decisions(limit: int = Query(default=20, ge=1, le=100)) -> dict[str, object]:
    """Meta ::DEV10 — karar denetim izi (salt okunur). NO-GO korunur."""
    return decision_snapshot(limit)


@app.get("/metrics")
async def metrics(device: str | None = Query(default=None)) -> dict[str, object]:
    """WS gecikme bütçesi — <500 ms p95 (Meta ::DEV6)."""
    return _LATENCY.report(device)


@app.get("/sync")
async def sync(after_seq: int = 0) -> dict[str, object]:
    """Gap-recovery: cihazın gördüğü seq'den sonraki olayları döndürür."""
    events = _tracker.after(after_seq)
    return {"ok": True, "events": events, "head_seq": _tracker.head_seq,
            "live_allowed": False}


@app.get("/state")
async def state() -> dict[str, object]:
    return {"last_seen": {"mobil": _tracker.last_seen("mobil"),
                           "masaustu": _tracker.last_seen("masaustu")},
            "connected": dict(_CONNECTED),
            "confirmed": {"mobil": _tracker.confirmed("mobil"),
                           "masaustu": _tracker.confirmed("masaustu")},
            "events": len(_tracker._events), "live_allowed": False}


def run() -> None:  # pragma: no cover - gerçek sunucu başlatma
    import uvicorn

    try:
        import uvloop  # Linux/Docker; Windows'ta yok, asyncio'ya düşer
        uvloop.install()
    except ImportError:
        pass
    uvicorn.run("backend.app.main:app", host="0.0.0.0", port=8000,
                log_level="info")
