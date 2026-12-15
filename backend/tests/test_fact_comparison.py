"""Mock Data comparisons with explicit context. Never presume unreported precision."""
from types import SimpleNamespace

import pytest

from app.services.fact_comparison import compare, fact, relationships


def row(number=1, metric="net_income", value=80, unit="USD million", **updates):
    loc = dict(namespace="us-gaap", concept=metric, accession="original", form="10-K",
        start="2024-01-01", end="2024-12-31", basis="US GAAP", consolidation="consolidated",
        dimensions={}, decimals=0, fact_value=value)
    loc.update(updates)
    return SimpleNamespace(company_id=10, id=number, unit=unit, value=value, period_type="annual",
        fiscal_year=2024, source_locator_json=loc, metric_code=metric, raw_document_id=number,
        review_status="needs_review", extraction_warnings=None)


@pytest.mark.parametrize("fields,reason", [
    ({"unit":"EUR million"}, "currency"), ({"unit":"USD", "value":80000000}, "scale"),
    ({"value":-80}, "value"), ({"decimals":2}, "decimals"), ({"dimensions":{"segment":"a"}}, "dimensions"),
    ({"start":"2023-12-27"}, "start"), ({"start":None}, "start"), ({"end":"2024-12-30"}, "end"),
    ({"namespace":None}, "namespace"), ({"consolidation":None}, "consolidation"),
    ({"basis":"IFRS"}, "basis"), ({"concept":"Other"}, "concept"),
])
def test_reported_amount_alone_is_never_enough(fields, reason):
    proposal = compare(fact(row()), fact(row(2, **fields)))
    assert proposal["status"] != "repeated"
    assert reason in proposal["differences"]


def test_new_filing_links_without_approval_and_abstains_on_missing_context():
    first = fact(row())
    assert first["normalized"] == "80000000"
    assert compare(first, fact(row(2, accession="next")))["status"] == "repeated"
    assert compare(first, fact(row(2, accession="original")))["status"] == "duplicate"
    assert compare(first, fact(row(2, accession="next", form="10-K/A")))["status"] == "amendment"
    for fields in ({"decimals":None}, {"dimensions":None}, {"consolidation":None},
                   {"start":None,"instant":None}, {"restated":True}, {"segment":"west"}):
        assert compare(fact(row(**fields)), fact(row(2, accession="next", **fields)))["status"] == "unresolved"


def test_relationships_keep_precision_duplicates_sign_and_absence_separate():
    contributors = [row(),row(2,"pre_tax_income",100),row(3,"tax_expense",20)]
    def check(rows):
        return next(c for c in relationships(rows) if c["code"] == "profit_after_tax")
    assert check(contributors)["status"] == "balanced"
    assert check(contributors[:-1])["missing"] == ["tax_expense"]
    duplicate = check([*contributors, row(4,"tax_expense",20)])
    assert duplicate["status"] == "duplicate" and duplicate["residual"] is None
    assert check([row(value=81), *contributors[1:]])["status"] == "rounded"
    failed = check([row(value=85), *contributors[1:]])
    assert failed["residual"] == "5000000" and failed["tolerance"] == "1500000"
    assert failed["status"] == "conflict"
    assert check([row(value=120),contributors[1],row(3,"tax_expense",-20)])["status"] == "balanced"
    assert check([row(decimals=None), *contributors[1:]])["status"] == "unresolved"
