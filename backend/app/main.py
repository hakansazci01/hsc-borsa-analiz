# HSC Borsa Analiz - Windows Backend (FastAPI)
# Main application with all REST endpoints + WebSocket
import asyncio
import html as _html
import json
import logging
import sys
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Query, Body, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import (PlainTextResponse, JSONResponse, HTMLResponse,
                               RedirectResponse, StreamingResponse)
from pydantic import BaseModel
from sqlalchemy import text

# Çift mod import desteği: bu dosya hem `backend/` içinden `app.main` hem de
# kökten `backend.app.main` olarak import edilebilir. Alttaki `app.*` importları
# backend dizinini yolun başına koyar; aksi halde kökteki Flutter `app/`
# paketiyle çakışıp `No module named 'app.core'` hatası verilir (test toplama
# hatasının kök nedeni, 2026-12-08).
import pathlib as _pathlib

_backend_dir = str(_pathlib.Path(__file__).resolve().parent.parent)
if _backend_dir not in sys.path:
    sys.path.insert(0, _backend_dir)
# Kökteki Flutter `app/` daha önce import edilmişse (namespace paket) top-level
# `app` backend'i gölgeler. O paketin yoluna backend/app'i ekle → import sırası
# fark etmez (tek başına koşan testlerde de çalışır).
_app_mod = sys.modules.get("app")
if _app_mod is not None and hasattr(_app_mod, "__path__"):
    _backend_app = str(_pathlib.Path(__file__).resolve().parent)
    if _backend_app not in list(getattr(_app_mod, "__path__", []) or []):
        _app_mod.__path__.append(_backend_app)  # type: ignore[attr-defined]

from app.core.config import settings

# Cihaz aynası komut yetkileri — TEK kaynak ui.session_mirror (yalnızca okunur
# yönlendirme; emir/para hareketi içeren eylem yoktur). Backend bağımsız
# koşarken aynı sözleşme yedek tuple ile korunur.
try:
    from ui.session_mirror import ALLOWED_ACTIONS
except Exception:  # noqa: BLE001 - ui yoksa da sözleşme aynı kalır
    ALLOWED_ACTIONS = ("navigate", "status_request", "focus_page",
                       "pause_monitor", "alert_notify")

# ORK-2 seq takipçisi: /ws/seq komutları buradan yayınlanır, /state ve /sync
# uçları aynı defteri okur (testler main_mod._tracker'ı izole değiştirebilir).
from app.core.protocol import SequenceTracker, build_ack
from app.core.command_ttl import CommandReplayGuard
from app.core.services import container
# Type imports for container resolution
from app.services.data_feeds import DataFeedManager
from app.services.signal_engine import SignalEngine
from app.services.portfolio import PortfolioService
from app.services.optimization import OptimizationService
from app.services.experiment import ExperimentLogService, ExperimentService
from app.services.alarm_service import AlarmService
from app.services.install_bridge import InstallBridgeService, MobileAuthService
from app.core.chart_service import ChartService, ChartTimeframe

_tracker = SequenceTracker()
_REPLAY_GUARD = CommandReplayGuard()
_CONNECTIONS: Dict[str, Any] = {}
_CONNECTED: Dict[str, int] = {}
from app.core.database import init_db, close_db, get_engine, get_session
from app.ws.manager import manager, BroadcastMessage
# P0-12 kapanışı — silinen salt-okunur uçların GERÇEK kaynakları (uydurma veri yok).
from app.core.bot_audit import snapshot as bot_audit
from app.core.go_gap import snapshot as go_gap
# P0-13 — tek P&L kaynağı (ui.pnl_source dolum defteri).
from app.core.pnl import snapshot as pnl_snapshot

# Resolve services from container (lazy, test-overridable)
def _feed_manager():
    return container.get(DataFeedManager)

def _signal_engine():
    return container.get(SignalEngine)

def _portfolio_service():
    return container.get(PortfolioService)

def _optimization_service():
    return container.get(OptimizationService)

def _experiment_log_service():
    return container.get(ExperimentLogService)

def _experiment_service():
    return container.get(ExperimentService)

def _alarm_service():
    return container.get(AlarmService)

def _install_bridge_service():
    return container.get(InstallBridgeService)

def _mobile_auth_service():
    return container.get(MobileAuthService)

def _chart_service():
    return container.get(ChartService)

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.logging.level),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(settings.logging.file),
    ],
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    logger.info("Starting HSC Borsa Analiz Backend...")

    # Statik/Pool tek bağlantısında ortak DB yazma kilidi TestClient/yeni event
    # loop'lar arasında eski loop'a bağlı kalmasın: her lifespan başında tazele.
    import app.services.data_feeds as _df
    import app.services.portfolio as _pf
    import app.services.signal_engine as _se

    _db_lock = asyncio.Lock()
    _df._db_write_lock = _db_lock
    _pf._db_write_lock = _db_lock
    _se._db_write_lock = _db_lock

    # Initialize database
    await init_db()
    logger.info("Database initialized")

    # Initialize services via container
    await _portfolio_service().initialize()
    logger.info("Portfolio service initialized")

    # Create data feeds from config
    _feed_manager().create_feeds_from_config()
    await _feed_manager().start_all()
    logger.info("Data feeds started")

    # Start signal engine
    _signal_engine().start()
    logger.info("Signal engine started")

    # Start optimization service
    _optimization_service().start()
    logger.info("Optimization service started")

    # Start portfolio service loop
    _portfolio_service().start()
    logger.info("Portfolio service loop started")

    # Initialize alarm service
    global alarm_service
    alarm_service = _alarm_service()
    await alarm_service.initialize(ws_client=None, chart_service=_chart_service())
    logger.info("Alarm service initialized")

    # Register WebSocket command handlers
    manager.register_command_handler("status_request", handle_status_request)
    manager.register_command_handler("focus_page", handle_focus_page)
    manager.register_command_handler("pause_monitor", handle_pause_monitor)
    manager.register_command_handler("fcm_token", handle_fcm_token)

    logger.info("Backend startup complete")

    yield

    # Shutdown
    logger.info("Shutting down...")
    _signal_engine().stop()
    _optimization_service().stop()
    _portfolio_service().stop()
    await _feed_manager().stop_all()
    await manager.shutdown()
    await asyncio.sleep(1)  # arka plan görevlerinin sorguları bitsin (pool yarışı)
    await close_db()
    logger.info("Shutdown complete")


app = FastAPI(
    title="HSC Borsa Analiz Backend",
    description="Paper trading terminal backend for mobile/Windows",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.server.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom middleware stack
from app.core.middleware import setup_middleware
setup_middleware(app)

# Uzak (tünel/internet) erişimde kimlik: yerel ağ serbest, uzak yol token ister.
_UZAK_SERBEST = ("/health", "/auth/login", "/auth/verify", "/apk")


def _istemci_uzak_mi(host: str) -> bool:
    """İstemci IP'si özel/loopback/link-local DEĞİLSE uzak say.

    Vekil başlığı yokken (ör. yönlendirici portu doğrudan dışarı açtığında)
    istek yerel sanılmasın. IP okunamıyorsa (ör. test istemcisi) karar
    başlık kuralına bırakılır: ``False`` döner, davranış değişmez.
    """
    import ipaddress

    try:
        ip = ipaddress.ip_address(str(host or "").split("%", 1)[0])
    except ValueError:
        return False
    return not (ip.is_private or ip.is_loopback or ip.is_link_local)


@app.middleware("http")
async def _uzak_erisim_kimligi(request: Request, call_next):
    """X-Forwarded-For / CF-Connecting-IP varsa (yani istek internetten
    geldiyse) geçerli oturum token'ı şart. Yerel ağdaki mobil istemci
    davranışı DEĞİŞMEZ."""
    uzak = bool(request.headers.get("cf-connecting-ip")
                or request.headers.get("x-forwarded-for"))
    if not uzak:
        uzak = _istemci_uzak_mi(
            request.client.host if request.client else "")
    if uzak and request.url.path not in _UZAK_SERBEST:
        token = (request.headers.get("X-HSC-Token")
                 or request.cookies.get("hsc_token") or "")
        # WebSocket istemcileri (mobil) başlık gönderemez: WS yolunda token
        # sorgu parametresinden de kabul edilir; yine doğrulanır.
        if not token and request.url.path.startswith("/ws"):
            token = request.query_params.get("token", "")
        ok = False
        if token:
            try:
                ok = bool(await _mobile_auth_service().verify_token(token))
            except Exception:
                ok = False
        if not ok:
            return JSONResponse(
                status_code=401,
                content={"ok": False, "error": "kimlik gerekli",
                         "verdict": "NO-GO", "live_allowed": False})
    return await call_next(request)


#: İstek gövdesi üst sınırı (JSON uçları; dosya yükleme yok).
MAX_GOVDE_BAYT = 2_000_000


@app.middleware("http")
async def _govde_siniri(request: Request, call_next):
    """Çok büyük gövdeyi işleme almadan 413 + tutarlı Türkçe JSON döndür."""
    try:
        uzunluk = int(request.headers.get("content-length") or 0)
    except (TypeError, ValueError):
        uzunluk = 0
    if uzunluk > MAX_GOVDE_BAYT:
        return JSONResponse(status_code=413, content={
            "ok": False, "reason": "govde_cok_buyuk",
            "mesaj": f"İstek gövdesi çok büyük (>{MAX_GOVDE_BAYT} bayt).",
            "verdict": "NO-GO", "live_allowed": False})
    return await call_next(request)


@app.middleware("http")
async def _guvenlik_basliklari(request: Request, call_next):
    """Standart sertleştirme başlıkları (OWASP önerisi)."""
    yanit = await call_next(request)
    yanit.headers.setdefault("X-Content-Type-Options", "nosniff")
    yanit.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    yanit.headers.setdefault("Referrer-Policy", "no-referrer")
    yanit.headers.setdefault("Cache-Control", "no-store")
    yanit.headers.setdefault("Permissions-Policy", "camera=(), microphone=()")
    return yanit


# ============================================================
# WebSocket Endpoint
# ============================================================

async def _ws_kimlik(websocket: WebSocket) -> bool:
    """Uzak (tünel) WS el sıkışmasında token şart; yerel ağ serbest.

    HTTP ara katmanı WebSocket kapsamında çalışmaz; bu kontrol onun
    WS karşılığıdır. Token: X-HSC-Token başlığı veya hsc_token çerezi.
    """
    basliklar = websocket.headers
    uzak = bool(basliklar.get("cf-connecting-ip")
                or basliklar.get("x-forwarded-for"))
    if not uzak:
        uzak = _istemci_uzak_mi(
            websocket.client.host if websocket.client else "")
    if not uzak:
        return True
    token = str(basliklar.get("x-hsc-token") or "")
    if not token:
        for parca in str(basliklar.get("cookie") or "").split(";"):
            if parca.strip().startswith("hsc_token="):
                token = parca.split("=", 1)[1].strip()
    if not token:
        # Mobil WS istemcileri başlık gönderemez: sorgu parametresi de kabul.
        token = str(websocket.query_params.get("token") or "")
    if not token:
        return False
    try:
        return bool(await _mobile_auth_service().verify_token(token))
    except Exception:
        return False


@app.websocket("/ws")
async def websocket_echo_endpoint(websocket: WebSocket):
    """Basit echo ucu (test/iskelet): gelen metni JSON olarak geri yollar."""
    if not await _ws_kimlik(websocket):
        await websocket.close(code=4401)
        return
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            await websocket.send_json(
                {"type": "echo", "data": data, "live_allowed": False})
    except WebSocketDisconnect:
        return


@app.websocket("/ws/seq")
async def websocket_endpoint(websocket: WebSocket, device: str = Query("mobil")):
    """Seq'li WS: komutlar _tracker'a yayınlanır, her bağlı cihaza fan-out olur.

    Komut dışı mesajlar mevcut manager akışına devredilir. İzinli eylem
    listesi dışındaki komut yayınlanmaz; yalnızca pending ack döner.
    """
    import json as _json

    if not await _ws_kimlik(websocket):
        await websocket.close(code=4401)
        return
    await manager.connect(websocket, device)
    _CONNECTIONS[device] = websocket
    _CONNECTED[device] = int(_CONNECTED.get(device, 0)) + 1
    try:
        for _ev in _tracker.catch_up(device):
            await websocket.send_json(_ev)
        while True:
            data = await websocket.receive_text()
            try:
                msg = _json.loads(data)
            except (ValueError, TypeError):
                await manager.handle_message(device, data)
                continue
            if not isinstance(msg, dict) or msg.get("type") != "command":
                if isinstance(msg, dict) and msg.get("type") == "ack":
                    _tracker.apply(device, int(msg.get("seq") or 0),
                                   effect_ok=(msg.get("status") == "done"))
                await manager.handle_message(device, data)
                continue
            action = str(msg.get("action") or "")
            if action == "fcm_token":
                # Bildirim token'i EMIR degil: seq/replay korumasina takilmaz.
                await manager.handle_message(device, data)
                continue
            _gres = await _REPLAY_GUARD.guard(msg)
            if _gres.get("duplicate"):
                await websocket.send_json(
                    {"type": "ack", "seq": int(msg.get("seq") or 0),
                     "status": "rejected",
                     "effect": "duplicate_client_order_id",
                     "live_allowed": False})
                continue
            if not _gres.get("ok"):
                await websocket.send_json(
                    {"type": "ack", "seq": int(msg.get("seq") or 0),
                     "status": "rejected",
                     "effect": str(_gres.get("reason") or "bayat_komut"),
                     "live_allowed": False})
                continue
            if action not in ALLOWED_ACTIONS:
                await websocket.send_json(
                    build_ack(int(msg.get("seq") or 0), False,
                              "eylem_yasak").model_dump())
                continue
            ev = _tracker.publish(
                {"from": device, "action": action,
                 "target": msg.get("target", "")},
                fencing_token=1)
            for _dev, _ws in list(manager.active_connections.items()):
                try:
                    await _ws.send_json(ev)
                except Exception:
                    pass
            await websocket.send_json(
                build_ack(int(ev["seq"]), True, "published").model_dump())
    except WebSocketDisconnect:
        manager.disconnect(device)
    except Exception as e:
        logger.error(f"WebSocket error for {device}: {e}")
        manager.disconnect(device)
    finally:
        if _CONNECTIONS.get(device) is websocket:
            _CONNECTIONS.pop(device, None)
        _CONNECTED[device] = max(0, int(_CONNECTED.get(device, 1)) - 1)


@app.get("/state")
async def get_state():
    """Bağlı cihazlar + seq defteri özeti (salt okunur)."""
    connected: Dict[str, int] = {"mobil": 0, "masaustu": 0}
    for _dev in list(manager.active_connections.keys()):
        connected[_dev] = connected.get(_dev, 0) + 1
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "events": _tracker.head_seq, "head_seq": _tracker.head_seq,
            "connected": connected}


@app.get("/sync")
async def get_sync(after_seq: int = Query(0)):
    """Seq açığı kurtarma: after_seq sonrası olaylar."""
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "head_seq": _tracker.head_seq,
            "events": _tracker.after(after_seq)}


async def handle_status_request(device: str, payload: Dict) -> bool:
    """Handle status_request command."""
    await manager.broadcast(
        action="focus_page",
        target="health",
        payload={"requested_by": device},
    )
    return True


async def handle_focus_page(device: str, payload: Dict) -> bool:
    """Handle focus_page command."""
    target = payload.get("target", "overview")
    await manager.broadcast(
        action="focus_page",
        target=target,
        payload={"requested_by": device},
        exclude={device},
    )
    return True


async def handle_pause_monitor(device: str, payload: Dict) -> bool:
    """Handle pause_monitor command."""
    # Would pause signal engine monitoring
    logger.info(f"Monitor pause requested by {device}")
    return True


async def handle_fcm_token(device: str, payload: Dict) -> bool:
    """Mobil cihazın FCM token'ını kaydet (bildirim göndermek için)."""
    from backend.app.services import fcm_push as _fp

    r = _fp.token_kaydet(payload.get("token") or "", cihaz=device,
                         kullanici=payload.get("user") or "")
    logger.info(f"FCM token kaydi: {r.get('ok')} ({r.get('adet', 0)} cihaz)")
    return bool(r.get("ok"))


# ============================================================
# Health & System Endpoints
# ============================================================

def _git_short_sha() -> str:
    """Çalışan kodun git kısa SHA'sı; git yoksa/başarısızsa 'unknown'."""
    try:
        import subprocess as _subprocess

        out = _subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(_pathlib.Path(__file__).resolve().parents[2]),
            capture_output=True, text=True, timeout=3, check=False,
        ).stdout.strip()
        return out or "unknown"
    except Exception:
        return "unknown"


#: Süreç başladığında bir kez hesaplanır (istek başına git çağrısı YOK).
APP_VERSION = _git_short_sha()
STARTED_AT = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@app.get("/health")
async def health():
    try:
        from ui import order_gate as _og

        _paper = bool(_og.status().get("paper_only", True))
    except Exception:
        _paper = True  # fail-closed: okunamazsa paper-only varsay
    return {"ok": True, "status": "ok", "paper_only": _paper,
            "live_allowed": False,
            "version": APP_VERSION, "started_at": STARTED_AT,
            "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/health/panel")
async def health_panel():
    """Health panel for mobile dashboard — gerçek panel bileşimi (mock YOK)."""
    from ui import health_panel as _hp

    data = dict(_hp.aggregate() or {})
    data.setdefault("ok", True)
    data.setdefault("paper_only", True)
    if "latency" not in data:
        try:
            from app.core.perf_dashboard import aggregate as _agg

            _ws = (dict(_agg() or {}).get("ws") or {})
            data["latency"] = {
                "p95_ms": _ws.get("p95_ms"),
                "within_budget": not bool(_ws.get("over", False)),
                "samples": int(_ws.get("samples") or 0),
            }
        except Exception:
            data["latency"] = {"p95_ms": None, "within_budget": True,
                               "samples": 0}
    _sync = dict(data.get("sync") or {})
    _sync.setdefault("head_seq", _tracker.head_seq)
    data["sync"] = _sync
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


# ============================================================
# Decisions & History
# ============================================================

@app.get("/decisions")
async def get_decisions(limit: int = Query(5, ge=1, le=100)):
    # Tek kaynak: karar defteri (core.decision_audit) — DB tablosu değil.
    from app.core.decision_audit import recent as _recent
    from app.core.decision_audit import snapshot as _snap

    data = dict(_snap(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return {**data, "decisions": _recent(limit)}


@app.get("/history")
async def get_history(limit: int = Query(30, ge=1, le=200)):
    from app.core.run_history import history as _hist

    data = dict(_hist(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


# ============================================================
# Suggestions & Changes
# ============================================================

@app.get("/suggestions")
async def get_suggestions(limit: int = Query(100, ge=1, le=500)):
    # Gerçek öneriler çekirdek motorundan (param_versions metrikleri); sahte başlık YOK.
    from app.core.suggestions import suggest as _suggest

    data = dict(_suggest(limit) or {})
    return {"ok": True, **data}


@app.get("/changes")
async def get_changes(limit: int = Query(10, ge=1, le=500)):
    from app.core.change_notifier import detect as _detect

    data = dict(_detect(limit) or {})
    data.setdefault("ok", True)
    return data


# ============================================================
# Portfolio & Varlıklar
# ============================================================

@app.get("/portfolio")
async def get_portfolio():
    # Tek kaynak: çekirdek portföy özeti (core.portfolio); pnl ayrıca tek P&L kaynağından.
    from app.core.portfolio import snapshot as _psnap

    data = dict(_psnap() or {})
    return {**data, "pnl": pnl_snapshot()}


@app.get("/pnl")
async def get_pnl():
    """Tek P&L kaynağı (P0-13/14) — SQL önce, boşsa açık json_fallback."""
    return pnl_snapshot()


@app.get("/trades")
async def get_trades(limit: int = Query(200, ge=1, le=1000),
                     symbol: Optional[str] = None,
                     status: Optional[str] = None):
    """P0-14 — işlem geçmişi SQL `trades` tablosundan sorgulanır."""
    from app.core.trade_repo import pending_count, query as trade_query

    sonuc = trade_query(limit=limit, symbol=symbol, status=status)
    return {**sonuc, "pending": pending_count()}


@app.post("/portfolio/refresh")
async def refresh_portfolio():
    # Gerçek sembol verisiyle yenileme (core portfolio_feed ile aynı sözleşme).
    from ui import portfolio_feed as _pfeed

    data = dict(_pfeed.refresh_all() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/varliklar")
async def get_varliklar():
    varliklar = await _portfolio_service().get_varliklar()
    if varliklar:
        return varliklar
    return {"ok": False}


# ============================================================
# Export & Risk
# ============================================================

@app.get("/export")
async def export_data(format: str = Query("csv"),
                      limit: int = Query(500, ge=1, le=5000)):
    """Dışa aktarım: ?format=json → JSON (tek kaynak), varsayılan CSV metni."""
    from app.core.export import to_csv as _to_csv
    from app.core.export import to_json as _to_json

    if str(format).lower() == "json":
        import json as _json

        out = _to_json(limit)
        # core.to_json metin döner; JSON cevabı için sözlüğe çevir
        return _json.loads(out) if isinstance(out, str) else out
    return PlainTextResponse(_to_csv(limit), media_type="text/csv")


@app.get("/risk")
async def get_risk(limit: int = Query(100, ge=1, le=5000)):
    from app.core.risk_metrics import metrics as _metrics

    data = dict(_metrics(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return data


# ============================================================
# Weekly, Param Versions, Regressions
# ============================================================

@app.get("/weekly")
async def get_weekly(limit: int = Query(20, ge=1, le=366)):
    from app.core.weekly_summary import summary as _summary

    data = dict(_summary(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/params/versions")
@app.get("/param_versions")
async def get_param_versions(limit: int = Query(20, ge=1, le=200)):
    # Tek kaynak: ui.param_versions defteri (append-only JSONL).
    from ui import param_versions as _pv

    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "versions": _pv.versions(limit)}


@app.post("/param_versions/rollback")
async def rollback_param_version(target_version: int = Body(..., embed=True)):
    async with get_session() as session:
        # Deactivate current
        await session.execute(text("UPDATE param_versions SET is_active = 0 WHERE is_active = 1"))
        # Activate target
        result = await session.execute(
            text("UPDATE param_versions SET is_active = 1 WHERE version = :v"),
            {"v": target_version},
        )
        await session.commit()

        if result.rowcount > 0:
            return {"ok": True}
    return {"ok": False, "reason": "Sürüm bulunamadı"}


@app.post("/params/rollback/{version}")
async def rollback_param_version_path(version: int):
    """Flutter yolu: POST /params/rollback/{version} (ui defteri)."""
    from ui import param_versions as _pv

    return _pv.rollback(version)


@app.get("/regressions")
async def get_regressions(limit: int = Query(20, ge=1, le=500)):
    # Gerçek regresyon uyarıları çekirdek motordan (uygulanan düzeltme YOK).
    from app.core.regression_alerts import analyze as _analyze

    data = dict(_analyze(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


# ============================================================
# Performance, Freshness, Journal, Audit Report
# ============================================================

@app.get("/perf")
async def get_perf():
    # Gerçek ölçümler (mock YOK): perf_dashboard agregası, fail-closed NO-GO.
    from app.core.perf_dashboard import aggregate as _perf_aggregate

    data = dict(_perf_aggregate() or {})
    data["ok"] = True
    data["live_allowed"] = False
    return data


@app.get("/freshness")
async def get_freshness():
    # Check latest market data timestamp
    # Salt-okunur sorgu: bağlantı üzerinden (commit-on-exit oturumu açık
    # imleç/pool kalıntısında "SQL statements in progress" veriyordu).
    async with get_engine().connect() as conn:
        result = await conn.execute(
            text("SELECT MAX(timestamp) FROM market_data")
        )
        latest = result.scalar()
        result.close()

    if latest:
        if isinstance(latest, str):
            latest = datetime.fromisoformat(latest)
        # Ensure latest is timezone-aware
        if latest.tzinfo is None:
            latest = latest.replace(tzinfo=timezone.utc)
        else:
            latest = latest.astimezone(timezone.utc)
        age_sec = (datetime.now(timezone.utc) - latest).total_seconds()
        stale = age_sec > 300  # 5 minutes
    else:
        age_sec = 999999
        stale = True

    return {"ok": True, "stale": stale, "ageSec": age_sec,
            "verdict": "NO-GO", "live_allowed": False,
            "evidence": {"status": "BAYAT" if stale else "TAZE",
                         "age_sec": age_sec, "stale": stale}}


@app.get("/order/rehearsal")
async def order_rehearsal(symbol: str = Query("BTC_TRY"),
                          side: str = Query("BUY"),
                          notional_try: float = Query(100.0, gt=0),
                          post_only: bool = Query(False),
                          algo: str = Query("")):
    """Canlı fiyat+filtrelerle emir provası — asla gönderim yapmaz."""
    from ui import order_rehearsal as _or

    return _or.rehearse(symbol, side, notional_try, post_only=post_only,
                        algo=algo)


@app.get("/price/check")
async def price_check_endpoint(symbol: str = "BTC_TRY"):
    """Çoklu borsa çapraz fiyat (salt okunur, emir yok, NO-GO)."""
    from ui import price_crosscheck as _pcc

    return _pcc.crosscheck(symbol)


@app.get("/journal")
async def get_journal(limit: int = Query(50, ge=1, le=200)):
    # Tek kaynak: karar günlüğü çekirdeği (core.decision_journal).
    from app.core.decision_journal import journal as _journal

    data = dict(_journal(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/report")
@app.get("/audit_report")
async def get_audit_report(limit: int = Query(10, ge=1, le=500)):
    # Gerçek denetim raporu (HTML gömülü JSON) çekirdek üreticiden gelir.
    from app.core.audit_report import build as _build

    data = dict(_build(limit) or {})
    data.setdefault("ok", True)
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/report_copy", response_class=PlainTextResponse)
async def get_report_copy():
    async with get_session() as session:
        result = await session.execute(
            text("SELECT * FROM decisions ORDER BY seq DESC LIMIT 100")
        )
        rows = result.fetchall()
        result.close()

    lines = ["# HSC Audit Report", f"Generated: {datetime.now(timezone.utc).isoformat()}", ""]
    for r in rows:
        lines.append(f"SEQ:{r.seq} | {r.reason_code} | {r.fingerprint} | {r.status} | NET:{r.net:.2f}")

    return "\n".join(lines)


# ============================================================
# Timeframes, Suggestions V2, Overview, Digest
# ============================================================

@app.get("/timeframes")
async def get_timeframes():
    # Sabit aralık listesi (ölçülmüş net DEĞİLDİR; kaynak: static)
    return {
        "ok": True,
        "verdict": "NO-GO",
        "live_allowed": False,
        "source": "static",
        "rows": [
            {"interval": "5m", "net": 12.5},
            {"interval": "15m", "net": -8.3},
            {"interval": "1h", "net": 45.2},
            {"interval": "4h", "net": 120.7},
        ],
    }


@app.get("/suggestions/v2")
@app.get("/suggestions_v2")
async def get_suggestions_v2():
    # Gerçek öneriler /suggestions'tan gelir (sahte başlık YOK).
    data = await get_suggestions(limit=100)
    actions = [
        {"code": s.get("code", ""), "title": s.get("title", ""),
         "applied": bool(s.get("applied", False))}
        for s in (data.get("suggestions") or [])
    ]
    return {"ok": True, "count": len(actions), "actions": actions,
            "verdict": "NO-GO", "live_allowed": False}


@app.get("/btc/assistant")
async def get_btc_assistant(symbol: str = Query("BTC_TRY")):
    """BTC akıllı asistanı — yalnızca danışmanlık çıktısı (emir ucu değildir)."""
    try:
        from ui import btc_asistan as _ba

        data = _ba.analiz(symbol)
        try:
            data["arka_plan"] = _ba.durum_oku(symbol)
        except Exception:
            data["arka_plan"] = {}
        return data
    except Exception as exc:  # fail-soft: asistan çökse bile dürüst BEKLE döner
        return {
            "ok": False,
            "symbol": str(symbol).upper(),
            "decision": "BEKLE",
            "lehte": [],
            "aleyhte": [f"asistan hatası: {type(exc).__name__}"],
            "gecersizlestiren": [],
            "paper_only": True,
            "live_allowed": False,
            "verdict": "NO-GO",
        }


@app.get("/overview")
async def get_overview():
    freshness = await get_freshness()
    risk = await _portfolio_service().risk.calculate_risk_snapshot()
    latest_dec = await get_decisions(1)
    _decisoes = latest_dec.get("decisions") or []
    _reg = await get_regressions(limit=20)

    return {
        "ok": True,
        "verdict": "NO-GO",
        "live_allowed": False,
        "health": {"status": "ok",
                   "freshness": "TAZE" if not freshness.get("stale") else "BAYAT"},
        "risk": {
            "max_drawdown": risk.drawdown if risk else None,
            "volatility": risk.volatility if risk else None,
            "concentration": {"symbol": risk.top_symbol if risk else "—",
                              "share": risk.share if risk else 0},
            "samples": risk.samples if risk else 0,
        },
        "last_decision": _decisoes[0] if _decisoes else None,
        "freshness": "TAZE" if not freshness.get("stale") else "BAYAT",
        "drawdown": risk.drawdown if risk else None,
        "last_net": _decisoes[0].get("net") if _decisoes else None,
        "last_reason": _decisoes[0].get("reason_code", "") if _decisoes else "",
        "regressions": _reg.get("alerts", []),
    }


@app.get("/digest")
async def get_digest(limit: int = Query(50, ge=1, le=500)):
    # Gerçek günlük özet çekirdek motordan (sabit top_reason YOK).
    from app.core.daily_digest import digest as _digest

    data = dict(_digest(limit) or {})
    if not data.get("top_reason"):
        _tops = data.get("top_reasons") or []
        data["top_reason"] = _tops[0].get("reason", "") if _tops else ""
    data.setdefault("net_total", data.get("net", 0))
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


# ============================================================
# GO Gap, Experiment Plan/Log, Evidence Suggest
# ============================================================

# ---------------------------------------------------------------- P0-12 kapanışı
# Commit edilmemiş WIP'te silinen dört salt-okunur uç ESKİ davranışıyla geri.
# Kaynaklar gerçek modüller: ui.bot_audit / ui.order_gate / ui.gate_alerts /
# ui.go_gap. Hiçbiri emir göndermez; hepsi NO-GO döner.

@app.get("/bot/audit")
async def bot_audit_endpoint():
    """Meta ::DEV73 — bot emir güvenliği denetimi (salt okunur)."""
    return bot_audit()


@app.get("/gate/status")
async def gate_status_endpoint():
    """Meta + Gemini ::DEV86 — merkezi emir kapısı durumu (salt okunur)."""
    from ui import order_gate as _gate

    state = _gate.status()
    state["go"] = False
    state["verdict"] = "NO-GO"
    state["live_allowed"] = False
    return state


@app.get("/gate/alerts")
async def gate_alerts_endpoint():
    """Meta + Gemini ::DEV89 — kilit alarm/log kuralları (salt okunur)."""
    from ui import gate_alerts

    return gate_alerts.snapshot()


@app.get("/go-gap")
async def go_gap_endpoint():
    """Meta ::DEV43 — GO eşik açığı (salt okunur, GO vermez)."""
    return go_gap()


@app.get("/go_gap")
async def get_go_gap():
    gap = await _experiment_log_service().get_go_gap()
    return gap


@app.get("/experiment-plan")
@app.get("/experiment_plan")
async def get_experiment_plan():
    # Gerçek plan çekirdeği (core.experiment_plan) — DB özeti değil.
    from app.core.experiment_plan import snapshot as _psnap

    data = dict(_psnap() or {})
    data.setdefault("ok", True)
    return data


@app.get("/experiment-log")
@app.get("/experiment_log")
async def get_experiment_log(limit: int = Query(20, ge=1, le=200)):
    # Tek kaynak: kanıt günlüğü çekirdeği (core.experiment_log).
    from app.core.experiment_log import snapshot as _esnap

    data = dict(_esnap(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return data


@app.post("/experiment-log")
@app.post("/experiment_log")
async def post_experiment_log(data: Dict[str, Any] = Body(...)):
    # Gövde: {"evidence": {...}, "actor": "..."} — alanlar çekirdekte temizlenir.
    from app.core.experiment_log import record as _record

    ev = data.get("evidence") if isinstance(data, dict) else None
    if not isinstance(ev, dict):
        ev = data if isinstance(data, dict) else {}
    actor = str(data.get("actor") or "mobil") if isinstance(data, dict) else "mobil"
    result = dict(_record(ev, actor) or {})
    result.setdefault("verdict", "NO-GO")
    result.setdefault("live_allowed", False)
    return result


@app.get("/evidence/suggest")
@app.get("/evidence_suggest")
async def get_evidence_suggest(criterion: str = Query(...)):
    # Gerçek öneri üretimi çekirdekten (core.evidence_suggest).
    from app.core.evidence_suggest import suggest as _suggest

    data = dict(_suggest(criterion) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return data


# ============================================================
# Install Bridge, Budget Panel, Global Markets, Data Reliability
# ============================================================

@app.post("/install_bridge")
async def create_install_bridge(
    target: str = Body(...),
    phone: Optional[str] = Body(None),
):
    result = await _install_bridge_service().create_token(target, phone)
    return {"ok": True, **result}


@app.get("/install_bridge/status")
async def get_install_status():
    status = await _install_bridge_service().get_status()
    return {"ok": True, **status}


@app.post("/auth/login")
async def auth_login(username: str = Body(...), password: str = Body(...)):
    """Mobil giriş — kimlik ui.auth defterinden doğrulanır (kodda gömülü yok)."""
    token = await _mobile_auth_service().login(username, password)
    return {"ok": token is not None, "token": token or "",
            "verdict": "NO-GO", "live_allowed": False}


@app.get("/auth/verify")
async def auth_verify(token: str = Query("")):
    ok = await _mobile_auth_service().verify_token(token) if token else False
    return {"ok": bool(ok), "verdict": "NO-GO", "live_allowed": False}


@app.get("/data/freshness/policy")
async def data_freshness_policy():
    """Veri tazelik politikası (Dart DataReliabilityClient sözleşmesi)."""
    from ui.data_freshness import MAX_RETRY_DELAY
    from app.core.chart_service import ChartTimeframe

    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "timeframes": [tf.value for tf in ChartTimeframe],
            "max_delay_sec": float(MAX_RETRY_DELAY)}


@app.get("/global/validate")
async def global_validate():
    """Küresel sembol evreni doğrulaması — çekirdek motor (core.global_markets)."""
    from app.core.global_markets import validate as _validate

    data = dict(_validate() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return data


@app.get("/performance/panel")
async def performance_panel():
    """Performans bütçe paneli — gerçek ölçümler (core.performance_panel)."""
    from app.core.performance_panel import snapshot as _psnap

    data = dict(_psnap() or {})
    data.setdefault("ok", True)
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return data


def _apk_range_response(path, range_header=None):
    """APK yanıtı: tam (FileResponse) veya Range dilimi (206 + Content-Range)."""
    from fastapi.responses import FileResponse

    size = path.stat().st_size
    media = "application/vnd.android.package-archive"
    headers = {"Content-Disposition": 'attachment; filename="hsc.apk"',
               "Accept-Ranges": "bytes"}
    if range_header and str(range_header).startswith("bytes="):
        spec = str(range_header)[6:].split(",")[0].strip()
        start_s, _, end_s = spec.partition("-")
        try:
            start = int(start_s) if start_s else 0
        except ValueError:
            start = 0
        try:
            end = int(end_s) if end_s else size - 1
        except ValueError:
            end = size - 1
        start = max(0, min(start, size - 1))
        end = max(start, min(end, size - 1))
        length = end - start + 1

        def _gen():
            with open(path, "rb") as fh:
                fh.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fh.read(min(65536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        return StreamingResponse(
            _gen(), status_code=206, media_type=media,
            headers={**headers,
                     "Content-Range": f"bytes {start}-{end}/{size}",
                     "Content-Length": str(length)})
    return FileResponse(path, media_type=media, filename="hsc.apk",
                        headers=headers)


@app.get("/app/version")
async def app_version():
    """Mobil APK sürüm bilgisi — uygulama içi güncelleme kontrolü için.

    Salt okunur; emir yetkisi vermez (NO-GO). Sürüm app/pubspec.yaml'dan,
    boyut/SHA kurulum köprüsünden gelir.
    """
    import pathlib as _pl

    from ui import install_bridge as _ib

    surum = ""
    try:
        pub = (_pl.Path(__file__).resolve().parents[2] / "app" / "pubspec.yaml")
        for satir in pub.read_text(encoding="utf-8").splitlines():
            if satir.strip().startswith("version:"):
                surum = satir.split(":", 1)[1].strip()
                break
    except OSError:
        surum = ""
    mf = _ib.manifest()
    from ui import mobil_surum as _ms
    return {"ok": bool(surum) and bool(mf.get("ok")), "version": surum,
            "min_supported": _ms.MIN_DESTEKLENEN,
            "apk_sha256": mf.get("sha256"), "apk_size": mf.get("size"),
            "apk_url": "/apk", "verdict": "NO-GO", "live_allowed": False,
            "not": "sürüm bilgisidir; emir yetkisi değildir"}


@app.get("/orders/open")
async def get_open_orders():
    """Borsadaki açık emirler (salt okunur) + niyet defteriyle mutabakat.

    Emir göndermez; yalnızca sorgular. Mutabakat, defterdeki niyetleri
    borsadaki gerçek emir durumuyla karşılaştırır.
    """
    from ui import binance_tr_bot as _bt
    from ui import emir_defteri as _ed
    from ui import order_gateway as _gw

    liste: list = []
    ok = False
    try:
        ok, data = _bt._request(_gw.ORDER_PATH, signed=True)
        if ok and isinstance(data, dict):
            liste = ((data.get("data") or {}).get("list") or [])
    except Exception:
        ok = False
    mutabakat: dict = {}
    try:
        def _sorgu(sembol: str, kimlik: str) -> dict:
            for e in liste:
                if not isinstance(e, dict):
                    continue
                if str(e.get("clientOrderId") or "") == str(kimlik) or \
                        str(e.get("orderId") or "") == str(kimlik):
                    return {"durum": str(e.get("status") or ""),
                            "dolan": e.get("executedQty")}
            return {}

        mutabakat = _ed.mutabakat(_sorgu)
    except Exception as exc:
        mutabakat = {"ok": False, "reason": f"mutabakat:{type(exc).__name__}"}
    try:
        from ui import oco_emir as _oco

        oco = _oco.oco_durumu(liste)
    except Exception as exc:
        oco = {"ok": False, "reason": f"oco:{type(exc).__name__}",
               "live_allowed": False}
    return {"ok": bool(ok), "count": len(liste), "orders": liste[:50],
            "mutabakat": mutabakat, "oco": oco,
            "verdict": "NO-GO", "live_allowed": False,
            "not": "salt okunur sorgu; emir gönderilmez"}


@app.get("/orders/query/{order_id}")
async def get_order_query(order_id: str, symbol: str = Query("BTC_TRY")):
    """Tek emrin borsadaki durumu (salt okunur)."""
    from ui import binance_tr_bot as _bt
    from ui import order_gateway as _gw

    try:
        ok, data = _bt._request(
            _gw.ORDER_PATH + f"?symbol={symbol}&orderId={order_id}",
            signed=True)
    except Exception:
        ok, data = False, {}
    return {"ok": bool(ok),
            "data": (data or {}).get("data") if isinstance(data, dict) else None,
            "verdict": "NO-GO", "live_allowed": False}


@app.post("/mcp")
async def mcp_jsonrpc(msg: dict):
    """MCP stdio sunucusunun HTTP köprüsü (salt okunur araçlar, emir yok).

    Aynı JSON-RPC sözleşmesi: initialize · tools/list · tools/call.
    Uzak erişimde token zorunludur (genel kimlik ara katmanı).
    """
    from ui import mcp_server

    yanit = mcp_server.handle(msg if isinstance(msg, dict) else {})
    if yanit is None:
        return JSONResponse(status_code=202, content={"ok": True, "accepted": True})
    return yanit


@app.get("/triggers")
async def triggers_list():
    """Kullanıcı tetikleyici kuralları (bildir/duraklat; emir yok)."""
    from ui import tetikleyici as _tk

    return {"ok": True, "kurallar": _tk.kurallar(), "analiz": _tk.analiz()}


@app.post("/triggers")
async def triggers_add(govde: dict):
    from ui import tetikleyici as _tk

    return _tk.ekle(govde if isinstance(govde, dict) else {})


@app.delete("/triggers/{kural_id}")
async def triggers_delete(kural_id: str):
    from ui import tetikleyici as _tk

    return _tk.sil(kural_id)


@app.get("/push/status")
async def push_status():
    """FCM hazırlığı ve kayıtlı cihaz sayısı (sır göstermez)."""
    from backend.app.services import fcm_push as _fp

    return {"ok": True, "hazir": _fp.hazir(), "cihaz": len(_fp.tokenler()),
            "analiz": _fp.analiz()}


@app.post("/push/register")
async def push_register(govde: dict):
    """Cihaz FCM token'ını kaydet."""
    from backend.app.services import fcm_push as _fp

    g = govde if isinstance(govde, dict) else {}
    return _fp.token_kaydet(g.get("token") or "", cihaz=g.get("cihaz") or "",
                            kullanici=g.get("kullanici") or "")


#: Aynı /push/send gövdesi bu süre içinde ikinci kez GÖNDERİLMEZ (çift tık).
PUSH_TEKRAR_SN = 5.0
_PUSH_SON: dict[str, float] = {}
_PUSH_KILIT = threading.Lock()


@app.post("/push/send")
async def push_send(govde: dict):
    """Kayıtlı tüm cihazlara bildirim gönder (gerçek gönderim; emir değil).

    Aynı gövde 5 sn içinde tekrar gelirse gönderim YAPILMAZ (idempotent yanıt).
    """
    import hashlib

    from backend.app.services import fcm_push as _fp

    g = govde if isinstance(govde, dict) else {}
    anahtar = hashlib.sha256(
        json.dumps(g, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    an = time.time()
    with _PUSH_KILIT:
        once = _PUSH_SON.get(anahtar)
        if once is not None and an - once < PUSH_TEKRAR_SN:
            return {"ok": True, "tekrar": True, "gonderilmedi": True,
                    "reason": "ayni_istek_5sn_icinde"}
        _PUSH_SON[anahtar] = an
        for k, v in list(_PUSH_SON.items()):
            if an - v > 60:
                _PUSH_SON.pop(k, None)
    return _fp.gonder_hepsine(g.get("baslik") or "HSC Borsa Analiz",
                              g.get("govde") or "", g.get("veri") or None)


@app.get("/signal/market")
async def signal_market(limit: int = Query(100, ge=1, le=500)):
    """Sinyal marketi: yayıncılar ve son sinyaller (salt okunur)."""
    from ui import sinyal_market as _sm

    return _sm.liste(limit)


@app.post("/signal/publish")
async def signal_publish(govde: dict):
    """Sinyal yayınla (kâğıt; emir üretmez)."""
    from ui import sinyal_market as _sm

    g = govde if isinstance(govde, dict) else {}
    return _sm.yayinla(g.get("saglayici") or "", g.get("sinyaller") or [],
                       baslik=g.get("baslik") or "")


@app.post("/signal/subscribe")
async def signal_subscribe(govde: dict):
    """Sağlayıcıya abone ol / takibi bırak."""
    from ui import sinyal_market as _sm

    g = govde if isinstance(govde, dict) else {}
    return _sm.abone_ol(g.get("kullanici") or "", g.get("saglayici") or "",
                        takip=bool(g.get("takip", True)))


@app.post("/signal/follow")
async def signal_follow(govde: dict):
    """Abone olunan sinyalleri kâğıt takip et (copy trading ölçümü)."""
    from ui import sinyal_market as _sm

    g = govde if isinstance(govde, dict) else {}
    return _sm.takip_et(g.get("kullanici") or "", g.get("sermaye") or 0,
                        kopya_orani=g.get("kopya_orani", 0.10),
                        max_pozisyon=g.get("max_pozisyon", 2),
                        komisyon_pct=g.get("komisyon_pct", 0.0010))


@app.post("/copy/paper")
async def copy_paper(govde: dict):
    """Lider sinyallerini kâğıt takipçiye uygula (emir göndermez)."""
    from ui import copy_trading

    g = govde if isinstance(govde, dict) else {}
    return copy_trading.kopyala(
        g.get("sinyaller") or [], g.get("sermaye") or 0,
        kopya_orani=g.get("kopya_orani", 0.10),
        max_pozisyon=g.get("max_pozisyon", 2),
        komisyon_pct=g.get("komisyon_pct", 0.0010),
    )


@app.get("/tax/lots")
async def tax_lots(method: str = Query("FIFO"),
                   format: str = Query("json"),
                   ulke: str = Query("TR")):
    """Kapalı işlemlerden FIFO/LIFO/HIFO maliyet bazı + CSV (salt okunur).

    Vergi tavsiyesi DEĞİLDİR; yalnızca kayıtlı gerçek işlemlerden lot
    eşleştirmesi üretir. Ülke profili para birimi, yöntem ve yerel saati verir.
    Emir göndermez.
    """
    from ui import tax_lot_export
    from ui import trade_stats
    from ui import ulke_vergi

    islemler: list[dict] = []
    atlanan = 0
    for r in trade_stats._rows():
        try:
            qty = float(r.get("adet") or 0)
            alis = float(r.get("alış_fiyatı") or 0)
            satis = float(r.get("satış_fiyatı") or 0)
        except (TypeError, ValueError):
            atlanan += 1
            continue
        if qty <= 0 or alis <= 0 or satis <= 0:
            atlanan += 1
            continue
        ts = r.get("tarih")
        islemler.append({"side": "BUY", "qty": qty, "price": alis, "ts": ts})
        islemler.append({"side": "SELL", "qty": qty, "price": satis, "ts": ts})
    sonuc = ulke_vergi.lot_raporu(islemler, ulke=ulke, yontem=method)
    sonuc.update({"verdict": "NO-GO", "live_allowed": False,
                  "kaynak_islem": len(islemler) // 2, "atlanan": atlanan,
                  "not": "vergi tavsiyesi degildir; salt okunur lot eslestirmesi"})
    if str(format).lower() == "csv":
        satirlar = tax_lot_export.export_csv_rows(sonuc)
        return PlainTextResponse("\n".join(satirlar), media_type="text/csv")
    return sonuc


@app.get("/privacy", response_class=HTMLResponse)
async def privacy(dil: str = Query("tr")):
    """Gizlilik politikası (mağaza için barındırılan URL)."""
    from ui import yasal_sayfa

    return HTMLResponse(yasal_sayfa.sayfa("privacy", dil))


@app.get("/terms", response_class=HTMLResponse)
async def terms(dil: str = Query("tr")):
    """Kullanım koşulları (TR/EN)."""
    from ui import yasal_sayfa

    return HTMLResponse(yasal_sayfa.sayfa("terms", dil))


@app.get("/apk")
async def get_apk_direct(request: Request):
    """Doğrudan APK indirme (token/TTL yok; defalarca indirilebilir)."""
    from ui import install_bridge as _ib

    p = _ib.apk_path()
    if p is None:
        return JSONResponse(
            {"ok": False, "reason": "apk_bulunamadi", "verdict": "NO-GO",
             "live_allowed": False}, status_code=404)
    return _apk_range_response(p, request.headers.get("Range"))


@app.get("/install/download", response_class=HTMLResponse)
async def install_download_page(t: str = Query("")):
    """Önizleme sayfası — token'ı TÜKETMEZ (yalnızca doğrular)."""
    from ui import install_bridge as _ib

    v = _ib.verify(t or "")
    if v.get("ok"):
        body = (
            "<html><body><h1>HSC Kurulum</h1>"
            "<p>Bağlantınız geçerli. İndirmek için düğmeye basın:</p>"
            '<form method="post" action="/install/download">'
            f'<input type="hidden" name="t" value="{_html.escape(str(t or ""), quote=True)}">'
            '<button type="submit">APK\'yı indir</button></form>'
            "</body></html>"
        )
    else:
        body = (
            "<html><body><h1>HSC Kurulum</h1>"
            "<p>Bağlantı geçersiz veya süresi dolmuş. "
            "Yeni bir kurulum bağlantısı isteyin.</p></body></html>"
        )
    # Güvenlik: sayfa yalnızca kendi formunu çalıştırabilir, çerçeve açamaz.
    return HTMLResponse(
        content=body,
        headers={
            "Content-Security-Policy": ("default-src 'none'; style-src "
                                        "'unsafe-inline'; form-action 'self'; "
                                        "frame-ancestors 'none'"),
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
        })


@app.post("/install/download")
async def install_download_post(t: str = Form("")):
    """Kodu tüketir, kısa ömürlü dosya anahtarına 303 yönlendirir."""
    from ui import install_bridge as _ib

    s = _ib.open_file_session(t or "")
    if not s.get("ok"):
        return {"ok": False, "reason": s.get("reason"),
                "verdict": "NO-GO", "live_allowed": False}
    return RedirectResponse(f"/install/file/{s['key']}", status_code=303)


@app.get("/install/file/{key}")
async def install_file(key: str, request: Request):
    """Dosya anahtarıyla APK sunar (Range destekli, fail-closed JSON)."""
    from ui import install_bridge as _ib

    s = _ib.file_session(key)
    if not s.get("ok"):
        return {"ok": False, "reason": s.get("reason"),
                "verdict": "NO-GO", "live_allowed": False}
    return _apk_range_response(_pathlib.Path(s["path"]),
                               request.headers.get("Range"))


@app.get("/budget_panel")
async def get_budget_panel():
    # Gerçek ölçümler /performance/panel'den camelCase köprüyle gelir (mock YOK).
    data = await performance_panel()
    return {"ok": True,
            "verifySeconds": data.get("verify_seconds"),
            "budgetSeconds": int(data.get("budget_seconds") or 300),
            "pytestCount": data.get("pytest_count"),
            "breaches": data.get("breaches", 0),
            "verdict": "NO-GO", "live_allowed": False}


@app.get("/global/markets")
async def get_global_markets():
    # Gerçek borsa evreni (ui.global_markets) — sahte sayaç YOK.
    from ui import global_markets as _gm

    snap = _gm.snapshot()
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False, **snap}


_bist_cache: dict[str, tuple[float, dict]] = {}
_BIST_TTL_SEC = 20.0


def _bist_quote(symbol: str) -> dict:
    """borsapy'den BIST hisse kotasyonu (gerçek veri, 20 sn önbellek)."""
    import time as _time

    sym = str(symbol or "").strip().upper()
    if not sym.isalnum():
        raise ValueError("gecersiz_sembol")
    hit = _bist_cache.get(sym)
    if hit and (_time.time() - hit[0]) < _BIST_TTL_SEC:
        return hit[1]
    import borsapy as bp

    h = bp.Ticker(sym).history(period="5d", interval="1d")
    if h is None or getattr(h, "empty", True):
        raise ValueError("veri_yok")
    son = h.iloc[-1]
    kapanis = float(son["Close"])
    onceki = float(h["Close"].iloc[-2]) if len(h) > 1 else kapanis
    veri = {
        "symbol": sym,
        "last": kapanis,
        "open": float(son["Open"]),
        "high": float(son["High"]),
        "low": float(son["Low"]),
        "volume": float(son["Volume"]),
        "changePct": round((kapanis / onceki - 1) * 100, 2) if onceki else 0.0,
        "source": "borsapy",
        "asOf": str(h.index[-1]),
    }
    _bist_cache[sym] = (_time.time(), veri)
    return veri


@app.get("/bist/quote/{symbol}")
async def bist_quote(symbol: str):
    """BIST hisse anlık fiyatı (gerçek veri, salt okunur; emir göndermez)."""
    try:
        veri = await asyncio.to_thread(_bist_quote, symbol)
    except ValueError as exc:
        return {"ok": False, "error": str(exc),
                "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False, **veri}


@app.get("/data_reliability")
async def get_data_reliability():
    async with get_session() as session:
        result = await session.execute(
            text("""
                SELECT timeframe, COUNT(DISTINCT symbol), MAX(max_delay_sec), SUM(problems)
                FROM data_reliability WHERE at > datetime('now', '-1 hour') GROUP BY timeframe
            """)
        )
        rows = result.fetchall()
        result.close()

    return {
        "ok": True,
        "timeframes": len(rows),
        "maxDelaySec": max([r[2] for r in rows]) if rows else 0,
        "symbolsChecked": sum([r[1] for r in rows]) if rows else 0,
        "problems": sum([r[3] for r in rows]) if rows else 0,
    }


# ============================================================
# Panel / köprü uçları (çekirdek modüllere delege; hiçbiri emir göndermez)
# ============================================================

_alert_task = None


async def _alert_loop(immediate: bool = False):
    """Fiyat alarmı tarama döngüsü (immediate=True açılışta hemen bir tur)."""
    from ui import alert_scheduler

    if not immediate:
        await asyncio.sleep(60)
    while True:
        await asyncio.to_thread(alert_scheduler.run_once)
        await asyncio.sleep(60)


@app.on_event("startup")
async def _alert_scheduler_startup():
    """Fiyat alarmı zamanlayıcısını başlatır (testlerde yan etki YOK)."""
    global _alert_task
    import os as _os

    if "PYTEST_CURRENT_TEST" in _os.environ:
        return
    _alert_task = asyncio.create_task(_alert_loop(immediate=True))


@app.on_event("shutdown")
async def _alert_scheduler_shutdown():
    global _alert_task
    if _alert_task is not None:
        _alert_task.cancel()
        _alert_task = None


@app.get("/action/feedback")
async def action_feedback(action: str = Query(""), ok: str = Query("true")):
    from app.core.action_feedback import card as _card

    data = dict(_card(action, str(ok).lower() in ("true", "1", "yes"), "") or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return data


@app.post("/device/command")
async def device_command(data: Dict[str, Any] = Body(...)):
    """Cihaz komutu: yalnızca ALLOWED_ACTIONS; emir eylemleri reddedilir."""
    action = str((data or {}).get("action") or "")
    if action not in ALLOWED_ACTIONS:
        return {"ok": False, "reason": "eylem_yasak", "verdict": "NO-GO",
                "live_allowed": False, "action": action}
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "action": action, "target": str((data or {}).get("target") or "")}


@app.get("/alerts/scheduler-status")
async def alerts_scheduler_status():
    from ui import alert_scheduler

    data = dict(alert_scheduler.status() or {})
    data.setdefault("ok", True)
    data.setdefault("live_allowed", False)
    return data


@app.get("/data/freshness/check")
async def data_freshness_check(interval: str = Query("1m"),
                               age_sec: float = Query(0)):
    from app.core.data_freshness import check_timeframe as _check

    data = dict(_check(interval, age_sec) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return data


@app.get("/deploy/checklist")
async def deploy_checklist():
    from ui import deploy_checklist as _dc

    data = dict(_dc.snapshot() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/evidence-archive")
async def evidence_archive_snapshot():
    from app.core.evidence_archive import snapshot as _snap

    data = dict(_snap() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.post("/evidence-archive/build")
async def evidence_archive_build():
    from app.core.evidence_archive import build as _build

    data = dict(_build() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/evidence-chain")
async def evidence_chain_verify():
    from app.core.evidence_chain import verify as _verify

    data = dict(_verify() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.post("/evidence-chain/report")
async def evidence_chain_report():
    from app.core.evidence_chain import write_report as _report

    data = dict(_report() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/experiment-config/nearest")
async def experiment_config_nearest():
    from app.core.experiment_config import nearest as _nearest

    data = dict(_nearest() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/experiment-config")
async def experiment_config_build(criterion: str = Query(...)):
    from app.core.experiment_config import build as _build

    data = dict(_build(criterion) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.post("/experiment-config")
async def experiment_config_save(data: Dict[str, Any] = Body(...)):
    from app.core.experiment_config import save as _save

    sonuc = dict(_save(str((data or {}).get("criterion") or "")) or {})
    sonuc.setdefault("verdict", "NO-GO")
    sonuc.setdefault("live_allowed", False)
    return sonuc


@app.get("/experiment-config/load")
async def experiment_config_load(criterion: str = Query(...)):
    from app.core.experiment_config import load as _load

    data = dict(_load(criterion) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/experiment-log/audit")
async def experiment_log_audit():
    from app.core.experiment_log import audit as _audit

    data = dict(_audit() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/global/fetch")
async def global_fetch(symbol: str = Query("")):
    from app.core.global_markets import fetch as _fetch

    data = dict(_fetch(symbol) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return data


@app.get("/install/bridge")
async def install_bridge_snapshot(limit: int = Query(20, ge=1, le=200)):
    from app.core.install_bridge import snapshot as _snap

    data = dict(_snap(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/install/manifest")
async def install_manifest():
    from app.core.install_bridge import manifest as _manifest

    data = dict(_manifest() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.post("/install/link")
async def create_install_link(target: str = Body(...),
                              phone: Optional[str] = Body(None),
                              ttl_sec: int = Body(600),
                              port: int = Body(8010)):
    """Kurulum bağlantısı — tek kaynak ui.install_bridge (SMS gönderilmez)."""
    from ui import install_bridge as _ib

    return _ib.issue(target, phone or "", ttl_sec=ttl_sec, port=port)


@app.get("/install/verify")
async def install_verify(t: str = Query("")):
    """Bağlantıyı doğrular ama TÜKETMEZ."""
    from ui import install_bridge as _ib

    data = dict(_ib.verify(t or "") or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/install/status")
async def install_status(limit: int = Query(20, ge=1, le=200)):
    """Kurulum köprüsü durumu — tek kaynak ui.install_bridge defteri."""
    from ui import install_bridge as _ib

    data = dict(_ib.status(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    data.setdefault("go", False)
    return data


@app.get("/metrics")
async def metrics():
    """Sistem gecikme ölçümleri (perf defteri; ever solmaz, canlı emir yok)."""
    from app.core.perf_dashboard import aggregate as _agg

    data = dict(_agg() or {})
    ws = data.get("ws") or {}
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "samples": int(ws.get("samples") or 0),
            "p95_ms": ws.get("p95_ms"),
            "within_budget": not bool(ws.get("over", False)),
            "budget_ms": float(ws.get("budget_ms") or 500.0)}


@app.get("/archive/status")
async def archive_status():
    from ui import log_rotation as _lr

    data = dict(_lr.audit() or {})
    zincir = data.get("hash_chain") or {}
    data["hash_chain_ok"] = bool(zincir.get("ok", False))
    data["hash_verified"] = int(zincir.get("verified") or 0)
    return data


@app.post("/params/snapshot")
async def params_snapshot(data: Dict[str, Any] = Body(...)):
    from ui import param_versions as _pv

    params = (data or {}).get("params") or {}
    note = str((data or {}).get("note") or "")
    sonuc = dict(_pv.snapshot(params, note=note) or {})
    sonuc.setdefault("verdict", "NO-GO")
    sonuc.setdefault("live_allowed", False)
    return sonuc


@app.get("/health/resilient")
async def health_resilient():
    from app.core.resilience import RetryPolicy, retry as _retry

    async def _ok():
        return {"ok": True}

    sonuc = dict(await _retry(_ok, RetryPolicy()) or {})
    return {"ok": True, **sonuc}


@app.get("/setup-code")
async def setup_code(port: int = Query(8010)):
    from app.core.setup_code import snapshot as _snap

    data = dict(_snap(port) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


def _watch_user(token: str):
    from ui import mobile_session

    return mobile_session.verify_token(token or "")


@app.get("/watchlist")
async def watchlist_snapshot(token: str = Query("")):
    from ui import watch_alerts as _wa

    user = _watch_user(token)
    if not user:
        return {"ok": False, "verdict": "NO-GO", "live_allowed": False}
    data = dict(_wa.snapshot(user) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.post("/watchlist/alert")
async def watchlist_add_alert(data: Dict[str, Any] = Body(...)):
    from ui import watch_alerts as _wa

    user = _watch_user(str((data or {}).get("token") or ""))
    if not user:
        return {"ok": False, "reason": "oturum_gecersiz",
                "verdict": "NO-GO", "live_allowed": False}
    okv, msg = _wa.validate((data or {}).get("symbol"),
                            (data or {}).get("direction"),
                            (data or {}).get("threshold"))
    if not okv:
        return {"ok": False, "reason": "gecersiz_alarm", "message": msg,
                "verdict": "NO-GO", "live_allowed": False}
    sonuc = dict(_wa.add_alert(user, str(data.get("symbol")),
                               str(data.get("direction")),
                               data.get("threshold")) or {})
    sonuc.setdefault("ok", True)
    sonuc.setdefault("verdict", "NO-GO")
    sonuc.setdefault("live_allowed", False)
    return sonuc


@app.get("/watchlist/history")
async def watchlist_history(token: str = Query("")):
    from ui import watch_alerts as _wa

    user = _watch_user(token)
    if not user:
        return {"ok": False, "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "history": _wa.history(user)}


@app.get("/watchlist/export")
async def watchlist_export(token: str = Query("")):
    from ui import watch_alerts as _wa

    user = _watch_user(token)
    if not user:
        return {"ok": False, "verdict": "NO-GO", "live_allowed": False}
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "csv": _wa.to_csv(user)}


@app.get("/report/modules")
async def report_modules():
    from app.core.report_text import modules as _modules

    data = dict(_modules() or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


@app.get("/report/text")
async def report_text(limit: int = Query(10, ge=1, le=500)):
    from app.core.report_text import build as _build

    data = dict(_build(limit) or {})
    data.setdefault("verdict", "NO-GO")
    data.setdefault("live_allowed", False)
    return data


# Global services
alarm_service: AlarmService = None
chart_service = ChartService()


# ============================================================
# Chart Endpoints
# ============================================================

@app.get("/chart/data")
async def get_chart_data(symbol: str = Query("BTCUSDT"), timeframe: str = Query("15m"), limit: int = Query(500, ge=1, le=5000)):
    """Get chart data for symbol."""
    try:
        tf = ChartTimeframe(timeframe)  # değere göre ("15m"), ada göre değil
    except ValueError:
        raise HTTPException(status_code=400,
                            detail=f"geçersiz zaman dilimi: {timeframe}")
    data = chart_service.get_data(symbol, limit=limit)
    indicators = chart_service.get_indicators(symbol)

    return {
        "ok": True,
        "symbol": symbol,
        "timeframe": timeframe,
        "data": [
            {
                "time": p.time.isoformat(),
                "open": p.open,
                "high": p.high,
                "low": p.low,
                "close": p.close,
                "volume": p.volume,
            }
            for p in data
        ],
        "indicators": {
            name: {
                "color": f"#{ind.color:06x}" if hasattr(ind, 'color') else "#000000",
                "points": [{"x": pt.x, "y": pt.y} for pt in ind.points],
            }
            for name, ind in indicators.items()
        },
    }


@app.post("/chart/symbol")
async def set_chart_symbol(symbol: str = Body(..., embed=True)):
    """Set current chart symbol."""
    chart_service.set_symbol(symbol)
    return {"ok": True, "symbol": symbol}


@app.post("/chart/timeframe")
async def set_chart_timeframe(timeframe: str = Body(..., embed=True)):
    """Set current chart timeframe."""
    try:
        tf = ChartTimeframe(timeframe)
    except ValueError:
        raise HTTPException(status_code=400,
                            detail=f"geçersiz zaman dilimi: {timeframe}")
    chart_service.set_timeframe(tf)
    return {"ok": True, "timeframe": timeframe}


# ============================================================
# Alarm Endpoints
# ============================================================

from app.services.alarm_service import PriceAlarm, AlarmType, AlarmCondition, AlarmSeverity

class AlarmRequest(BaseModel):
    symbol: str
    type: str
    condition: str
    target_value: float
    secondary_value: Optional[float] = None
    severity: str = "warning"
    note: Optional[str] = None
    metadata: Dict[str, Any] = {}


@app.post("/alarms")
async def create_alarm(req: AlarmRequest):
    """Create a new price/indicator alarm."""
    alarm = PriceAlarm(
        id=f"alarm_{int(datetime.now(timezone.utc).timestamp() * 1000)}",
        symbol=req.symbol,
        type=AlarmType[req.type],
        condition=AlarmCondition[req.condition],
        target_value=req.target_value,
        secondary_value=req.secondary_value,
        severity=AlarmSeverity[req.severity],
        note=req.note,
        metadata=req.metadata,
    )
    await alarm_service.add_alarm(alarm)
    return {"ok": True, "alarm": {"id": alarm.id, "symbol": alarm.symbol, "type": alarm.type.name}}


@app.get("/alarms")
async def get_alarms(symbol: Optional[str] = Query(None)):
    """Get all alarms, optionally filtered by symbol."""
    if symbol:
        alarms = alarm_service.get_alarms_for_symbol(symbol)
    else:
        alarms = alarm_service.get_all_alarms()
    return {
        "ok": True,
        "alarms": [
            {
                "id": a.id,
                "symbol": a.symbol,
                "type": a.type.name,
                "condition": a.condition.name,
                "target_value": a.target_value,
                "secondary_value": a.secondary_value,
                "severity": a.severity.name,
                "enabled": a.enabled,
                "triggered": a.triggered,
                "triggered_at": a.triggered_at.isoformat() if a.triggered_at else None,
                "note": a.note,
            }
            for a in alarms
        ],
    }


@app.get("/alarms/active")
async def get_active_alarms():
    """Get all active (enabled, not triggered) alarms."""
    alarms = alarm_service.get_active_alarms()
    return {"ok": True, "alarms": [a.id for a in alarms]}


@app.get("/alarms/triggered")
async def get_triggered_alarms():
    """Get all triggered alarms."""
    alarms = alarm_service.get_triggered_alarms()
    return {"ok": True, "alarms": [a.id for a in alarms]}


@app.delete("/alarms/{alarm_id}")
async def delete_alarm(alarm_id: str):
    """Delete an alarm."""
    await alarm_service.remove_alarm(alarm_id)
    return {"ok": True}


@app.post("/alarms/{alarm_id}/toggle")
async def toggle_alarm(alarm_id: str, enabled: bool = Body(..., embed=True)):
    """Enable or disable an alarm."""
    await alarm_service.toggle_alarm(alarm_id, enabled)
    return {"ok": True, "enabled": enabled}


@app.post("/alarms/{alarm_id}/reset")
async def reset_alarm(alarm_id: str):
    """Reset a triggered alarm."""
    await alarm_service.reset_alarm(alarm_id)
    return {"ok": True}


# ============================================================
# Strategy Builder uçları (mobil kayıt)
# Görsel strateji tanımı mobil uygulamada (Flutter) oluşturulur ve kod
# üretimi (Pine/Python) istemcide yereldir. Bu uçlar tanımı GERÇEKTEN
# saklar ve geri okur; bulunamayan kayıt sahte "ok" yerine 404 döner.
# ============================================================

_STRATEGIES_FILE = (
    _pathlib.Path(__file__).resolve().parents[2] / "users" / "mobile_strategies.json"
)


def _strategies_load() -> list:
    try:
        data = json.loads(_STRATEGIES_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _strategies_save(items: list) -> None:
    _STRATEGIES_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = _STRATEGIES_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(_STRATEGIES_FILE)


class StrategyCreateRequest(BaseModel):
    name: str
    symbol: str = "BTCUSDT"
    timeframe: str = "15m"
    definition: Optional[dict] = None


@app.post("/strategies")
async def create_strategy(req: StrategyCreateRequest):
    """Strateji tanımını saklar (kalıcı kayıt)."""
    items = _strategies_load()
    rec = {
        "id": uuid.uuid4().hex,
        "name": req.name,
        "symbol": req.symbol,
        "timeframe": req.timeframe,
        "definition": req.definition,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    items.append(rec)
    _strategies_save(items)
    return {"ok": True, "strategy": rec}


@app.get("/strategies/{strategy_id}")
async def get_strategy(strategy_id: str):
    """Saklanan strateji tanımını okur; yoksa 404."""
    for rec in _strategies_load():
        if rec.get("id") == strategy_id:
            return {"ok": True, "strategy": rec}
    return JSONResponse(
        status_code=404, content={"ok": False, "error": "strateji bulunamadı"}
    )


@app.post("/strategies/{strategy_id}/code")
async def generate_strategy_code(strategy_id: str):
    """Kod üretimi mobil uygulamada yereldir; backend bunu taklit etmez."""
    return JSONResponse(
        status_code=400,
        content={
            "ok": False,
            "error": "Kod üretimi mobil uygulamada yerel yapılır "
            "(Strategy Builder); backend bu ucu yalnızca kayıt için kullanır",
        },
    )


# ============================================================
# Chart Replay uçları — oynatma istemci tarafındadır (Flutter).
# Sunucu oynatma durumu TUTMAZ; sahte "ok" yerine dürüst 400 döner
# (POST sözleşmesi: 5xx üretilmez — test_endpoint_safety_contract).
# ============================================================


def _replay_unsupported() -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "ok": False,
            "error": "Chart replay istemci tarafında çalışır; "
            "sunucu oynatma durumu tutmaz (sahte ok:true üretilmez)",
        },
    )


@app.post("/replay/data")
async def set_replay_data(symbol: str = Body(...), timeframe: str = Body(...)):
    """Replay verisi istemcide yüklenir; sunucu durumu tutmaz."""
    return _replay_unsupported()


@app.post("/replay/play")
async def replay_play():
    return _replay_unsupported()


@app.post("/replay/pause")
async def replay_pause():
    return _replay_unsupported()


@app.post("/replay/stop")
async def replay_stop():
    return _replay_unsupported()


@app.post("/replay/speed")
async def replay_speed(speed: str = Body(..., embed=True)):
    return _replay_unsupported()


@app.post("/replay/seek")
async def replay_seek(progress: float = Body(..., embed=True)):
    return _replay_unsupported()


@app.post("/replay/step")
async def replay_step(direction: str = Body(..., embed=True)):
    return _replay_unsupported()


@app.get("/replay/status")
async def replay_status():
    return {"ok": True, "note": "Full replay in mobile app"}


# ============================================================
# Mobile Auth (already exists)
# ============================================================

class LoginRequest(BaseModel):
    username: str
    password: str


@app.post("/mobile_auth/login")
async def mobile_login(req: LoginRequest):
    token = await _mobile_auth_service().login(req.username, req.password)
    if token:
        return {"token": token}
    raise HTTPException(status_code=401, detail="Kimlik bilgileri geçersiz")


@app.post("/mobile_auth/verify")
async def mobile_verify(token: str = Body(..., embed=True)):
    valid = await _mobile_auth_service().verify_token(token)
    return {"valid": valid}


@app.post("/mobile_auth/logout")
async def mobile_logout(token: str = Body(..., embed=True)):
    await _mobile_auth_service().revoke_token(token)
    return {"ok": True}


# ============================================================
# P0-66 — Mobil emir onayı + acil durdurma (varsayılan KAPALI)
# ============================================================


def _mobil_hata(st: int, reason: str) -> JSONResponse:
    return JSONResponse(status_code=st, content={
        "ok": False, "reason": reason, "verdict": "NO-GO",
        "live_allowed": False})


async def _mobil_yetki(request: Request, feature: str, write: bool = False):
    """Bayrak (403) → oturum başlığı/CSRF (401/403) → rol (403)."""
    from backend.app.core import mobil_onay_api as ma

    _, token, err = ma.guard_request(request, feature, write=write)
    if err:
        return None, _mobil_hata(err[0], err[1])
    user = await ma._token_user(token)
    if not user:
        return None, _mobil_hata(401, "oturum_gecersiz")
    role = ma._role_of(user)
    izin = list(ma.flags().get("allowed_roles") or ["admin"])
    if str(role).lower() not in [str(x).lower() for x in izin]:
        return None, _mobil_hata(403, "yetki_yok")
    return user, None


@app.get("/mobile/onaylar")
async def mobile_onay_list(request: Request):
    user, err = await _mobil_yetki(request, "order_approval")
    if err is not None:
        return err
    from ui import mobil_onay
    from backend.app.core import mobil_onay_api as ma
    try:
        from ui import kill_switch as _ks, order_gate as _og
        _st = _og.status()
        _gate = {"paper_only": bool(_st.get("paper_only", True)),
                 "live_allowed": bool(_st.get("live_allowed", False)),
                 "verdict": _st.get("verdict"), "kaynak": _st.get("kaynak")}
        _kill = bool(_ks.is_active())
    except Exception:
        _gate = {"paper_only": True, "live_allowed": False,
                 "verdict": "NO-GO", "kaynak": "okunamadi"}
        _kill = True  # fail-closed
    try:
        from ui import entry_orders as _eo
        _limit = _eo.takip_ozeti()
    except Exception:
        _limit = []
    return {"ok": True, "user": user, "proposals": mobil_onay.list_proposals(),
            "flags": ma.flags(), "gate": _gate, "kill_switch": _kill,
            "limit_takip": _limit,
            "verdict": "NO-GO", "live_allowed": False}


@app.post("/mobile/onaylar/{pid}/onayla")
async def mobile_onay_approve(pid: str, request: Request):
    user, err = await _mobil_yetki(request, "order_approval", write=True)
    if err is not None:
        return err
    from ui import mobil_onay
    sonuc = mobil_onay.approve(pid, user)
    return {**sonuc, "proposal": next((r for r in mobil_onay.list_proposals()
                                        if r.get("id") == pid), None),
            "verdict": "NO-GO", "live_allowed": False}


@app.post("/mobile/onaylar/{pid}/reddet")
async def mobile_onay_reject(pid: str, request: Request):
    user, err = await _mobil_yetki(request, "order_approval", write=True)
    if err is not None:
        return err
    from ui import mobil_onay
    sonuc = mobil_onay.reject(pid, user)
    return {**sonuc, "verdict": "NO-GO", "live_allowed": False}


@app.post("/mobile/actions/kill-switch")
async def mobile_kill_switch(request: Request):
    user, err = await _mobil_yetki(request, "kill_switch", write=True)
    if err is not None:
        return err
    from ui import mobil_onay
    sonuc = mobil_onay.emergency_stop(user)
    return {**sonuc, "verdict": "NO-GO", "live_allowed": False}


# ============================================================
# Root
# ============================================================

@app.get("/")
async def root():
    return {
        "service": "HSC Borsa Analiz Backend",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.server.host,
        port=settings.server.port,
        reload=False,
        log_level=settings.logging.level.lower(),
    )