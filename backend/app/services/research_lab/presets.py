"""Owner-scoped preset revisions point to the original, hash-verified run."""
import re
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.processing_run import ProcessingRun
from app.models.research_preset import ResearchPresetRevision, ResearchReplayRequest
from app.schemas.portfolio_history_runs import FrozenPortfolioHistory
from app.schemas.research_lab import AllocationRequest, PeerDiscoveryRequest, ReportRequest, ResearchRunResult, SimulationRequest
from app.schemas.research_presets import ResearchPresetRead, ResearchPresetReplayRequest, ResearchPresetSave
from app.services.research_lab import service
from app.services.research_lab.common import digest
from app.services.research_lab.errors import ResearchAdapterError
from app.services.research_lab.runner import WORKER_TIMEOUT_SECONDS


_INPUT_MODELS = {
    "allocation": AllocationRequest, "simulation": SimulationRequest,
    "peers": PeerDiscoveryRequest, "report": ReportRequest,
}
_CREDENTIAL_FIELD = re.compile(
    r"(?i)^(?:api[_ -]?key|authorization|access[_ -]?token|refresh[_ -]?token|"
    r"client[_ -]?secret|password|passwd|private[_ -]?key|credentials?)$"
)
_CREDENTIAL_VALUE = re.compile(
    r"(?i)(?:\b(?:bearer|basic)\s+[A-Za-z0-9_~+./=-]{6,}"
    r"|\b(?:api[_ -]?key|authorization|(?:access|refresh)[_ -]?token|client[_ -]?secret|token|password|passwd|secret)\s*[:=]\s*\S+"
    r"|[a-z][a-z0-9+.-]*://[^/\s]+:[^/\s]+@|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_[A-Za-z0-9]{16,}|github_pat_[A-Za-z0-9_]{16,}|sk-[a-zA-Z0-9_-]{16,}|AKIA[0-9A-Z]{16}))"
)


def _contains_credentials(value) -> bool:
    if isinstance(value, str):
        return bool(_CREDENTIAL_VALUE.search(value))
    if isinstance(value, list):
        return any(_contains_credentials(item) for item in value)
    if isinstance(value, dict):
        return any(_CREDENTIAL_FIELD.fullmatch(key) or _contains_credentials(key) or _contains_credentials(item)
                   for key, item in value.items())
    return False


def _checked_input(saved: dict):
    if _contains_credentials(saved["input"]):
        raise ResearchAdapterError("RESEARCH_PRESET_CREDENTIAL", "Remove credentials before saving or replaying a preset.")
    try:
        model = FrozenPortfolioHistory if saved["manifest"]["source_assertion"] == "owned_portfolio_history" else _INPUT_MODELS[saved["kind"]]
        parsed = model.model_validate(saved["input"])
    except (ValidationError, KeyError):
        raise ResearchAdapterError("RESEARCH_PRESET_INPUT_CHANGED", "The saved input no longer matches this adapter contract.", 409) from None
    if digest(parsed.model_dump(mode="json")) != saved["manifest"]["input_sha256"]:
        raise ResearchAdapterError("RESEARCH_PRESET_INPUT_CHANGED", "The current adapter cannot replay these exact saved inputs.", 409)
    return parsed


def save_preset(db: Session, user_id: str, payload: ResearchPresetSave) -> ResearchPresetRead:
    if _contains_credentials(payload.name):
        raise ResearchAdapterError("RESEARCH_PRESET_CREDENTIAL", "Remove credentials from the preset name.")
    saved = service.saved_run(db, user_id, payload.run_id)
    if payload.input_sha256 != saved["manifest"]["input_sha256"]:
        raise ResearchAdapterError("RESEARCH_PRESET_HASH_MISMATCH", "The selected input hash does not match the saved run.", 409)
    _checked_input(saved)
    key = payload.name.casefold()
    versions = select(ResearchPresetRevision).where(
        ResearchPresetRevision.user_id == user_id, ResearchPresetRevision.name_key == key,
    )
    latest = db.scalar(versions.order_by(ResearchPresetRevision.version.desc()).limit(1))
    revision_number = payload.expected_version + 1
    original_hash = digest(saved)

    def prior_attempt() -> ResearchPresetRead | None:
        row = db.scalar(versions.where(ResearchPresetRevision.version == revision_number))
        if row is None:
            return None
        if row.source_run_id == payload.run_id and row.receipt_sha256 == original_hash:
            return ResearchPresetRead.model_validate(row)
        raise ResearchAdapterError("RESEARCH_PRESET_VERSION_CONFLICT", "The preset version changed. Reload its versions and retry.", 409)

    if (latest.version if latest else 0) != payload.expected_version:
        prior = prior_attempt()
        if prior is not None:
            return prior
        raise ResearchAdapterError("RESEARCH_PRESET_VERSION_CONFLICT", "The expected preset version does not exist.", 409)
    revision = ResearchPresetRevision(
        user_id=user_id, name=latest.name if latest else payload.name, name_key=key,
        version=revision_number, kind=saved["kind"], source_run_id=payload.run_id,
        input_sha256=payload.input_sha256, output_sha256=saved["manifest"]["output_sha256"],
        receipt_sha256=original_hash,
    )
    db.add(revision)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        prior = prior_attempt()
        if prior is not None:
            return prior
        raise
    return ResearchPresetRead.model_validate(revision)


def list_presets(db: Session, user_id: str, limit: int, before_id: int | None) -> list[ResearchPresetRead]:
    query = select(ResearchPresetRevision).where(ResearchPresetRevision.user_id == user_id)
    if before_id is not None:
        query = query.where(ResearchPresetRevision.id < before_id)
    return [ResearchPresetRead.model_validate(row) for row in
            db.scalars(query.order_by(ResearchPresetRevision.id.desc()).limit(limit))]


def _repeat_replay(db: Session, user_id: str, claim: ResearchReplayRequest, preset_id: int) -> ResearchRunResult:
    if claim.preset_id != preset_id:
        raise ResearchAdapterError("RESEARCH_REPLAY_KEY_CONFLICT", "This replay request belongs to a different preset version.", 409)
    run = db.scalar(service._owned_query(user_id).where(ProcessingRun.id == claim.run_id))
    if run is None:
        raise ResearchAdapterError("RESEARCH_RUN_NOT_FOUND", "Research run not found.", 404)
    if run.status != "success":
        pending = run.status == "running"
        started = run.started_at if run.started_at.tzinfo else run.started_at.replace(tzinfo=UTC)
        # Allow extra time for subprocess startup, scheduling and receipt persistence.
        if pending and datetime.now(UTC) - started > timedelta(seconds=3 * WORKER_TIMEOUT_SECONDS):
            error = ResearchAdapterError(
                "RESEARCH_REPLAY_OUTCOME_UNKNOWN",
                "The original replay has no completion receipt after its worker window. Start a new replay to retry.", 409,
            )
            error.processing_run_id = run.id
            raise error
        error = ResearchAdapterError(
            "RESEARCH_REPLAY_IN_PROGRESS" if pending else "RESEARCH_REPLAY_FAILED",
            "The original replay is still running." if pending else "The original replay failed. Start a new replay to retry.",
            409,
        )
        error.processing_run_id = run.id
        raise error
    saved = service.saved_run(db, user_id, run.id)
    return ResearchRunResult.model_validate({k: v for k, v in saved.items() if k != "input"})


def replay_preset(db: Session, user_id: str, preset_id: int, payload: ResearchPresetReplayRequest) -> ResearchRunResult:
    revision = db.scalar(select(ResearchPresetRevision).where(
        ResearchPresetRevision.user_id == user_id, ResearchPresetRevision.id == preset_id,
    ))
    if revision is None:
        raise ResearchAdapterError("RESEARCH_PRESET_NOT_FOUND", "Research preset not found.", 404)
    if payload.input_sha256 != revision.input_sha256:
        raise ResearchAdapterError("RESEARCH_PRESET_HASH_MISMATCH", "The selected hash does not match this preset version.", 409)
    request_key = str(payload.request_key or uuid4())
    existing = db.get(ResearchReplayRequest, (user_id, request_key))
    if existing:
        return _repeat_replay(db, user_id, existing, preset_id)
    saved = service.saved_run(db, user_id, revision.source_run_id)
    if (digest(saved) != revision.receipt_sha256 or saved["manifest"]["input_sha256"] != revision.input_sha256
            or saved["manifest"]["output_sha256"] != revision.output_sha256 or saved["kind"] != revision.kind):
        raise ResearchAdapterError("RESEARCH_PRESET_SOURCE_CHANGED", "The source receipt has changed since this preset version was saved.", 409)
    parsed = _checked_input(saved)
    origin = {
        "preset_id": revision.id, "preset_name": revision.name, "preset_version": revision.version,
        "source_run_id": revision.source_run_id, "source_output_sha256": revision.output_sha256,
    }
    # The worker runs only after its receipt and request key commit together.
    run = service.start_research_run(db, user_id, revision.kind, saved["input"], origin=origin, commit=False)
    db.add(ResearchReplayRequest(user_id=user_id, request_key=request_key, preset_id=preset_id, run_id=run.id))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.get(ResearchReplayRequest, (user_id, request_key))
        if existing is None:
            raise
        return _repeat_replay(db, user_id, existing, preset_id)
    return service.execute(db, user_id, saved["kind"], parsed, reserved_run=run, replay_source=saved)
