from datetime import date
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

from app.models import Portfolio, PortfolioSnapshot


spec = spec_from_file_location("example_reconciliation", Path(__file__).resolve().parents[1] /
                               "scripts/check_example_portfolio_reconciliation.py")
checker = module_from_spec(spec)
spec.loader.exec_module(checker)


@pytest.mark.parametrize("name,description,owner,expected", [
    ("Private sample", "Mock Data: hypothetical $45,800 portfolio", "owner", "outside this labeled"),
    (checker.SAMPLE_NAME, "My own book", "owner", "outside this labeled"),
    (checker.SAMPLE_NAME, "Mock Data: hypothetical $45,800 portfolio", "other", "outside this labeled"),
    (checker.SAMPLE_NAME, "Mock Data: hypothetical $45,800 portfolio", "owner", "Activity differs"),
])
def test_checker_limits_evidence_to_exact_owned_example(db, name, description, owner, expected):
    portfolio = Portfolio(name=name, description=description, user_id="owner", base_currency="USD")
    db.add(portfolio)
    db.flush()
    with pytest.raises(ValueError, match=expected):
        checker.sample_ledger(db, portfolio.id, owner)


def test_checker_flags_unavailable_or_wrong_values():
    checks = checker.Checks()
    checks.compare("snapshot rounding", 45800.000183, 45800.00018252)
    checks.compare("missing value", None, 42.)
    checks.compare("missing historical gap", 0., None)
    checks.compare("multiple wrong source IDs", [3, 4], [1, 2])
    assert [row["check"] for row in checks.failures] == ["missing value", "missing historical gap", "multiple wrong source IDs"]


def test_twr_source_check_includes_only_eligible_snapshots_in_date_order(db):
    portfolio = Portfolio(name="Mock Data", base_currency="USD")
    other = Portfolio(name="Other Mock Data", base_currency="USD")
    db.add_all([portfolio, other])
    db.flush()

    def snapshot(day, value=100, status="complete", portfolio_id=portfolio.id):
        return PortfolioSnapshot(portfolio_id=portfolio_id, snapshot_date=date(2026, 12, day),
                                 total_portfolio_value=value, calculation_status=status)

    last, first, middle = snapshot(10), snapshot(4), snapshot(7)
    db.add_all([last, first, middle, snapshot(3), snapshot(9, status="partial"),
                snapshot(8, value=None), snapshot(11), snapshot(7, portfolio_id=other.id)])
    db.flush()

    assert checker.twr_snapshot_ids(db, portfolio.id, first.snapshot_date, last.snapshot_date) == [
        first.id, middle.id, last.id,
    ]
