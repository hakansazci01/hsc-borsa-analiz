# HSC Borsa Analiz - Experiment & Evidence System
# Paper-only evidence logging, GO/NO-GO gap analysis
import asyncio
import hashlib
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum

from sqlalchemy import text

from app.core.config import settings
from app.core.database import (
    get_session,
    Experiment,
    ExperimentEvidence,
    GoGapEntry,
    Decision,
    ParamVersion,
)

logger = logging.getLogger(__name__)


class ExperimentStatus(str, Enum):
    PLANNED = "planned"
    RUNNING = "running"
    COMPLETED = "completed"


class EvidenceVerdict(str, Enum):
    GO = "GO"
    NO_GO = "NO-GO"


@dataclass
class EvidenceCriteria:
    name: str
    threshold: float
    weight: float
    current_value: float = 0.0
    passed: bool = False


class ExperimentService:
    """Manages experiment plans and evidence logging (paper-only)."""

    def __init__(self):
        self.config = settings.experiment
        self.gng_config = settings.go_no_go

    async def create_experiment(
        self,
        name: str,
        config_hash: str,
        fingerprint: str,
        criterion: str,
        params: Dict[str, Any],
    ) -> Experiment:
        """Create a new experiment plan."""
        async with get_session() as session:
            exp = Experiment(
                name=name,
                config_hash=config_hash,
                fingerprint=fingerprint,
                criterion=criterion,
                params=params,
                status=ExperimentStatus.PLANNED.value,
            )
            session.add(exp)
            await session.commit()
            await session.refresh(exp)

        logger.info(f"Created experiment: {exp.id} - {name}")
        return exp

    async def get_experiment(self, exp_id: int) -> Optional[Experiment]:
        async with get_session() as session:
            result = await session.execute(
                text("SELECT * FROM experiments WHERE id = :exp_id"),
                {"exp_id": exp_id}
            )
            row = result.fetchone()
            if row:
                return Experiment(**dict(row._mapping))
        return None

    async def list_experiments(self, status: Optional[str] = None) -> List[Experiment]:
        async with get_session() as session:
            query = "SELECT * FROM experiments"
            params = {}
            if status:
                query += " WHERE status = :status"
                params["status"] = status
            query += " ORDER BY created_at DESC"
            result = await session.execute(text(query), params)
            rows = result.fetchall()
            result.close()
            return [Experiment(**dict(r._mapping)) for r in rows]

    async def submit_evidence(
        self,
        experiment_id: int,
        evidence: Dict[str, Any],
        filled_by: str = "server",
    ) -> Tuple[bool, Optional[str]]:
        """
        Submit evidence for an experiment.
        Returns (success, reason_or_id).
        """
        # Validate experiment exists
        exp = await self.get_experiment(experiment_id)
        if not exp:
            return False, "Deney bulunamadı"

        if exp.status != ExperimentStatus.PLANNED.value:
            return False, "Deney planlanmış durumda değil"

        # Verify criterion matches
        if evidence.get("criterion") != exp.criterion:
            return False, "Criterion mismatch"

        # NO auto-run enforcement
        if evidence.get("auto_run", False):
            return False, "Auto-run not allowed (NO-GO)"

        # Zorunlu kanıt alanları eksikse fail-closed (KeyError yerine RED)
        _eksik = [k for k in ("run_id", "config_hash", "fingerprint",
                              "data_window", "walk_forward")
                  if evidence.get(k) in (None, "")]
        if _eksik:
            return False, "eksik_kanit_alani: " + ",".join(_eksik)

        # Force verdict to NO-GO
        evidence["verdict"] = EvidenceVerdict.NO_GO.value
        evidence["live_allowed"] = False

        async with get_session() as session:
            ev = ExperimentEvidence(
                experiment_id=experiment_id,
                run_id=evidence["run_id"],
                config_hash=evidence["config_hash"],
                fingerprint=evidence["fingerprint"],
                data_window=evidence["data_window"],
                walk_forward=evidence["walk_forward"],
                trials=evidence.get("trials", 0),
                net_after_fee=evidence.get("net_after_fee"),
                hodl_delta=evidence.get("hodl_delta"),
                dsr=evidence.get("dsr"),
                pbo=evidence.get("pbo"),
                oos_expectancy=evidence.get("oos_expectancy"),
                trades=evidence.get("trades"),
                max_drawdown_pct=evidence.get("max_drawdown_pct"),
                verdict=EvidenceVerdict.NO_GO.value,
                live_allowed=False,
                auto_run=False,
                filled_by=filled_by,
                notes=evidence.get("notes", ""),
                criterion=evidence["criterion"],
            )
            session.add(ev)

            # Update experiment status
            exp.status = ExperimentStatus.COMPLETED.value
            exp.completed_at = datetime.now(timezone.utc)
            await session.commit()
            await session.refresh(ev)

        logger.info(f"Evidence submitted for experiment {experiment_id}: {ev.id} - NO-GO")
        return True, str(ev.id)

    async def get_evidence_log(self, experiment_id: Optional[int] = None) -> List[ExperimentEvidence]:
        async with get_session() as session:
            query = "SELECT * FROM experiment_evidence"
            params = {}
            if experiment_id:
                query += " WHERE experiment_id = :experiment_id"
                params = {"experiment_id": experiment_id}
            query += " ORDER BY at DESC"
            result = await session.execute(text(query), params)
            rows = result.fetchall()
            result.close()
            return [ExperimentEvidence(**dict(r._mapping)) for r in rows]

    async def get_evidence_count(self) -> int:
        async with get_session() as session:
            result = await session.execute(text("SELECT COUNT(*) FROM experiment_evidence"))
            value = result.scalar()
            result.close()
            return value or 0

    async def suggest_evidence_fields(self, criterion: str) -> Optional[Dict[str, Any]]:
        """
        Suggest evidence fields based on recent optimization results.
        Returns pre-filled values for the evidence form.
        """
        # Get latest optimization results for the criterion
        async with get_session() as session:
            result = await session.execute(
                text("""
                    SELECT params FROM param_versions
                    WHERE is_active = 1
                    ORDER BY version DESC
                    LIMIT 1
                """)
            )
            row = result.fetchone()
            if not row:
                return None

            params = row.params
            metrics = params.get("metrics", {})

            return {
                "run_id": f"run_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
                "config_hash": params.get("sha256", "")[:16],
                "fingerprint": params.get("sha256", "")[:16],
                "net_after_fee": metrics.get("oos_expectancy"),
                "dsr": metrics.get("dsr"),
                "pbo": metrics.get("pbo"),
                "oos_expectancy": metrics.get("oos_expectancy"),
                "trades": metrics.get("trades"),
                "max_drawdown_pct": metrics.get("max_drawdown"),
            }


class GoGapAnalyzer:
    """Analyzes GO/NO-GO criteria gaps."""

    def __init__(self):
        self.gng_config = settings.go_no_go

    async def analyze(self) -> Dict[str, Any]:
        """Analyze current state against GO/NO-GO criteria."""
        criteria_results = []
        evidence_entered = 0
        evidence_verified = 0

        # SQLite :memory: StaticPool TEK bağlantı paylaşır; arka plan yazıcılarıyla
        # (data_feeds/signal_engine) aynı bağlantıda "SQL statements in progress"
        # hatasını önlemek için ortak DB yazma kilidi kullanılır.
        from app.services.data_feeds import _db_write_lock

        async with _db_write_lock:
            async with get_session() as session:
                # Get latest param version metrics
                result = await session.execute(
                    text("SELECT params FROM param_versions WHERE is_active = 1 ORDER BY version DESC LIMIT 1")
                )
                row = result.fetchone()
                current_metrics = row.params.get("metrics", {}) if row else {}
                result.close()

                # Get evidence count (evidence_verified, go_gap tablosunun kolonudur)
                ev_result = await session.execute(
                    text("SELECT COUNT(*) FROM go_gap WHERE evidence_verified = 1")
                )
                evidence_verified = ev_result.scalar() or 0
                ev_result.close()

                ev_result2 = await session.execute(
                    text("SELECT COUNT(*) FROM experiment_evidence")
                )
                evidence_entered = ev_result2.scalar() or 0
                ev_result2.close()

        for criterion in self.gng_config.criteria:
            name = criterion.name
            threshold = criterion.threshold
            weight = criterion.weight

            current = current_metrics.get(name, 0.0)
            passed = self._check_criterion(name, current, threshold)

            criteria_results.append({
                "criterion": name,
                "threshold": threshold,
                "current": current,
                "passed": passed,
                "weight": weight,
            })

            if passed:
                evidence_verified += 1

        gap_count = sum(1 for c in criteria_results if not c["passed"])
        next_evidence = [
            c["criterion"] for c in criteria_results
            if not c["passed"]
        ][:3]

        # Store gap entry (ortak DB yazma kilidiyle serileştir)
        async with _db_write_lock:
            async with get_session() as session:
                for c in criteria_results:
                    entry = GoGapEntry(
                        criterion=c["criterion"],
                        threshold=c["threshold"],
                        current_value=c["current"],
                        passed=c["passed"],
                        evidence_entered=evidence_entered > 0,
                        evidence_verified=c["passed"],
                    )
                    session.add(entry)
                await session.commit()

        return {
            "gapCount": gap_count,
            "evidenceEntered": evidence_entered,
            "evidenceVerified": evidence_verified,
            "criteria": criteria_results,
            "nextEvidence": next_evidence,
        }

    def _check_criterion(self, name: str, current: float, threshold: float) -> bool:
        """Check if criterion passes."""
        if name == "min_dsr":
            return current >= threshold
        elif name == "max_pbo":
            return current <= threshold
        elif name == "min_oos_expectancy":
            return current >= threshold
        elif name == "min_trades":
            return current >= threshold
        elif name == "max_drawdown":
            return current <= threshold
        return False


class ExperimentLogService:
    """Combined service for experiments and GO/NO-GO analysis."""

    def __init__(self):
        self.experiments = ExperimentService()
        self.gap = GoGapAnalyzer()

    async def get_experiment_plan_summary(self) -> Dict[str, Any]:
        """Get summary for /experiment_plan endpoint."""
        experiments = await self.experiments.list_experiments()
        evidence_count = await self.experiments.get_evidence_count()

        return {
            "ok": True,
            "experimentCount": len(experiments),
            "totalTrials": sum(e.params.get("trials", 0) for e in experiments),
            "evidenceCount": evidence_count,
        }

    async def get_experiment_log(self) -> Dict[str, Any]:
        """Get evidence log for /experiment_log endpoint."""
        evidence = await self.experiments.get_evidence_log()

        entries = []
        for ev in evidence:
            entries.append({
                "id": ev.id,
                "experiment_id": ev.experiment_id,
                "run_id": ev.run_id,
                "at": ev.at.isoformat(),
                "verdict": ev.verdict,
                "live_allowed": ev.live_allowed,
                "criterion": ev.criterion,
                "dsr": ev.dsr,
                "pbo": ev.pbo,
                "oos_expectancy": ev.oos_expectancy,
            })

        return {
            "ok": True,
            "count": len(entries),
            "entries": entries,
        }

    async def get_go_gap(self) -> Dict[str, Any]:
        """Get GO/NO-GO gap analysis."""
        analysis = await self.gap.analyze()
        return {"ok": True, **analysis}

    async def submit_evidence(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Submit evidence via POST /experiment_log."""
        # Find or create experiment
        criterion = data.get("criterion", "")
        config_hash = data.get("config_hash", "")
        fingerprint = data.get("fingerprint", "")

        # Try to find existing planned experiment
        experiments = await self.experiments.list_experiments(ExperimentStatus.PLANNED.value)
        exp = None
        for e in experiments:
            if e.criterion == criterion and e.config_hash == config_hash:
                exp = e
                break

        if not exp:
            exp = await self.experiments.create_experiment(
                name=f"Experiment {criterion}",
                config_hash=config_hash,
                fingerprint=fingerprint,
                criterion=criterion,
                params=data.get("data_window", {}),
            )

        success, result = await self.experiments.submit_evidence(exp.id, data, data.get("filled_by", "mobil"))

        if success:
            return {"ok": True, "id": result}
        else:
            return {"ok": False, "reason": result}

    async def suggest_fields(self, criterion: str) -> Dict[str, Any]:
        """Get suggested evidence fields."""
        suggestions = await self.experiments.suggest_evidence_fields(criterion)
        if suggestions:
            return {"ok": True, **suggestions}
        return {"ok": False, "reason": "No suggestions available"}


# Global services
experiment_service = ExperimentService()
go_gap_analyzer = GoGapAnalyzer()
experiment_log_service = ExperimentLogService()