from typing import Sequence, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

import app.api.schemas as schemas
from app.api.dependencies import get_current_user
from app.api.errors import PublicApiError
from app.db.session import get_db
from app.models.company import Company
from app.models.dcf import ValuationModel, DcfAssumptionSet, DcfOutput, DcfProjectionYear, DcfSensitivityTable
from app.services.dcf import calculate_dcf
from app.services.reverse_dcf_service import solve_saved_reverse_dcf
from app.services.industry_mapping import IndustryMappingService
from app.services.industry_assumption import IndustryAssumptionService
from app.services.valuation_context import build_company_valuation_context
from fastapi import Response
from app.schemas.first_valuation import DraftSourceProposal, FirstModelConfirm, FirstModelPreview, FirstModelPreviewRead, FirstModelSaved
from app.services.first_valuation import attach_sources, confirm_first_model, preview_first_model
from app.services.valuation_setup_draft import ValuationSetupDraftService
from app.services.assumption_versions import AssumptionVersionConflict, create_assumption_version, preview_assumption_version, version_receipts
from app.services.financial_impact import financial_impact
from app.services.valuation_bridges import input_review
from app.schemas.valuation_preview import InputReview
from app.schemas.valuation_preview import FinancialImpactRead, ValuationPreviewRead, ValuationVersionReceiptRead
from app.services.quick_valuation import (
    calculate_quick_valuation,
    generate_quick_valuation_assumptions,
)
from app.schemas.common import ApiResponse
from app.schemas.valuation_inputs import DcfAssumptionVersionWrite
from app.schemas.valuation import StaleValuationReviewCreate, SavedValuationExportRead
from app.services.valuation_review import acknowledge_stale_review, export_saved_valuation

router = APIRouter(prefix="", tags=["valuations"])


@router.post(
    "/api/valuation/quick/assumptions",
    response_model=ApiResponse[schemas.QuickValuationAssumptionsRead],
)
def get_quick_valuation_assumptions(
    payload: schemas.QuickValuationAssumptionsRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> ApiResponse[dict[str, Any]]:
    company = db.get(Company, payload.company_id)
    if company is None:
        raise PublicApiError(
            status_code=404,
            code="QUICK_VALUATION_COMPANY_NOT_FOUND",
            message="The selected company was not found.",
        )
    return ApiResponse(data=generate_quick_valuation_assumptions(db, company))


@router.post(
    "/api/valuation/quick/calculate",
    response_model=ApiResponse[schemas.QuickValuationOutputRead],
)
def run_quick_valuation(
    payload: schemas.QuickValuationCalculateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> ApiResponse[dict[str, Any]]:
    company = db.get(Company, payload.company_id)
    if company is None:
        raise PublicApiError(
            status_code=404,
            code="QUICK_VALUATION_COMPANY_NOT_FOUND",
            message="The selected company was not found.",
        )
    return ApiResponse(
        data=calculate_quick_valuation(company, payload),
        meta=schemas.ApiMeta(
            source="deterministic_fcff_dcf",
            confidence="medium",
            warnings=["Quick valuation outputs are calculations from reviewed or user-entered assumptions and are not persisted."],
        ),
    )


def get_owned_valuation_model(db: Session, model_id: int, user_id: str) -> ValuationModel:
    model = db.scalar(
        select(ValuationModel).where(
            ValuationModel.id == model_id,
            ValuationModel.user_id == user_id,
        )
    )
    if model is None:
        raise HTTPException(status_code=404, detail="Valuation model not found")
    return model


def get_owned_assumption_set(
    db: Session,
    model_id: int,
    assumption_id: int,
    user_id: str,
) -> DcfAssumptionSet:
    get_owned_valuation_model(db, model_id, user_id)
    assumption_set = db.scalar(
        select(DcfAssumptionSet).where(
            DcfAssumptionSet.id == assumption_id,
            DcfAssumptionSet.valuation_model_id == model_id,
        )
    )
    if assumption_set is None:
        raise HTTPException(status_code=404, detail="Assumption set not found")
    return assumption_set


def get_owned_assumption_set_by_id(
    db: Session,
    assumption_id: int,
    user_id: str,
) -> DcfAssumptionSet:
    assumption_set = db.scalar(
        select(DcfAssumptionSet)
        .join(ValuationModel, DcfAssumptionSet.valuation_model_id == ValuationModel.id)
        .where(
            DcfAssumptionSet.id == assumption_id,
            ValuationModel.user_id == user_id,
        )
    )
    if assumption_set is None:
        raise HTTPException(status_code=404, detail="Assumption set not found")
    return assumption_set


@router.get("/api/valuation/context/company/{company_id}", response_model=ApiResponse[schemas.ValuationCompanyContextRead])
def get_company_valuation_context(company_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    company = db.get(Company, company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    return ApiResponse(data=build_company_valuation_context(company))


@router.post("/companies/{company_id}/valuation-models", response_model=ApiResponse[schemas.ValuationModelRead], status_code=status.HTTP_201_CREATED)
def create_valuation_model(company_id: int, model_in: schemas.ValuationModelCreate, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> Any:
    company = db.get(Company, company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")

    vmodel = ValuationModel(**model_in.model_dump(), user_id=current_user["id"])
    vmodel.company_id = company_id
    db.add(vmodel)
    db.commit()
    db.refresh(vmodel)
    return ApiResponse(data=vmodel)


@router.get("/companies/{company_id}/valuation-models", response_model=ApiResponse[list[schemas.ValuationModelRead]])
def list_valuation_models(company_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> Any:
    company = db.get(Company, company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")

    models = db.scalars(
        select(ValuationModel).where(ValuationModel.user_id == current_user["id"])
        .where(ValuationModel.company_id == company_id)
        .order_by(ValuationModel.created_at.desc())
    ).all()
    return ApiResponse(data=models)


@router.get(
    "/companies/{company_id}/valuation-model-summaries",
    response_model=ApiResponse[list[schemas.ValuationModelSummaryRead]],
)
def list_valuation_model_summaries(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> ApiResponse[list[schemas.ValuationModelSummaryRead]]:
    if db.get(Company, company_id) is None:
        raise HTTPException(status_code=404, detail="Company not found")
    models = db.scalars(
        select(ValuationModel)
        .options(selectinload(ValuationModel.assumption_sets).selectinload(DcfAssumptionSet.outputs))
        .where(
            ValuationModel.user_id == current_user["id"],
            ValuationModel.company_id == company_id,
        )
        .order_by(ValuationModel.created_at.desc())
    ).all()
    summaries: list[schemas.ValuationModelSummaryRead] = []
    for model in models:
        latest = max(model.assumption_sets, key=lambda item: item.created_at, default=None)
        output = schemas.DcfOutputRead.model_validate(latest.outputs, context={"assumption_set": latest}) if latest is not None and latest.outputs is not None else None
        if latest is None:
            readiness, detail = "setup_incomplete", "No saved assumption set"
        elif latest.is_stale:
            readiness, detail = "review_required", latest.stale_reason or "Assumptions marked stale"
        elif output is None:
            readiness, detail = "calculation_unavailable", "Latest assumptions have no stored output"
        elif any(
            isinstance(warning, dict) and warning.get("severity") in {"blocking", "critical"}
            for warning in (output.warnings_json or [])
        ):
            readiness, detail = "blocked", "Resolve diagnostic warnings before relying on output"
        else:
            readiness, detail = "calculated", "Latest assumptions have a stored deterministic output"
        summaries.append(schemas.ValuationModelSummaryRead(
            id=model.id,
            company_id=model.company_id,
            name=model.name,
            description=model.description,
            model_type=model.model_type,
            created_at=model.created_at,
            updated_at=model.updated_at,
            assumption_set_count=len(model.assumption_sets),
            latest_assumption_set_id=latest.id if latest else None,
            latest_scenario=latest.scenario if latest else None,
            latest_run_at=latest.created_at if latest else None,
            readiness=readiness,
            readiness_detail=detail,
            intrinsic_value_per_share=output.intrinsic_value_per_share if output and readiness == "calculated" else None,
            model_quality_score=output.model_quality_score if output else None,
            cash_flow_currency=latest.cash_flow_currency if latest else None,
        ))
    return ApiResponse(
        data=summaries,
        meta=schemas.ApiMeta(source="persisted_valuation_models", confidence="medium"),
    )


@router.get("/valuation-models/{model_id}", response_model=ApiResponse[schemas.ValuationModelRead])
def get_valuation_model(
    model_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> ApiResponse[ValuationModel]:
    return ApiResponse(data=get_owned_valuation_model(db, model_id, current_user["id"]))


@router.patch("/valuation-models/{model_id}", response_model=ApiResponse[schemas.ValuationModelRead])
def update_valuation_model(
    model_id: int,
    model_in: schemas.ValuationModelUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
) -> ApiResponse[ValuationModel]:
    model = get_owned_valuation_model(db, model_id, current_user["id"])
    changes = model_in.model_dump(exclude_unset=True)
    if "name" in changes and not (changes["name"] or "").strip():
        raise PublicApiError(
            status_code=422,
            code="VALUATION_MODEL_NAME_REQUIRED",
            message="Valuation model name cannot be blank.",
        )
    for field, value in changes.items():
        setattr(model, field, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(model)
    return ApiResponse(data=model)


@router.post("/valuation-models/{model_id}/assumptions/preview", response_model=ApiResponse[ValuationPreviewRead])
def preview_dcf_assumptions(model_id: int, payload: DcfAssumptionVersionWrite,
    db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    model = get_owned_valuation_model(db, model_id, current_user["id"])
    try:
        return ApiResponse(data=preview_assumption_version(db, model, payload))
    except AssumptionVersionConflict as exc:
        raise PublicApiError(status_code=409, code="VALUATION_VERSION_CONFLICT", message=str(exc)) from exc
    except (ValidationError, ValueError):
        raise PublicApiError(status_code=422, code="VALUATION_PREVIEW_INVALID",
            message="Review the proposed inputs, units and currencies. No model values were saved.") from None


@router.get("/valuation-models/{model_id}/input-review", response_model=ApiResponse[InputReview])
def get_model_input_review(model_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    model = get_owned_valuation_model(db, model_id, current_user["id"])
    try:
        return ApiResponse(data=input_review(db, model))
    except ValueError:
        raise PublicApiError(status_code=422, code="MODEL_REVIEW_UNAVAILABLE",
                             message="Review the saved version and reporting currency first.") from None


@router.get("/valuation-models/{model_id}/financial-impact", response_model=ApiResponse[FinancialImpactRead])
def get_financial_impact(model_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    return ApiResponse(data=financial_impact(db, get_owned_valuation_model(db, model_id, current_user["id"])))


@router.get("/valuation-models/{model_id}/version-receipts", response_model=ApiResponse[list[ValuationVersionReceiptRead]])
def list_version_receipts(model_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    return ApiResponse(data=version_receipts(db, get_owned_valuation_model(db, model_id, current_user["id"])))


@router.post("/valuation-models/{model_id}/assumptions", response_model=ApiResponse[schemas.DcfAssumptionSetRead], status_code=status.HTTP_201_CREATED)
def create_dcf_assumption_set(model_id: int, assumption_in: DcfAssumptionVersionWrite, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> Any:
    vmodel = get_owned_valuation_model(db, model_id, current_user["id"])

    try:
        aset = create_assumption_version(db, vmodel, assumption_in)
        db.commit()
    except AssumptionVersionConflict as exc:
        db.rollback()
        raise PublicApiError(status_code=409, code="VALUATION_VERSION_CONFLICT", message=str(exc)) from exc
    except ValidationError:
        db.rollback()
        raise PublicApiError(status_code=422, code="VALUATION_INPUTS_INVALID",
            message="Review the merged saved and submitted inputs: units, currencies and capital weights must remain valid.") from None
    except ValueError as exc:
        db.rollback()
        raise PublicApiError(
            status_code=422,
            code="VALUATION_CALCULATION_INVALID",
            message=str(exc),
        ) from exc
    except Exception:
        db.rollback()
        raise

    db.refresh(aset)

    return ApiResponse(
        data=aset,
        meta=schemas.ApiMeta(
            source="user_assumption_and_deterministic_calculation",
            confidence="medium",
            warnings=["Assumption values require source and methodology review before the calculated output is relied on."],
        ),
    )


@router.get("/valuation-models/{model_id}/assumptions", response_model=ApiResponse[list[schemas.DcfAssumptionSetRead]])
def list_dcf_assumption_sets(model_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> Sequence[DcfAssumptionSet]:
    get_owned_valuation_model(db, model_id, current_user["id"])

    asets = db.scalars(
        select(DcfAssumptionSet)
        .where(DcfAssumptionSet.valuation_model_id == model_id)
        .order_by(DcfAssumptionSet.created_at.desc(), DcfAssumptionSet.id.desc())
    ).all()
    return ApiResponse(
        data=asets,
        meta=schemas.ApiMeta(
            source="persisted_user_assumptions",
            confidence="medium",
            warnings=["Stored assumptions can become stale when company facts, market prices, or benchmark data change."],
        ),
    )


@router.delete("/valuation-models/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_valuation_model(model_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> None:
    vmodel = get_owned_valuation_model(db, model_id, current_user["id"])

    db.delete(vmodel)
    db.commit()


@router.get("/valuation-models/{model_id}/assumptions/{assumption_id}/forecast", response_model=ApiResponse[list[schemas.DcfProjectionYearRead]])
def get_dcf_forecast(model_id: int, assumption_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> Sequence[schemas.DcfProjectionYearRead]:
    aset = get_owned_assumption_set(db, model_id, assumption_id, current_user["id"])
    return ApiResponse(data=aset.projection_years)


@router.get("/valuation-models/{model_id}/assumptions/{assumption_id}/results", response_model=ApiResponse[schemas.DcfOutputRead])
def get_dcf_results(model_id: int, assumption_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> schemas.DcfOutputRead:
    aset = get_owned_assumption_set(db, model_id, assumption_id, current_user["id"])

    if not aset.outputs:
        raise HTTPException(status_code=404, detail="Results not found")

    return ApiResponse(data=schemas.DcfOutputRead.model_validate(aset.outputs, context={"assumption_set": aset}))


@router.get("/valuation-models/{model_id}/assumptions/{assumption_id}/sensitivity", response_model=ApiResponse[list[schemas.DcfSensitivityTableRead]])
def get_dcf_sensitivity(model_id: int, assumption_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> Sequence[schemas.DcfSensitivityTableRead]:
    aset = get_owned_assumption_set(db, model_id, assumption_id, current_user["id"])
    from app.services.valuation_context import saved_model_selection_warnings
    if saved_model_selection_warnings(aset):
        raise PublicApiError(status_code=422, code="VALUATION_MODEL_INAPPROPRIATE", message="Financial-sector FCFF sensitivity is unavailable. Review an equity-based model.")
    return ApiResponse(data=aset.sensitivity_tables)


@router.get("/valuation-models/{model_id}/assumptions/{assumption_id}/scenarios", response_model=ApiResponse[list[schemas.DcfScenarioOutput]])
def get_dcf_scenarios(model_id: int, assumption_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> Sequence[schemas.DcfScenarioOutput]:
    aset = get_owned_assumption_set(db, model_id, assumption_id, current_user["id"])
    if aset.is_stale:
        raise PublicApiError(status_code=422, code="SCENARIO_INPUTS_STALE", message="Review stale saved assumptions and save a new calculation before generating scenarios.")
    from pydantic import ValidationError
    try:
        schemas.DcfAssumptionSetWrite.model_validate(aset, from_attributes=True)
    except ValidationError:
        raise PublicApiError(status_code=422, code="SCENARIO_INPUTS_INVALID", message="Correct invalid saved assumptions before generating scenarios.") from None

    from app.services.scenario_engine import ScenarioEngine
    from app.services.valuation_context import company_calculation_context
    scenarios = ScenarioEngine.run_scenarios(aset, model_type=aset.valuation_model.model_type or "fcff_dcf",
        **company_calculation_context(aset.valuation_model.company))
    return ApiResponse(data=scenarios)


@router.post("/dcf/reverse", response_model=ApiResponse[schemas.ReverseDcfResponse])
def solve_reverse_dcf(request: schemas.ReverseDcfRequest, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> ApiResponse[schemas.ReverseDcfResponse]:
    aset = get_owned_assumption_set_by_id(db, request.assumption_set_id, current_user["id"])

    try:
        result = solve_saved_reverse_dcf(aset, request)
    except ValueError as exc:
        raise PublicApiError(status_code=422, code="REVERSE_DCF_INPUTS_INVALID", message=str(exc)) from exc
    return ApiResponse(data=result, meta=schemas.ApiMeta(source="saved_user_assumptions_and_reverse_calculation",
        confidence="unknown", warnings=["Comparison price and share overrides are User Assumptions, not live market facts. The calculation is non-writing and does not verify its economic plausibility."]))

@router.get("/industries/suggest", response_model=ApiResponse[list[dict[str, Any]]])
def suggest_industries(companyId: int, country: str | None = None, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    candidates = IndustryMappingService.suggest_damodaran_industries(db, companyId, country)
    return ApiResponse(data=candidates)

@router.get("/assumption-priors", response_model=ApiResponse[dict[str, Any]])
def get_assumption_priors(country: str, industry: str, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    priors = IndustryAssumptionService.get_assumption_priors(db, country, industry)
    return ApiResponse(data=priors)

@router.post("/valuation-models/{model_id}/assumptions/{assumption_id}/resolve-stale", response_model=ApiResponse[schemas.DcfAssumptionSetRead])
def resolve_stale_valuation(model_id: int, assumption_id: int, payload: StaleValuationReviewCreate,
    db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> schemas.DcfAssumptionSetRead:
    get_owned_assumption_set(db, model_id, assumption_id, current_user["id"])
    try:
        aset = acknowledge_stale_review(db, assumption_id, payload, current_user["id"])
    except ValueError as exc:
        db.rollback()
        raise PublicApiError(status_code=409, code="STALE_REVIEW_CONFLICT", message=str(exc)) from None
    db.commit()
    db.refresh(aset)
    return ApiResponse(data=aset)


@router.get("/valuation-models/{model_id}/assumptions/{assumption_id}/export", response_model=ApiResponse[SavedValuationExportRead])
def export_raw_saved_valuation(model_id: int, assumption_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    row = get_owned_assumption_set(db, model_id, assumption_id, current_user["id"])
    return ApiResponse(data=export_saved_valuation(row))

@router.get("/valuation-models/{model_id}/assumptions/{assumption_id}/change-logs", response_model=ApiResponse[list[schemas.ValuationAssumptionChangeLogRead]])
def list_change_logs(model_id: int, assumption_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> Sequence[schemas.ValuationAssumptionChangeLogRead]:
    aset = get_owned_assumption_set(db, model_id, assumption_id, current_user["id"])
    return ApiResponse(data=aset.change_logs)

@router.post("/valuation-models/{model_id}/assumptions/{assumption_id}/change-logs", response_model=ApiResponse[schemas.ValuationAssumptionChangeLogRead], status_code=status.HTTP_201_CREATED)
def create_change_log(model_id: int, assumption_id: int, payload: schemas.ValuationAssumptionChangeLogCreate, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)) -> schemas.ValuationAssumptionChangeLogRead:
    from app.models.dcf import ValuationAssumptionChangeLog
    aset = get_owned_assumption_set(db, model_id, assumption_id, current_user["id"])

    change_log_data = payload.model_dump()
    change_log_data["valuation_model_id"] = model_id
    change_log_data["assumption_set_id"] = assumption_id
    change_log = ValuationAssumptionChangeLog(**change_log_data)
    db.add(change_log)

    # Phase 13 logic: Mark the underlying assumption set as stale since an event altered assumptions
    if payload.event_id:
        aset.is_stale = True
        aset.stale_reason = f"Event triggered review of {payload.parameter_name}"
        aset.stale_event_id = payload.event_id

    db.commit()
    db.refresh(change_log)
    return ApiResponse(data=change_log)

@router.get("/valuation-models/{model_id}/assumptions/{assumption_id}/diagnostics", response_model=ApiResponse[list[schemas.DiagnosticWarning]])
def get_diagnostics(model_id: int, assumption_id: int, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    aset = get_owned_assumption_set(db, model_id, assumption_id, current_user["id"])

    if aset.outputs:
        result = schemas.DcfOutputRead.model_validate(aset.outputs, context={"assumption_set": aset})
        return ApiResponse(data=[schemas.DiagnosticWarning(**w) for w in result.warnings_json])
    return ApiResponse(data=[])

@router.post(
    "/companies/{company_id}/valuation-models/autofill",
    response_model=ApiResponse[dict[str, Any]],
)
def autofill_assumptions(company_id: int, payload: dict, db: Session = Depends(get_db), current_user: dict = Depends(get_current_user)):
    from app.services.assumption_autofill_engine import AssumptionAutofillEngine
    base_assumptions = payload.get("base_assumptions", {})
    try:
        draft = AssumptionAutofillEngine.draft_assumptions(db, company_id, base_assumptions)
        return ApiResponse(data=draft)
    except ValueError as exc:
        raise PublicApiError(
            status_code=404,
            code="VALUATION_AUTOFILL_INPUT_NOT_FOUND",
            message="Company or valuation autofill inputs were not found.",
        ) from exc


@router.get(
    "/companies/{company_id}/valuation-drafts/current",
    response_model=ApiResponse[schemas.ValuationSetupDraftRead | None],
)
def get_current_valuation_draft(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return ApiResponse(data=ValuationSetupDraftService.get_current(db, company_id, current_user["id"]))


@router.post(
    "/companies/{company_id}/valuation-drafts",
    response_model=ApiResponse[schemas.ValuationSetupDraftRead],
    status_code=status.HTTP_201_CREATED,
)
def create_or_reopen_valuation_draft(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    draft = ValuationSetupDraftService.create_or_reopen(db, company_id, current_user["id"])
    return ApiResponse(data=draft)


@router.get(
    "/valuation-drafts/{draft_id}",
    response_model=ApiResponse[schemas.ValuationSetupDraftRead],
)
def get_valuation_draft(
    draft_id: int,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    return ApiResponse(data=ValuationSetupDraftService.get_owned(db, draft_id, current_user["id"]))


@router.patch(
    "/valuation-drafts/{draft_id}",
    response_model=ApiResponse[schemas.ValuationSetupDraftRead],
)
def update_valuation_draft(
    draft_id: int,
    payload: schemas.ValuationSetupDraftUpdate,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    draft = ValuationSetupDraftService.get_owned(db, draft_id, current_user["id"])
    return ApiResponse(
        data=ValuationSetupDraftService.update(
            db,
            draft,
            payload.assumptions_patch,
            payload.reviewed_fields,
            payload.expected_updated_at,
        )
    )


@router.post(
    "/valuation-drafts/{draft_id}/refresh",
    response_model=ApiResponse[schemas.ValuationSetupDraftRead],
)
def refresh_valuation_draft(
    draft_id: int,
    payload: schemas.ValuationSetupDraftCommand,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    draft = ValuationSetupDraftService.get_owned(db, draft_id, current_user["id"])
    return ApiResponse(
        data=ValuationSetupDraftService.refresh(db, draft, payload.expected_updated_at)
    )


@router.post(
    "/valuation-drafts/{draft_id}/reset",
    response_model=ApiResponse[schemas.ValuationSetupDraftRead],
)
def reset_valuation_draft_fields(
    draft_id: int,
    payload: schemas.ValuationSetupDraftReset,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    draft = ValuationSetupDraftService.get_owned(db, draft_id, current_user["id"])
    return ApiResponse(
        data=ValuationSetupDraftService.reset_fields(
            db,
            draft,
            payload.fields,
            payload.expected_updated_at,
        )
    )


@router.post(
    "/valuation-drafts/{draft_id}/archive",
    response_model=ApiResponse[schemas.ValuationSetupDraftRead],
)
def archive_valuation_draft(
    draft_id: int,
    payload: schemas.ValuationSetupDraftCommand,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    draft = ValuationSetupDraftService.get_owned(db, draft_id, current_user["id"])
    return ApiResponse(
        data=ValuationSetupDraftService.archive(db, draft, payload.expected_updated_at)
    )


@router.post(
    "/valuation-drafts/{draft_id}/promote",
    response_model=ApiResponse[schemas.ValuationModelRead],
    status_code=status.HTTP_201_CREATED,
)
def promote_valuation_draft(
    draft_id: int,
    payload: FirstModelConfirm | schemas.ValuationSetupDraftPromote,
    response: Response,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user),
):
    draft = ValuationSetupDraftService.get_owned(db, draft_id, current_user["id"])
    if not isinstance(payload, FirstModelConfirm):
        ValuationSetupDraftService.require_first_preview(
            db, draft, payload.model_type, payload.expected_updated_at
        )
    result = confirm_first_model(db, draft, payload)
    if result["replayed"]:
        response.status_code = 200
    return ApiResponse(data=db.get(ValuationModel, result["model_id"]))


@router.put("/valuation-drafts/{draft_id}/source-proposal", response_model=ApiResponse[schemas.ValuationSetupDraftRead])
def choose_draft_sources(draft_id: int, payload: DraftSourceProposal, db: Session = Depends(get_db),
                         current_user: dict = Depends(get_current_user)):
    draft = ValuationSetupDraftService.get_owned(db, draft_id, current_user["id"])
    return ApiResponse(data=attach_sources(db, draft, payload))


@router.post("/valuation-drafts/{draft_id}/preview", response_model=ApiResponse[FirstModelPreviewRead])
def preview_first_valuation(draft_id: int, payload: FirstModelPreview, db: Session = Depends(get_db),
                            current_user: dict = Depends(get_current_user)):
    draft = ValuationSetupDraftService.get_owned(db, draft_id, current_user["id"])
    return ApiResponse(data=preview_first_model(db, draft, payload))


@router.post("/valuation-drafts/{draft_id}/confirm", response_model=ApiResponse[FirstModelSaved], status_code=201)
def confirm_first_valuation(draft_id: int, payload: FirstModelConfirm, response: Response, db: Session = Depends(get_db),
                            current_user: dict = Depends(get_current_user)):
    draft = ValuationSetupDraftService.get_owned(db, draft_id, current_user["id"])
    result = confirm_first_model(db, draft, payload)
    if result["replayed"]:
        response.status_code = 200
    return ApiResponse(data=result)
