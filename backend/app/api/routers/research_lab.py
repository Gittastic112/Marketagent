"""Authenticated research operations; every calculation has an owned receipt."""

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.errors import PublicApiError
from app.db.session import get_db
from app.schemas.common import ApiMeta, ApiResponse
from app.schemas.research_lab import (
    AllocationRequest,
    PeerDiscoveryRequest,
    ReportRequest,
    ResearchCapabilities,
    ResearchRunResult,
    ResearchRunSummary,
    SimulationRequest,
)
from app.schemas.research_presets import ResearchPresetRead, ResearchPresetReplayRequest, ResearchPresetSave
from app.schemas.portfolio_history_runs import PortfolioHistoryRunRequest
from app.services.research_lab.portfolio_history_runs import submit_history_run
from app.services.research_lab import presets, service
from app.services.research_lab.common import canonical_json
from app.services.research_lab.errors import ResearchAdapterError
from app.services.research_lab.reporting import render_html


router = APIRouter(prefix="/api/research-lab", tags=["research-lab"])


def _public(exc: ResearchAdapterError) -> PublicApiError:
    return PublicApiError(
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
        processing_run_id=getattr(exc, "processing_run_id", None),
        retryable=exc.code in {"RESEARCH_WORKER_BUSY", "RESEARCH_TIMEOUT", "RESEARCH_REPLAY_IN_PROGRESS", "PORTFOLIO_RESEARCH_IN_PROGRESS"},
    )


def _execute(
    db: Session, user: dict, kind: service.Kind, payload
) -> ApiResponse[ResearchRunResult]:
    try:
        result = service.execute(db, str(user["id"]), kind, payload)
    except ResearchAdapterError as exc:
        raise _public(exc) from exc
    return ApiResponse(
        data=result,
        meta=ApiMeta(
            source=result.manifest.adapter,
            warnings=result.warnings,
            last_updated=result.manifest.created_at,
            confidence="low",
        ),
    )


@router.get("/capabilities", response_model=ApiResponse[ResearchCapabilities])
def research_capabilities() -> ApiResponse[ResearchCapabilities]:
    return ApiResponse(data=service.capabilities())


@router.post("/allocation", response_model=ApiResponse[ResearchRunResult])
def allocation(
    payload: AllocationRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    return _execute(db, user, "allocation", payload)


@router.post("/simulation", response_model=ApiResponse[ResearchRunResult])
def simulation(
    payload: SimulationRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    return _execute(db, user, "simulation", payload)


@router.post("/report", response_model=ApiResponse[ResearchRunResult])
def report(
    payload: ReportRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    return _execute(db, user, "report", payload)


@router.post("/peers", response_model=ApiResponse[ResearchRunResult])
def peers(
    payload: PeerDiscoveryRequest,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    return _execute(db, user, "peers", payload)


@router.post("/portfolio-history/{portfolio_id}/runs", response_model=ApiResponse[ResearchRunResult])
def portfolio_history_run(portfolio_id: int, payload: PortfolioHistoryRunRequest,
                          db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    try:
        result = submit_history_run(db, str(user["id"]), portfolio_id, payload)
    except ResearchAdapterError as exc:
        raise _public(exc) from exc
    return ApiResponse(data=result, meta=ApiMeta(source=result.manifest.adapter,
        status="partial" if result.result["outcome"] == "held" else "success",
        last_updated=result.manifest.created_at, warnings=result.warnings, confidence="low"))


@router.get("/runs", response_model=ApiResponse[list[ResearchRunSummary]])
def runs(
    limit: int = Query(default=25, ge=1, le=100),
    before_run_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    return ApiResponse(data=service.history(db, str(user["id"]), limit, before_run_id))


@router.post("/presets", response_model=ApiResponse[ResearchPresetRead])
def save_preset(payload: ResearchPresetSave, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    try:
        return ApiResponse(data=presets.save_preset(db, str(user["id"]), payload))
    except ResearchAdapterError as exc:
        raise _public(exc) from exc


@router.get("/presets", response_model=ApiResponse[list[ResearchPresetRead]])
def list_presets(
    limit: int = Query(default=25, ge=1, le=100), before_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db), user: dict = Depends(get_current_user),
):
    return ApiResponse(data=presets.list_presets(db, str(user["id"]), limit, before_id))


@router.post("/presets/{preset_id}/replay", response_model=ApiResponse[ResearchRunResult])
def replay_preset(
    preset_id: int, payload: ResearchPresetReplayRequest,
    db: Session = Depends(get_db), user: dict = Depends(get_current_user),
):
    try:
        result = presets.replay_preset(db, str(user["id"]), preset_id, payload)
    except ResearchAdapterError as exc:
        raise _public(exc) from exc
    return ApiResponse(data=result, meta=ApiMeta(
        source=result.manifest.adapter, warnings=result.warnings,
        last_updated=result.manifest.created_at, confidence="low",
    ))


@router.get("/runs/{run_id}", response_model=ApiResponse[ResearchRunResult])
def run(
    run_id: int, db: Session = Depends(get_db), user: dict = Depends(get_current_user)
):
    try:
        saved = service.saved_run(db, str(user["id"]), run_id)
    except ResearchAdapterError as exc:
        raise _public(exc) from exc
    return ApiResponse(
        data=ResearchRunResult.model_validate(
            {key: value for key, value in saved.items() if key != "input"}
        )
    )


@router.get("/runs/{run_id}/export", response_class=Response)
def export(
    run_id: int, db: Session = Depends(get_db), user: dict = Depends(get_current_user)
):
    try:
        saved = service.saved_run(db, str(user["id"]), run_id)
    except ResearchAdapterError as exc:
        raise _public(exc) from exc
    return Response(
        canonical_json(saved),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="marketagent-research-{run_id}.json"',
            "Cache-Control": "private, no-store",
        },
    )


@router.get("/runs/{run_id}/report.html", response_class=Response)
def html_report(
    run_id: int, db: Session = Depends(get_db), user: dict = Depends(get_current_user)
):
    try:
        saved = service.saved_run(db, str(user["id"]), run_id)
    except ResearchAdapterError as exc:
        raise _public(exc) from exc
    return Response(
        render_html(saved),
        media_type="text/html",
        headers={
            "Content-Disposition": f'attachment; filename="marketagent-research-{run_id}.html"',
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; sandbox",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )
