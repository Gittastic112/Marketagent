from datetime import date
from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user
from app.api.routers.data_adapters import router
from app.providers.identity.history import resolve_identity_history
from app.providers.market_data.reviewed_events import market_evidence


def evidence(known, *, mic="XNAS", ticker="NVDA", start="2024-06-01", end="2024-06-30"):
    return market_evidence(mic, ticker, date.fromisoformat(start), date.fromisoformat(end), date.fromisoformat(known))


def test_nvidia_disclosed_terms_and_separate_source_dates():
    assert evidence("2024-05-21").actions == []
    split, dividend = evidence("2024-05-22").actions
    assert (split.old_shares, split.new_shares, split.status) == (1, 10, "announced")
    assert (str(split.record_date), str(split.distribution_date), str(split.split_trading_date)) == (
        "2024-06-06", "2024-06-07", "2024-06-10")
    assert split.effective_date is None
    assert (str(dividend.record_date), str(dividend.payment_date), dividend.ex_date) == ("2024-06-11", "2024-06-28", None)
    confirmed, dividend = evidence("2024-06-10").actions
    assert (str(confirmed.effective_date), confirmed.status, dividend.ex_date) == ("2024-06-07", "issuer_confirmed", None)
    assert str(evidence("2024-06-11").actions[1].ex_date) == "2024-06-11"
    assert dividend.cash_amount == Decimal("0.10") * split.prior_price_multiplier == Decimal("0.01")
    # UBS's SEC supplement independently gives the June 7 closing level and adjusted equivalent.
    assert Decimal("1208.88") * split.prior_price_multiplier == Decimal("120.888")
    assert evidence("2024-06-30", start="2024-06-28", end="2024-06-28").actions == [evidence("2024-06-30").actions[1]]


def test_infosys_ordinary_share_evidence_never_crosses_into_ads():
    def infy(known, mic="XNSE"):
        return evidence(known, mic=mic, ticker="INFY", start="2025-10-27", end="2025-10-27").actions
    assert not infy("2025-10-15")
    [notice] = infy("2025-10-16")
    assert (notice.currency, notice.cash_amount, notice.status) == ("INR", Decimal(23), "announced")
    assert (notice.ex_date, str(notice.record_date), str(notice.payment_date)) == (None, "2025-10-27", "2025-11-07")
    assert infy("2026-01-14")[0].status == "issuer_confirmed"
    assert infy("2026-11-16")[0].ex_date is None
    assert str(infy("2026-11-17")[0].ex_date) == "2025-10-27"
    assert not infy("2026-12-07", "XNYS")
    for mic, symbol, row in (("XNSE", "INFY", notice), ("XNAS", "NVDA", evidence("2024-06-30").actions[0])):
        date_checked = date(2026, 12, 7)
        [listing] = resolve_identity_history(identifier=symbol, effective_on=date_checked, known_on=date_checked, mic=mic).candidates
        assert (row.issuer_id, row.security_id, row.listing_id) == (listing.issuer_id, listing.security_id, listing.listing_id)


def test_postmortem_applies_to_tape_c_only_at_public_cutoff():
    query = dict(start="2013-08-22", end="2013-08-22")
    assert evidence("2013-08-22", **query).coverage == "no_reviewed_events"
    [outage] = evidence("2013-08-23", **query).interruptions
    assert [value.strftime("%H:%M%z") for value in (outage.quote_feed_loss_at, outage.all_symbols_halted_by,
                                                    outage.general_resumption_at)] == ["12:03-0400", "12:23-0400", "15:25-0400"]
    assert "AAME" in outage.exception_note
    assert not evidence("2013-08-23", mic="XNYS", **query).interruptions


def test_market_evidence_requires_signin_and_validates_window():
    app = FastAPI()
    app.include_router(router)
    params = dict(mic="xnas", ticker="nvda", start_date="2024-06-01", end_date="2024-06-30", known_on="2024-06-30")
    endpoint = "/api/data-adapters/market-evidence"
    with TestClient(app) as client:
        assert client.get(endpoint, params=params).status_code == 401
        app.dependency_overrides[get_current_user] = lambda: {"id": "test-owner"}
        hit = client.get(endpoint, params=params)
        assert hit.status_code == 200 and hit.json()["data"]["actions"][0]["ticker"] == "NVDA"
        assert not hit.json()["meta"]["is_mock"]
        assert client.get(endpoint, params={**params, "end_date": "2024-05-30"}).status_code == 422
        empty = client.get(endpoint, params={**params, "ticker": "OTHER"})
        assert empty.json()["meta"]["status"] == "empty"
