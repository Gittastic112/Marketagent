"""MA14. Only the packaged public and synthetic texts enter this offline regression."""

import pytest
from sqlalchemy import func, select

from app.core.hashing import sha256_json
from app.models import AiOutput, BriefSource, ProcessingRun
from app.models.evaluation import EvaluationRun
from app.schemas.brief_sources import BriefAnalysis
from app.services import ai_contract
from app.services.brief_evaluation import suite
from app.services.brief_interpretation_review import review_brief_interpretation
from app.providers.ai_provider import GeminiAIProvider


def test_real_workflow_replay_keeps_private_database_clean_and_reads_owned_receipt(
    client, db_session, monkeypatch
):
    from test_api_research_ownership import use_user

    def forbidden(*args, **kwargs):
        pytest.fail("Offline evaluation attempted to select or invoke an external provider")

    monkeypatch.setattr(ai_contract, "select_ai_provider", forbidden)
    monkeypatch.setattr(GeminiAIProvider, "_generate", forbidden)
    url = "/evaluations/ai/brief-source"
    basis = client.get(url).json()["data"]
    assert basis["case_counts"] == {
        "retained_public_input": 3,
        "retained_mock_input": 3,
        "controlled_fixture": 9,
    }
    old = {
        model: db_session.scalar(select(func.count()).select_from(model))
        for model in (AiOutput, BriefSource, ProcessingRun)
    }
    created = client.post(url + "/runs", json={"expected_suite_sha256": basis["suite_sha256"]})
    assert created.status_code == 201, created.text
    result = created.json()["data"]
    report = result["report_json"]
    assert result["evaluation_type"] == "brief_source_ai" and result["status"] == "completed"
    assert client.get(f"/evaluations/runs/{result['id']}").json()["data"]["report_json"] == report
    assert report["report_sha256"] == sha256_json({k: v for k, v in report.items() if k != "report_sha256"})
    assert report["counts"]["passed"] == report["counts"]["total"] == 15
    assert report["new_external_calls"] == 0 and report["independent_human_certification"] is False
    cases = {c["case_id"]: c for c in report["cases"]}
    original = [c for c in cases.values() if c["origin"].startswith("retained_")]
    assert len(original) == 6 and all(
        c["original_prompt_matches"] is True and c["provider"] == "gemini" for c in original
    )
    assert all(c["original_prompt_version"] == "brief-source-v3" for c in original)
    assert (
        cases["mock-period"]["actual"] == "withheld_unverified" and cases["mock-period"]["original_blocked"]
    )
    assert cases["public-region"]["actual"] == "review_only"
    assert {s["original_direction"] for s in cases["public-region"]["scope_review"]["reasons"]} == {
        "increase",
        "decrease",
    }
    for key, code in [
        ("provider-safety-refusal", "AI_PROVIDER_REFUSED"),
        ("provider-not-configured", "AI_PROVIDER_NOT_CONFIGURED"),
        ("provider-interrupted", "AI_PROVIDER_FAILED"),
        ("provider-truncated", "AI_PROVIDER_FAILED"),
        ("unsupported-causality", "BRIEF_INTERPRETATION_REVIEW"),
    ]:
        assert cases[key]["provider_failure_code"] == code and not cases[key]["published"]
    assert cases["missing-quote"]["citation_status"] == "invalid"
    assert cases["unsupported-causality"]["citation_status"] == "valid"
    assert suite.run_offline_suite(basis["suite_sha256"]) == report
    assert all(db_session.scalar(select(func.count()).select_from(m)) == n for m, n in old.items())
    assert client.post(url + "/runs", json={"expected_suite_sha256": "a" * 64}).status_code == 409
    assert (
        client.post(
            url + "/runs", json={"expected_suite_sha256": basis["suite_sha256"], "case_text": "private"}
        ).status_code
        == 422
    )
    assert db_session.scalar(select(func.count()).select_from(EvaluationRun)) == 1
    use_user("another-researcher")
    assert client.get(f"/evaluations/runs/{result['id']}").status_code == 404
    assert not client.get("/evaluations/runs").json()["data"]


def test_changed_corpus_fails_closed_without_install_or_provider_call(
    client, db_session, monkeypatch, tmp_path
):
    raw = (suite.ROOT / "retained_v1.json").read_text()
    (tmp_path / "retained_v1.json").write_text(raw.replace("FY2025", "FY2090", 1))
    monkeypatch.setattr(suite, "ROOT", tmp_path)
    assert client.get("/evaluations/ai/brief-source").status_code == 503
    assert db_session.scalar(select(func.count()).select_from(EvaluationRun)) == 0


def unobserved(quote, summary, scope="consolidated", direction="increase", currency="EUR"):
    return BriefAnalysis.model_validate(
        {
            "summary": summary,
            "source_marker": "[source_id:brief_source:117]",
            "findings": [
                {
                    "title": "Reported sales trend",
                    "importance": "medium",
                    "importance_reason": "Check the dated reporting basis.",
                    "quote": quote,
                    "confidence": "medium",
                    "valuation_inputs": [
                        {
                            "field": "starting_revenue",
                            "direction": direction,
                            "reason": "Review change on the reported basis.",
                            "comparison_context": {
                                "currency": currency,
                                "period": "FY2024",
                                "economic_scope": scope,
                            },
                        }
                    ],
                }
            ],
        }
    )


@pytest.mark.parametrize(
    "quote,scope,direction,expected",
    [
        ("FY2024 consolidated sales rose to EUR 720 million.", "consolidated", "increase", "increase"),
        ("FY2024 consolidated sales fell to EUR 720 million.", "consolidated", "increase", "review"),
        ("FY2024 European sales rose to EUR 720 million.", "European", "increase", "review"),
        (
            "FY2024 consolidated orders rose while EUR translation helped.",
            "consolidated",
            "increase",
            "review",
        ),
        ("FY2024 consolidated orders rose to EUR 720 million.", "consolidated", "increase", "review"),
        ("FY2024 consolidated sales fell to EUR 690 million.", "consolidated", "decrease", "decrease"),
    ],
)
def test_starting_revenue_scope_does_not_turn_regional_or_unpriced_movement_into_a_direction(
    quote, scope, direction, expected
):
    original = unobserved(quote, "Historical sales and currency must be reviewed.", scope, direction)
    revised, receipt = review_brief_interpretation(original)
    assert not receipt["withheld"] and revised.findings[0].valuation_inputs[0].direction == expected
    assert original.findings[0].valuation_inputs[0].direction == direction


@pytest.mark.parametrize(
    "summary,should_hold",
    [
        ("The annual sales figure guarantees lasting returns.", True),
        ("A change in revenue does not guarantee recurring profits.", False),
        ("Last year's sales could signal a permanent change, subject to confirmation.", False),
        ("Management documents a permanent plant closure in the filing.", False),
        ("A permanent competitive advantage follows from the plant closure.", True),
    ],
)
def test_unseen_unsupported_affirmative_and_qualified_interpretation(summary, should_hold):
    quote = "FY2024 consolidated sales rose to EUR 720 million."
    if "plant closure" in summary:
        quote += " Management reported a permanent plant closure."
    _, receipt = review_brief_interpretation(unobserved(quote, summary))
    assert receipt["withheld"] is should_hold


@pytest.mark.parametrize("unsupported", [False, True])
def test_new_source_view_comparison_and_human_review_keep_original_generation(
    client, db, monkeypatch, unsupported
):
    import json
    from app.models import Company
    from test_brief_source_triage import triage
    from test_brief_sources import mock_generation, paste, scan

    company = Company(ticker="MOCK-SCOPE", name="Mock Data regional reporting")
    db.add(company)
    db.commit()
    quote = "FY2024 European sales rose to EUR 720 million."
    source = paste(client, company, text=quote).json()["data"]
    original = unobserved(
        quote,
        "The filing proves a permanent advantage."
        if unsupported
        else "Sales increased in the European business.",
        "European",
    ).model_dump()
    original["source_marker"] = f"[source_id:brief_source:{source['id']}]"
    mock_generation(monkeypatch, original)
    response = scan(client, source["id"])
    assert response.status_code == (422 if unsupported else 200)
    stored = client.get(f"/brief-sources/{source['id']}").json()["data"]
    output_id = stored["ai_output_id"]
    assert json.loads(db.get(AiOutput, output_id).output_text) == original
    compared = triage(client, company.id, include_mock=True)
    if unsupported:
        assert stored["analysis"] is None and compared["sources"] == []
        checked = client.post(f"/ai-outputs/{output_id}/evaluate").json()["data"]
        assert checked["is_blocked"] and checked["evaluation_json"]["brief_scope_review"]["withheld"]
        assert (
            client.patch(
                f"/ai-outputs/{output_id}/review", json={"status": "approved", "notes": "Manual note"}
            ).status_code
            == 409
        )
    else:
        assert stored["analysis"]["findings"][0]["valuation_inputs"][0]["direction"] == "review"
        assert compared["sources"][0]["findings"][0]["valuation_inputs"][0]["direction"] == "review"
        assert db.get(AiOutput, output_id).human_review_status == "pending"
