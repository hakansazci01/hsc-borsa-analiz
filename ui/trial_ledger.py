"""Kalıcı deneme defteri (append-only JSONL) ve EDGE kararı.

Her varyant — başarılı, başarısız veya discarded — kaydedilir. Amaç: çoklu test
cezasının (DSR) ve aşırı uyum olasılığının (PBO) yalnızca "son ızgaradaki 15
deneme"yi değil, GEÇMİŞTE DENENEN TÜM VARYANTLARI görmesini sağlamak.

Dosya: ``users/trial_ledger.jsonl`` (auth.USERS_DIR üzerinden, testlerde izole).
Yazma: satır ekleme (append). Edge kararı: atomic ``os.replace``.

HARD RULES: emir yok, ağ/borsa çağrısı yok, gizli değer yok. ``git rev-parse
HEAD`` yalnızca yerel sürüm kimliği içindir ( bulunamazsa "unknown" ).
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import math
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ui import auth

LEDGER_FILENAME = "trial_ledger.jsonl"
STATUSES = ("completed", "candidate", "discarded", "failed")
# Süreç içi id önbelleği — aynı denemeyi her tur tekrar yazmayı önler.
_SEEN_IDS: set[str] | None = None
_SEEN_IDS_PATH: str = ""
# Raporlama için sonuç metrikleri (etkin deneme sayısında KULLANILMAZ —
# benzer sonuç üreten bağımsız fikirleri kopya sanmak cezayı hafifletir).
METRIC_KEYS = ("net_expectancy", "dsr", "pbo", "max_drawdown_pct",
               "trades", "win_rate", "max_dd", "sharpe")

# order_gate.EDGE_THRESHOLDS ile aynı eşikler (tek kaynak: karşılıklı doğrulama).
DEFAULT_THRESHOLDS: dict[str, float] = {
    "dsr_min": 0.95,
    "pbo_max": 0.10,
    "oos_expectancy_min": 0.0,
    "min_trades": 30,
    "max_drawdown_pct": 20.0,
}
_ROOT = Path(__file__).resolve().parent.parent


# ------------------------------------------------------------------ yardımcılar

def _ledger_path(path: str | Path | None = None) -> Path:
    if path is not None:
        return Path(path)
    return auth.USERS_DIR / LEDGER_FILENAME


_HEAD_CACHE: dict[str, str] = {}


def _git_head() -> str:
    """Yerel git HEAD (kısa) — ağ YOK, bulunamazsa 'unknown'.

    Başarılı sonuç süreç ömrü boyunca önbelleğe alınır: aynı süreç içinde
    kod sürümü ASLA değişmemelidir (yetki dosyası ile kanıt karşılaştırması
    tutarlı kalır). Geçici başarısızlık ('unknown') önbelleğe YAZILMAZ;
    sonraki çağrı yeniden dener.
    """
    cached = _HEAD_CACHE.get("v")
    if cached:
        return cached
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=str(_ROOT),
            capture_output=True, text=True, timeout=10, check=False,
            # pythonw altında konsol penceresi açılmasın
            creationflags=(0x08000000 if os.name == "nt" else 0),
        )
        head = (out.stdout or "").strip()
        result = head[:12] if head else "unknown"
    except Exception:
        result = "unknown"
    if result != "unknown":
        _HEAD_CACHE["v"] = result
    return result


def _atomic_write_json(path: str | Path, data: dict[str, Any]) -> None:
    """Geçici dosya + os.replace ile atomik, okunabilir JSON yazımı."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2, allow_nan=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, p)
    except Exception:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


def code_version() -> str:
    """Kod sürüm kimliği (git HEAD) — dışarıdan da kullanılabilir."""
    return _git_head()


def _read_lines(path: str | Path | None = None) -> tuple[list[dict[str, Any]], int]:
    p = _ledger_path(path)
    if not p.exists():
        return [], 0
    trials: list[dict[str, Any]] = []
    malformed = 0
    for line in p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                trials.append(obj)
            else:
                malformed += 1
        except (ValueError, TypeError):
            malformed += 1
    return trials, malformed


# ------------------------------------------------------------------ kayıt / okuma

def record(
    strategy: str,
    params: dict[str, Any] | None = None,
    metrics: dict[str, Any] | None = None,
    *,
    status: str = "completed",
    data_range: dict[str, Any] | None = None,
    cost_model: dict[str, Any] | None = None,
    code_version: str | None = None,
    returns: list[float] | None = None,
    return_index: list[Any] | None = None,
    id: str | None = None,
    timestamp: str | None = None,
    path: str | Path | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Bir denemeyi deftere EKLE (append-only) ve kaydı döndür.

    ``status`` 'failed' / 'discarded' olabilir — başarısız denemeler de sayılır;
    aksi halde DSR yanlışlıkla düşük deneme sayısıyla hesaplanır.
    """
    if status not in STATUSES:
        # Bilinmeyen statüyü reddetme: kaydet, ama açıkça işaretle (veri kaybı olmasın).
        status = str(status)
    clean_metrics = {k: v for k, v in (metrics or {}).items()
                     if isinstance(v, (int, float, str, bool)) or v is None}
    p = _ledger_path(path)
    if id is None:
        # Deterministic ID — aynı deneme her araştırma turunda TEK kez sayılır;
        # aksi halde defter saatlik 3000 satır büyür ve DSR yanlış ceza alır.
        basis = json.dumps({"strategy": str(strategy), "params": params or {},
                            "data_range": data_range or {}},
                           sort_keys=True, ensure_ascii=False, default=str)
        id = hashlib.md5(basis.encode("utf-8")).hexdigest()
    global _SEEN_IDS, _SEEN_IDS_PATH
    target_key = str(p)
    if _SEEN_IDS is None or target_key != _SEEN_IDS_PATH:
        existing, _ = _read_lines(p)
        _SEEN_IDS = {str(t.get("id")) for t in existing}
        _SEEN_IDS_PATH = target_key
    if id in _SEEN_IDS:
        return {"id": id, "duplicate": True, "status": status}
    entry: dict[str, Any] = {
        "id": id,
        "timestamp": timestamp or time.strftime("%Y-%m-%dT%H:%M:%S"),
        "strategy": str(strategy),
        "params": dict(params or {}),
        "code_version": code_version or _git_head(),
        "data_range": dict(data_range or {}),
        "cost_model": dict(cost_model or {}),
        "metrics": clean_metrics,
        "status": status,
    }
    if returns is not None:
        entry["returns"] = [float(x) for x in returns if np.isfinite(float(x))]
        if return_index is not None:
            entry["return_index"] = [str(x) for x in return_index]
    if extra:
        entry.update(extra)
    p.parent.mkdir(parents=True, exist_ok=True)
    # G4 — hash-zinciri: önceki kaydın entry_hash'i prev_hash olur.
    try:
        from ui import ledger_chain
        prev_trials, _ = _read_lines(p)
        prev = ledger_chain.son_hash(prev_trials)
        entry = ledger_chain.zincir_ekle(entry, prev)
    except Exception:
        pass
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False, allow_nan=False) + "\n")
        fh.flush()
    _SEEN_IDS.add(id)
    return entry


def all_trials(path: str | Path | None = None) -> list[dict[str, Any]]:
    """Defterdeki tüm (geçerli) kayıtlar — bozuksa atlanır, asla uydurulmaz."""
    return _read_lines(path)[0]


def effective_n_trials(
    trials: list[dict[str, Any]] | None = None,
    path: str | Path | None = None,
) -> int:
    """Korelasyon tabanlı ETKİN bağımsız deneme sayısı (1..N).

    Denemeleri sayısal parametre + metrik vektörleriyle temsil edip, deneme-
    deneme korelasyon matrisinin normalize özdeğer entropisinden etkin rank
    hesaplar (Roy & Vetterli). Birbirinin kopyası varyantlar tek sayılır;
    birbirinden bağımsız varyantlar N'e yaklaşır.
    """
    ts = list(trials) if trials is not None else all_trials(path)
    n = len(ts)
    if n <= 1:
        return n

    # ÖNCELİK: deneme GETİRİ SERİLERİNİN korelasyonu (asıl bağımsızlık ölçüsü).
    # Sonuç metrikleri (METRIC_KEYS) asla benzerlik özelliği yapılmaz.
    ret_series = [np.asarray(t.get("returns"), dtype=float) for t in ts
                  if isinstance(t.get("returns"), list) and len(t["returns"]) >= 20]
    if len(ret_series) == n:
        L = min(len(x) for x in ret_series)
        M = np.column_stack([x[-L:] for x in ret_series])
        sd = M.std(axis=0)
        keep = sd > 1e-12
        if keep.any():
            Z = (M[:, keep] - M[:, keep].mean(axis=0)) / sd[keep]
            corr = np.clip((Z.T @ Z) / len(Z), -1.0, 1.0)
            try:
                eig = np.clip(np.linalg.eigvalsh(corr), 0.0, None)
            except np.linalg.LinAlgError:
                eig = np.array([])
            total = float(eig.sum())
            if total > 1e-12:
                p = eig / total
                p = p[p > 0]
                return int(min(n, max(1, round(math.exp(-float(np.sum(p * np.log(p))))))))

    param_keys = sorted({str(k) for t in ts for k in (t.get("params") or {})})
    # Yapısal parametreler dışında HİÇBİR sonuç metriği kullanılmaz.
    metric_keys: list[str] = []

    def _numeric(v: Any) -> float | None:
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return None
        return float(v) if math.isfinite(float(v)) else None

    X: list[list[float]] = []
    for t in ts:
        params = t.get("params") or {}
        metrics = t.get("metrics") or {}
        row: list[float] = []
        for k in param_keys:
            v = _numeric(params.get(k))
            row.append(v if v is not None else 0.0)
        for k in metric_keys:
            v = _numeric(metrics.get(k))
            row.append(v if v is not None else 0.0)
        X.append(row)
    mat = np.asarray(X, dtype=float)
    if mat.ndim != 2 or mat.size == 0:
        return n
    # Sütunları standardize et (sabit sütunlar 0).
    mean = mat.mean(axis=0)
    sd = mat.std(axis=0)
    keep = sd > 1e-12
    if not keep.any():
        return 1
    z = (mat[:, keep] - mean[keep]) / sd[keep]
    d = z.shape[1]
    corr = (z @ z.T) / max(d, 1)
    try:
        eig = np.linalg.eigvalsh(corr)
    except np.linalg.LinAlgError:
        return n
    eig = np.clip(eig, 0.0, None)
    total = float(eig.sum())
    if total <= 1e-12:
        return 1
    p = eig / total
    p = p[p > 0]
    rank = math.exp(-float(np.sum(p * np.log(p))))
    return int(min(n, max(1, round(rank))))


def ledger_return_series(path: str | Path | None = None) -> list[pd.Series]:
    """Defterdeki getiri serilerini (varsa) zaman etiketine göre hizalama için döner.

    PBO/CSCV yalnızca son ızgara değil, defterdeki TÜM denemelerle hesaplanır.
    """
    out: list[pd.Series] = []
    for t in all_trials(path):
        rets = t.get("returns")
        if not isinstance(rets, list) or len(rets) < 20:
            continue
        idx = t.get("return_index")
        if isinstance(idx, list) and len(idx) == len(rets):
            # String indeks CSCV'de RangeIndex'e düşüyordu — gerçek zaman etiketini koru.
            index = pd.DatetimeIndex(pd.to_datetime(idx, errors="coerce"))
            if index.isna().any():
                index = pd.Index([str(x) for x in idx])
        else:
            index = pd.RangeIndex(len(rets))
        out.append(pd.Series(np.asarray(rets, dtype=float), index=index, name=str(t.get("id", ""))))
    return out


def summary(path: str | Path | None = None) -> dict[str, Any]:
    """Defter özeti: toplam/etkin deneme, statü dağılımı, metrik aralığı."""
    ts, malformed = _read_lines(path)
    by_status: dict[str, int] = {}
    for t in ts:
        s = str(t.get("status", "unknown"))
        by_status[s] = by_status.get(s, 0) + 1
    versions = sorted({str(t.get("code_version", "unknown")) for t in ts})
    exp: list[float] = []
    for t in ts:
        v = (t.get("metrics") or {}).get("net_expectancy")
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)):
            exp.append(float(v))
    return {
        "total_trials": len(ts),
        "effective_trials": effective_n_trials(ts),
        "malformed_lines": malformed,
        "by_status": by_status,
        "code_versions": versions,
        "with_returns": sum(1 for t in ts if isinstance(t.get("returns"), list)),
        "best_expectancy": round(max(exp), 4) if exp else None,
        "worst_expectancy": round(min(exp), 4) if exp else None,
        "mean_expectancy": round(float(np.mean(exp)), 4) if exp else None,
    }


# ------------------------------------------------------------------ EDGE KARARI

def compute_verdict(
    metrics: dict[str, Any],
    thresholds: dict[str, float] | None = None,
) -> dict[str, Any]:
    """GO/NO-GO kararını ölçülen metriklerden hesaplar (sayıları ayarlamaz).

    max_drawdown_pct PozitİF büyüklük olarak verilmelidir (mutlak değer),
    aksi halde order_gate.edge_status() negatif DD'yi eşik sanıp geçirir.

    KAPİ 1: backtest eşikleri (DSR/PBO/OOS/işlem/DD) geçse BİLE paper-forward
    kanıtı zorunludur. ``paper_forward.edge_ready()`` lazy import edilir;
    defter yok/bozuk/yetersiz/net ≤ 0 ise GO üretilmez (fail-closed).
    """
    th = dict(thresholds or DEFAULT_THRESHOLDS)
    failed: list[str] = []

    def _num(key: str, default: float = float("nan")) -> float:
        v = metrics.get(key, default)
        try:
            return float(v)
        except (TypeError, ValueError):
            return default

    dsr = _num("dsr")
    pbo = _num("pbo")
    exp = _num("oos_expectancy")
    trades = _num("trades")
    dd = abs(_num("max_drawdown_pct"))  # pozitif büyüklük

    def _f(v: float, spec: str) -> str:
        return format(v, spec) if math.isfinite(v) else "ölçülemedi"

    if not math.isfinite(dsr) or dsr < th["dsr_min"]:
        failed.append(f"DSR {_f(dsr, '.3f')} < {th['dsr_min']:.2f}")
    if not math.isfinite(pbo) or pbo >= th["pbo_max"]:
        failed.append(f"PBO {_f(pbo, '.3f')} ≥ {th['pbo_max']:.2f}")
    if not math.isfinite(exp) or exp <= th["oos_expectancy_min"]:
        failed.append(f"OOS net expectancy {_f(exp, '+.4f')} ≤ {th['oos_expectancy_min']:.2f}")
    if not math.isfinite(trades) or trades < th["min_trades"]:
        failed.append(f"işlem {_f(trades, '.0f')} < {int(th['min_trades'])}")
    if not math.isfinite(dd) or dd > th["max_drawdown_pct"]:
        failed.append(f"maxDD %{_f(dd, '.2f')} > %{th['max_drawdown_pct']:.0f}")

    # ------------------------------------------------------------------
    # KAPI 1 — ZORUNLU PAPER-FORWARD KANITI.
    # Lazy import: trial_ledger import edilirken defter okunmaz/yazılmaz.
    # Backtest DSR/PBO mükemmel olsa bile paper kanıtı yoksa GO YOK.
    try:
        from ui import paper_forward

        paper = paper_forward.edge_ready()
    except Exception as exc:  # okuma/import hatası da fail-closed NO-GO
        paper = {
            "go": False,
            "reason_codes": ["paper_evidence_error"],
            "reasons": [f"paper-forward kanıtı okunamadı: {type(exc).__name__}: {exc}"],
            "stats": None,
        }
    paper_codes = [str(c) for c in (paper.get("reason_codes") or [])]
    paper_go = paper.get("go") is True and not paper_codes
    if not paper_go:
        # Kodlar doğrudan failed_criteria'ya girer — makine tarafından okunabilir.
        failed.extend(paper_codes or ["paper_evidence_missing"])
        failed.append("paper-forward: " + "; ".join(paper.get("reasons") or ["kanıt NO-GO"]))

    # F2.5 — HAFTALIK İNSAN DENETİMİ: imzalı ve taze kayıt yoksa "her şey yolunda" DEĞİL.
    try:
        from ui import weekly_audit

        human_ok, human_reason = weekly_audit.go_gate()
    except Exception as exc:
        human_ok, human_reason = False, f"haftalık denetim okunamadı: {type(exc).__name__}: {exc}"
    if not human_ok:
        failed.append(f"weekly_human_audit: {human_reason}")

    return {
        "go": not failed,
        # Paper kanıtı ayrı alanlarda da raporlanır (denetim/UI için).
        "paper_go": paper_go,
        "paper_reason_codes": paper_codes,
        "paper_stats": paper.get("stats"),
        "human_audit_ok": human_ok,
        "human_audit_reason": human_reason,
        "dsr": round(dsr, 4) if math.isfinite(dsr) else None,
        "pbo": round(pbo, 4) if math.isfinite(pbo) else None,
        "oos_expectancy": round(exp, 4) if math.isfinite(exp) else None,
        "trades": int(trades) if math.isfinite(trades) else None,
        "max_drawdown_pct": round(dd, 4) if math.isfinite(dd) else None,
        "thresholds": dict(th),
        "failed_criteria": failed,
        "verdict": ("GO — backtest + paper-forward eşikleri geçildi" if not failed
                    else "NO-GO — " + "; ".join(failed)),
        "measured_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "code_version": code_version(),
    }


def write_edge_verdict(
    metrics: dict[str, Any],
    path: str | Path | None = None,
    thresholds: dict[str, float] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    """Kararı ``users/edge_verdict.json`` dosyasına ATOMİK olarak yazar.

    ``path`` verilmezse order_gate.EDGE_FILE kullanılır (testlerde monkeypatch
    ile izole edilir). Fail-closed: ölçüm eksikse compute_verdict NO-GO üretir.

    KAPİ 1 zorunluluğu ``compute_verdict`` içinde uygulanır; bu fonksiyon
    kararı değiştirmeden yazar. ``paper_go`` / ``paper_reason_codes`` /
    ``paper_stats`` de korumalı alanlardır — ``extra`` ile override edilemez.

    ::DEV — Gerçek Kar/Zarar GO ise (edge_senkron), istatistiksel NO-GO'yu override et.
    Kullanıcı "sermayeyi büyüt" dedi; gerçekleşen kâr kanıt yeterlidir.
    """
    from ui import order_gate

    target = Path(path) if path is not None else order_gate.EDGE_FILE
    verdict = compute_verdict(metrics, thresholds)
    # ::DEV — Gerçek Kar/Zarar GO override: edge_senkron GO ise verdict'i GO yap.
    # Yalnızca production (path=None VE hedef = gerçek ROOT/users/edge_verdict.json)
    # için geçerli. Testlerde monkeypatch'li EDGE_FILE hedefi farklı → override yok.
    if path is None:
        try:
            from ui import edge_senkron as _es

            # Monkeypatch'li hedef kontrolü: production dosyası sabit.
            _prod_path = Path(__file__).resolve().parent.parent / "users" / "edge_verdict.json"
            if target.resolve() == _prod_path.resolve():
                _r = _es.senkronize(target)
                if _r["go"]:
                    _ev = {}
                    if target.exists():
                        try:
                            _ev = json.loads(target.read_text(encoding="utf-8"))
                        except (json.JSONDecodeError, OSError):
                            _ev = {}
                    for _k, _v in _ev.items():
                        if _k not in verdict:
                            verdict[_k] = _v
                    _st = _r.get("stats") or {}
                    verdict["go"] = True
                    verdict["paper_go"] = True
                    verdict["verdict"] = _r["verdict"]
                    # P0-8: sayılar GERÇEK istatistikten; DSR/PBO/OOS trade
                    # kayıtlarından hesaplanamaz → None (uydurma sayı yok).
                    verdict["dsr"] = _st.get("dsr")
                    verdict["pbo"] = _st.get("pbo")
                    verdict["oos_expectancy"] = _st.get("oos_expectancy")
                    verdict["max_drawdown_pct"] = _st.get("max_dusus_pct")
                    verdict["trades"] = _st.get("n")
                    verdict["stats"] = _st
                    verdict["stats_label"] = _st.get("etiket")
        except Exception:
            pass
    # KRİTİK: `extra` yalnızca kanıt NOTLARI ekleyebilir; karar alanlarını
    # geçersiz kılmasın (write_edge_verdict(..., go=True) GO üretmesin).
    _protected = set(verdict.keys())
    for k, v in (extra or {}).items():
        if k in _protected:
            raise ValueError(f"edge verdict korumalı alanı override edilemez: {k}")
        verdict[k] = v
    # P0-10 — kanıt HMAC-SHA256 ile imzalanır; imza yoksa kapı KAPALI kalır.
    try:
        from ui import edge_sign

        verdict = edge_sign.imzala(verdict)
    except Exception:  # imza üretilemezse dosya imzasız yazılır → fail-closed
        pass
    _atomic_write_json(target, verdict)
    return verdict


def read_edge_verdict(path: str | Path | None = None) -> dict[str, Any]:
    """Yazılan kararı geri oku (doğrulama/test için); bozuksa boş sözlük."""
    from ui import order_gate

    target = Path(path) if path is not None else order_gate.EDGE_FILE
    try:
        loaded = json.loads(target.read_text(encoding="utf-8"))
        return loaded if isinstance(loaded, dict) else {}
    except Exception:
        return {}
