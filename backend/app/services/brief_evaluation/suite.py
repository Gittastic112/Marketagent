"""Execute the real source-scan path against allowlisted archived outputs in a disposable SQLite database."""

import inspect
import json
from hashlib import sha256
from collections import Counter
from datetime import UTC, date, datetime
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.core.hashing import sha256_json, sha256_text
from app.db.base import Base
from app.models import AiOutput, BriefSource, Company, User
from app.models.evaluation import EvaluationRun
from app.providers.ai_provider import _response_text
from app.providers.base import AIProviderResult
from app.providers.mock_provider import MockAIProvider
from app.schemas.brief_sources import BriefAnalysis
from app.services import ai_citations, brief_sources, brief_interpretation_review
from app.services.ai_consent import disclosure_version
from app.services.ai_contract import AIExecutionError, AIProviderNotConfigured, execute_ai_generation


VERSION = "brief-source-offline-v1"
OFFLINE_USER = "offline-evaluation"
ROOT = Path(__file__).parent
LIMITATIONS = [
    "Six retained Gemini responses and controlled Mock Data cases are a selected regression set. The counts do not estimate general model accuracy.",
    "The original labels came from a delegated agent review and controlled reference cases. They do not constitute independent human certification.",
    "Replay exercises the local source workflow against preserved replies. It makes no provider requests and cannot measure a current model's generation quality.",
    "A completed run can contain disagreements. Passing a citation check or matching one expected disposition does not establish that every financial claim is sound.",
]
ARCHIVED_INPUT_SHA256 = "79f6bc2bedb0c150dbf989432aaa1d81137670001fedd83457e3ffc3f5b48d2b"
CONTROL_INPUT_SHA256 = "e070032a441d9c0a6576ed08c8989d3f78fb8d00500a1cec4ffcb8007862accc"


class InvalidEvaluationCorpus(ValueError):
    pass


class EvaluationVersionChanged(ValueError):
    pass


def _load_corpus(filename, checksum):
    content = (ROOT / filename).read_bytes()
    if sha256(content).hexdigest() != checksum:
        raise InvalidEvaluationCorpus("Packaged evaluation corpus differs from its pinned revision.")
    return json.loads(content)


def _suite():
    retained = _load_corpus("retained_v1.json", ARCHIVED_INPUT_SHA256)
    controls = _load_corpus("controlled_v1.json", CONTROL_INPUT_SHA256)
    for case in retained["cases"]:
        if (
            sha256_text(case["source_text"]) != case["input_sha256"]
            or sha256_text(case["output_text"]) != case["output_sha256"]
        ):
            raise InvalidEvaluationCorpus("Packaged source or provider text differs from its retained hash.")
    cases = retained["cases"] + controls["cases"]
    workflow = sha256_json(
        {
            "schema": BriefAnalysis.model_json_schema(),
            "sources": [
                inspect.getsource(function)
                for function in (
                    brief_sources.analyze_source,
                    brief_sources._response_schema,
                    execute_ai_generation,
                    ai_citations.validate_ai_citations,
                    ai_citations._validate_document_citation,
                    ai_citations.evaluate_ai_output,
                    brief_interpretation_review,
                    _response_text,
                    _OfflineResponse,
                    _run_case,
                    _disposition,
                    run_offline_suite,
                )
            ],
        }
    )
    suite_hash = sha256_json(
        {"suite_version": VERSION, "retained": retained, "controlled": controls, "workflow_sha256": workflow}
    )
    return {
        "suite_version": VERSION,
        "prompt_version": brief_sources.PROMPT_VERSION,
        "suite_sha256": suite_hash,
        "workflow_sha256": workflow,
        "case_counts": dict(Counter(c["origin"] for c in cases)),
        "label_receipt": retained["label_receipt"],
        "label_receipt_sha256": retained["label_receipt_sha256"],
        "limitations": LIMITATIONS,
    }, cases


def suite_basis():
    return _suite()[0]


class _OfflineResponse(MockAIProvider):
    """Explicitly local transport. The SQL audit therefore labels every new replay attempt Mock Data."""

    def __init__(self, case):
        self.case = case

    def generate_structured_response(self, prompt, schema):
        if self.case.get("simulated_error") == "timeout":
            raise TimeoutError("Simulated provider interruption")
        text = (
            _response_text(self.case["provider_envelope"])
            if "provider_envelope" in self.case
            else self.case["output_text"]
        )
        return AIProviderResult("offline-replay", text, "Offline corpus replay.", "not_evaluated")


def _disposition(source, error):
    if error is not None:
        if isinstance(error, AIExecutionError):
            return {
                "AI_PROVIDER_NOT_CONFIGURED": "provider_unavailable",
                "AI_PROVIDER_REFUSED": "provider_refused",
                "AI_PROVIDER_FAILED": "provider_failed",
            }[error.code]
        if error.status_code != 422:
            raise error
        return "withheld_unverified"
    if source.analysis_status != "complete" or not source.analysis_json:
        raise RuntimeError("Offline evaluation did not reach a terminal source state.")
    directions = {
        step["direction"]
        for finding in source.analysis_json["findings"]
        for step in finding["valuation_inputs"]
    }
    return "directional_hypothesis" if directions - {"review"} else "review_only"


def _run_case(db, case, companies):
    company_data = case["company"]
    if company_data["ticker"] not in companies:
        company = Company(**company_data)
        db.add(company)
        db.flush()
        companies[company.ticker] = company.id
    source_hash = sha256_text(case["source_text"])
    source = BriefSource(
        id=case["source_id"],
        company_id=companies[company_data["ticker"]],
        user_id=OFFLINE_USER,
        title=case["case_id"],
        source_kind="text",
        as_of_date=date.fromisoformat(case["source_date"]),
        identity_hash=sha256_text(case["case_id"]),
        source_sha256=source_hash,
        content_text=case["source_text"],
        extraction_json={},
    )
    db.add(source)
    db.commit()

    def provider():
        if case.get("simulated_error") == "unavailable":
            raise AIProviderNotConfigured()
        return _OfflineResponse(case)

    error = None
    try:
        brief_sources.analyze_source(
            db, OFFLINE_USER, source.id, disclosure_version(), provider_factory=provider
        )
    except (HTTPException, AIExecutionError) as exc:
        error = exc
    db.refresh(source)
    actual = _disposition(source, error)
    attempt = db.scalars(
        select(AiOutput).where(
            AiOutput.reference_type == "brief_source",
            AiOutput.reference_id == source.id,
            AiOutput.user_id == OFFLINE_USER,
        )
    ).one()
    citations = [
        {"start": c.get("start_char"), "end": c.get("end_char"), "status": c.get("status")}
        for c in attempt.citations_json or []
    ]
    # Return source evidence from this public/synthetic corpus only, including the originally rejected cases.
    return {
        "case_id": case["case_id"],
        "origin": case["origin"],
        "category": case["category"],
        "expected": case["expected"],
        "actual": actual,
        "passed": actual == case["expected"],
        "explanation": case["explanation"],
        "review_label": case.get("review_label"),
        "source_excerpt": case["source_text"][:260],
        "source_date": case["source_date"],
        "source_url": case.get("source_url"),
        "input_sha256": source_hash,
        "original_source_sha256": case.get("original_source_sha256"),
        "output_sha256": sha256_text(case["output_text"]) if "output_text" in case else None,
        "transport_fixture_sha256": sha256_json(case["provider_envelope"])
        if "provider_envelope" in case
        else None,
        "generation_input_sha256": case.get("generation_input_sha256"),
        "replay_input_sha256": attempt.input_hash,
        "original_prompt_matches": case["generation_input_sha256"] == attempt.input_hash
        if "generation_input_sha256" in case
        else None,
        "original_generated_at": case.get("generated_at"),
        "provider": case.get("provider"),
        "model": case.get("model"),
        "original_prompt_version": case.get("prompt_version"),
        "original_blocked": case.get("original_blocked"),
        "citation_status": attempt.citation_validation_status,
        "citations": citations,
        "published_summary": source.analysis_json["summary"] if source.analysis_json else None,
        "scope_review": (attempt.evaluation_json or {}).get("brief_scope_review"),
        "valuation_suggestions": [
            {
                "field": step["field"],
                "direction": step["direction"],
                "comparison_context": step.get("comparison_context", {}),
            }
            for finding in (source.analysis_json or {}).get("findings", [])
            for step in finding["valuation_inputs"]
        ],
        "provider_failure_code": attempt.failure_code,
        "published": source.analysis_json is not None,
    }


def run_offline_suite(expected_suite_sha256: str):
    basis, cases = _suite()
    if expected_suite_sha256 != basis["suite_sha256"]:
        raise EvaluationVersionChanged(
            "The packaged evaluation suite changed. Reload its version before running."
        )
    engine = create_engine("sqlite:///:memory:")
    try:
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.add(User(id=OFFLINE_USER, email="offline@example.invalid"))
            db.commit()
            companies = {}
            rows = [_run_case(db, case, companies) for case in cases]
    finally:
        engine.dispose()

    def counts(items):
        passed = sum(item["passed"] for item in items)
        return {"total": len(items), "passed": passed, "failed": len(items) - passed}

    by_origin = {
        origin: counts([row for row in rows if row["origin"] == origin]) for origin in basis["case_counts"]
    }
    report = {
        **basis,
        "is_mock": False,
        "contains_mock_cases": True,
        "basis": "mixed_retained_and_controlled",
        "counts": {**counts(rows), "by_origin": by_origin},
        "cases": rows,
        "new_external_calls": 0,
        "independent_human_certification": False,
    }
    return {**report, "report_sha256": sha256_json(report)}


def save_offline_suite(db, user_id, expected_suite_sha256):
    started = datetime.now(UTC)
    report = run_offline_suite(expected_suite_sha256)
    run = EvaluationRun(
        user_id=user_id,
        run_name=f"Offline brief-source evaluation {VERSION}",
        evaluation_type="brief_source_ai",
        status="completed",
        created_at=started,
        completed_at=datetime.now(UTC),
        report_json=report,
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run
