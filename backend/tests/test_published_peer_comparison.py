from copy import deepcopy
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from app.models import MarketPrice
from app.services import published_peer_comparison as peers
from test_saved_relative_inputs import seed, record_research_date


def saved(db, day="2026-12-07"):
    company, model, version = seed(db)
    company.name, company.ticker, company.local_symbol = "Alphabet Inc.", "GOOGL", "GOOGL"
    company.market, company.primary_exchange, company.currency = "US", "XNAS", "USD"
    company.updated_at = datetime(2026, 12, 7, 21, tzinfo=UTC)
    version.cash_flow_currency = "USD"
    version.created_at = datetime(2026, 12, 8, 2, tzinfo=UTC)
    db.commit()
    if day:
        record_research_date(db, model, version, day)
    return company, model, version


def compare(client, model, version):
    return client.get(
        f"/api/valuation/relative/saved-models/{model.id}/published-peers",
        params={"assumption_set_id": version.id},
    )


def test_original_close_and_class_specific_diluted_eps_reconcile(client, db):
    _, model, version = saved(db)
    result = compare(client, model, version).json()["data"]
    assert result["status"] == "available" and result["eligible_count"] == result["required_count"] == 3
    assert result["period_start"] == "2025-01-01" and result["period_end"] == "2025-12-31"
    assert result["target"]["multiple"] == pytest.approx(float(Decimal("287.75") / Decimal("10.82")))
    rows = {r["symbol"]: r for r in result["peers"]}
    for symbol, close, eps in [
        ("META", "650.60", "23.49"),
        ("AMZN", "255.26", "7.17"),
        ("NFLX", "58.98", "2.53"),
    ]:
        assert rows[symbol]["multiple"] == pytest.approx(float(Decimal(close) / Decimal(eps)))
    assert result["median_pe"] == rows["META"]["multiple"]
    assert rows["AAPL"]["multiple"] is None and "Fiscal dates" in rows["AAPL"]["reasons"][0]
    assert len(result["source_sha256"]) == 64


@pytest.mark.parametrize("day", [None, "2026-12-06", "2026-11-12", "2027-01-20"])
def test_missing_date_or_unsupported_session_holds_no_close_carried_forward(client, db, day):
    _, model, version = saved(db, day)
    result = compare(client, model, version).json()["data"]
    assert result["status"] == "held" and result["median_pe"] is None
    assert (result["target"] or {}).get("closes", []) == []


@pytest.mark.parametrize(
    "override",
    [
        {"currency": "EUR"},
        {"unit": "USD/ADR"},
        {"period_start": "2025-10-01"},
        {"definition": "adjusted_eps"},
        {"scope": "parent"},
        {"share_class": "Class B"},
        {"accounting_basis": "IFRS"},
        {"published_on": "2026-12-08"},
    ],
)
def test_peer_basis_mismatch_holds_only_affected_peer_and_median(client, db, monkeypatch, override):
    _, model, version = saved(db)
    catalog = deepcopy(peers.reference_catalog())
    next(f for f in catalog["earnings"] if f["symbol"] == "META").update(override)
    monkeypatch.setattr(peers, "reference_catalog", lambda: catalog)
    result = compare(client, model, version).json()["data"]
    assert result["status"] == "held" and result["eligible_count"] == 2 and result["median_pe"] is None
    assert result["target"]["multiple"] is not None
    assert next(r for r in result["peers"] if r["symbol"] == "META")["reasons"]


def test_conflicting_filing_or_persisted_close_cannot_be_overridden(client, db, monkeypatch):
    company, model, version = saved(db)
    day = datetime(2026, 12, 7, 21, tzinfo=UTC)
    # Mock Data: simulate a separately sourced, eligible identity-matched price in this disposable DB.
    obs = MarketPrice(
        company_id=company.id,
        ticker="GOOGL",
        price=299,
        currency="USD",
        as_of_date=day.date(),
        provider_name="Test Exchange",
        provider_symbol="GOOGL",
        source_url="https://example.invalid/quote",
        price_type="close",
        source_timestamp=day,
        observed_at=day,
        created_at=day,
        updated_at=day,
    )
    db.add(obs)
    db.commit()
    result = compare(client, model, version).json()["data"]
    assert result["target"]["multiple"] is None and len(result["target"]["closes"]) == 2
    assert result["median_pe"] is None
    obs.observed_at = datetime(2026, 12, 9, tzinfo=UTC)
    db.commit()
    catalog = deepcopy(peers.reference_catalog())
    other = dict(next(r for r in catalog["earnings"] if r["symbol"] == "META"), value="23.50")
    catalog["earnings"].append(other)
    monkeypatch.setattr(peers, "reference_catalog", lambda: catalog)
    result = compare(client, model, version).json()["data"]
    assert result["target"]["multiple"] is not None and result["eligible_count"] == 2
    assert result["median_pe"] is None


@pytest.mark.parametrize(("hour", "eligible"), [(21, True), (20, False)])
def test_imported_price_on_uncatalogued_session_uses_exact_close(client, db, hour, eligible):
    company, model, version = saved(db, "2026-11-12")
    stamp = datetime(2026, 11, 12, hour, tzinfo=UTC)
    # Mock Data: isolated inputs test the real price-table lookup outside the published examples.
    price = MarketPrice(
        company_id=company.id,
        ticker="GOOGL",
        price=200,
        currency="USD",
        as_of_date=stamp.date(),
        provider_name="Test Exchange",
        provider_symbol="GOOGL",
        source_url="https://example.invalid/close",
        price_type="close",
        source_timestamp=stamp,
        observed_at=stamp,
        created_at=stamp,
        updated_at=stamp,
    )
    db.add(price)
    db.commit()
    result = compare(client, model, version).json()["data"]
    assert result["median_pe"] is None
    if eligible:
        assert result["target"]["multiple"] == pytest.approx(float(Decimal("200") / Decimal("10.82")))
        assert result["target"]["closes"][0]["id"] == price.id
    else:
        assert result["target"]["multiple"] is None


@pytest.mark.parametrize(("day", "meta"), [("2026-12-03", "627.51"), ("2026-12-04", "625.70")])
def test_published_prior_session_uses_its_own_prices(client, db, day, meta):
    _, model, version = saved(db, day)
    result = compare(client, model, version).json()["data"]
    assert result["status"] == "available"
    assert result["median_pe"] == pytest.approx(float(Decimal(meta) / Decimal("23.49")))
    assert all(q["date"] == day for row in [result["target"], *result["peers"]] for q in row["closes"])


def test_version_identity_and_owner_isolation(client, db):
    company, model, version = saved(db)
    company.cik = "0000000999"
    db.commit()
    assert compare(client, model, version).json()["data"]["target"] is None
    assert (
        client.get(
            "/api/valuation/relative/saved-models/999/published-peers",
            params={"assumption_set_id": version.id},
        ).status_code
        == 404
    )
    model.user_id = "another-owner"
    db.commit()
    assert compare(client, model, version).status_code == 404
