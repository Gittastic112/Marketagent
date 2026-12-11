"""Edition-specific reads of the owner's previously generated valuation memos."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.hashing import sha256_text
from app.models.ai import AiOutput
from app.models.dcf import DcfAssumptionSet, ValuationModel
from app.schemas.valuation_ai import ValuationMemoEdition, ValuationMemoHistory
from app.services.valuation_ai_basis import explanation_evidence, utc


def memo_query(model: ValuationModel, scenario: str):
    return (
        select(AiOutput)
        .join(DcfAssumptionSet, DcfAssumptionSet.id == AiOutput.reference_id)
        .where(
            DcfAssumptionSet.valuation_model_id == model.id,
            DcfAssumptionSet.scenario == scenario,
            AiOutput.user_id == model.user_id,
            AiOutput.reference_type == "dcf_assumption_set",
            AiOutput.prompt_version.like("%memo-writer%"),
            AiOutput.execution_status == "success",
        )
    )


def memo_editions(db: Session, model: ValuationModel, scenario: str, before_id: int | None, limit: int):
    query = memo_query(model, scenario).with_only_columns(
        AiOutput.id, AiOutput.reference_id, AiOutput.created_at, AiOutput.is_mock, maintain_column_froms=True
    )
    if before_id is not None:
        query = query.where(AiOutput.id < before_id)
    rows = db.execute(query.order_by(AiOutput.id.desc()).limit(limit + 1)).all()
    editions = [
        ValuationMemoEdition(
            ai_output_id=row.id,
            assumption_set_id=row.reference_id,
            generated_at=utc(row.created_at),
            is_mock=row.is_mock,
        )
        for row in rows[:limit]
    ]
    return ValuationMemoHistory(
        editions=editions, next_before_id=editions[-1].ai_output_id if len(rows) > limit else None
    )


def read_memo_artifact(db: Session, output: AiOutput, row: DcfAssumptionSet):
    evidence = explanation_evidence(db, output, row)
    if (evidence.get("valuation_model_id"), evidence.get("assumption_set_id"), evidence.get("scenario")) != (
        row.valuation_model_id,
        row.id,
        row.scenario,
    ):
        raise ValueError("This memo's saved identity does not match its valuation record.")
    metadata = output.evaluation_json if isinstance(output.evaluation_json, dict) else {}
    execution = metadata.get("execution", {})
    expected = execution.get("memo_text_sha256") if isinstance(execution, dict) else None
    if expected is not None and expected != sha256_text(output.output_text):
        raise ValueError("This memo's text differs from its generation receipt.")
    evidence.update(
        memo_text_sha256=expected,
        citation_validation_status=output.citation_validation_status,
        failed_source_ids=sorted(
            {
                item["source_id"]
                for item in output.citations_json or []
                if isinstance(item, dict)
                and isinstance(item.get("source_id"), str)
                and item["source_id"]
                and item.get("status") == "invalid"
            }
        ),
    )
    return {
        "memo_markdown": output.output_text,
        "ai_output_id": output.id,
        "created_at": output.created_at,
        "provider_name": output.provider_name,
        "is_mock": output.is_mock,
        "confidence_label": output.confidence_label,
        "evidence": evidence,
    }
