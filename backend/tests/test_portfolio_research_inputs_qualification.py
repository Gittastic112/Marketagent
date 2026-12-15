"""Mock Data. All accounts, trades, prices and FX here are disposable test fixtures."""

from datetime import UTC, date, datetime, time

import pytest

from app.models import Company, FxRateObservation, MarketPrice


DAYS = [date(2026, 6, n) for n in (1, 2, 3)]
TEST_SOURCE = "Synthetic Test Exchange"


def post(client, path, **payload):
    response = client.post(path, json=payload)
    assert response.is_success, response.text
    return response.json()["data"]


def account(client):
    return post(client, "/portfolios", name="Qualification Sample", base_currency="USD",
                description="Mock Data: isolated research input controls.")["id"]


def issuer(db, ticker="TESTA", currency="USD"):
    company = Company(ticker=ticker, name=f"Mock Data {ticker}", currency=currency,
                      primary_exchange="XNAS" if currency == "USD" else "XNSE",
                      market="US" if currency == "USD" else "IN")
    db.add(company)
    db.commit()
    return company


def trade(client, port, day, kind, qty, *, price=0, fees=0, company=None, currency="USD"):
    return post(client, "/portfolio-transactions", portfolio_id=port, transaction_date=day.isoformat(),
                ticker=company.ticker if company else "CASH", company_id=company.id if company else None,
                transaction_type=kind, quantity=qty, price=price, fees=fees, currency=currency,
                notes="Mock Data: synthetic cash and membership controls.")["id"]


def close(db, company, day, price, provider=TEST_SOURCE, symbol=None):
    # Emulate reviewed-source metadata in an isolated DB. A literal Mock Data provider must be held.
    row = MarketPrice(company_id=company.id, ticker=company.ticker, currency=company.currency,
                      price=price, as_of_date=day, price_type="close", provider_name=provider,
                      provider_symbol=symbol or company.ticker, source_url="https://example.invalid/fixture",
                      source_timestamp=datetime.combine(day, time(20), UTC))
    db.add(row)
    db.commit()
    return row.id


def capture(client, pid):
    results = []
    for day in DAYS:
        response = client.post(f"/portfolios/{pid}/snapshots/capture", params={"as_of_date": day})
        assert response.is_success, response.text
        results.append(response.json()["data"])
    return results


def inputs(client, pid, cutoff=None):
    response = client.get(f"/portfolios/{pid}/research-inputs", params={
        "start_date": DAYS[0].isoformat(), "end_date": DAYS[-1].isoformat(),
        "known_at": (cutoff or datetime.now(UTC)).isoformat(),
    })
    assert response.is_success, response.text
    return response.json()["data"]


def test_fee_dividend_tax_and_external_cash_transfers_count_once(client, db):
    port, company = account(client), issuer(db)
    trade(client, port, DAYS[0], "deposit", 100)
    trade(client, port, DAYS[0], "buy", 5, price=10, company=company)
    for day in DAYS:
        close(db, company, day, 10)
    deposit = trade(client, port, DAYS[1], "deposit", 50, fees=1)
    trade(client, port, DAYS[1], "dividend", 6, fees=1, company=company)
    trade(client, port, DAYS[1], "fee", 2)
    trade(client, port, DAYS[1], "tax", 1)
    withdrawal = trade(client, port, DAYS[2], "withdrawal", 30, fees=1)

    saved = capture(client, port)
    assert [r["total_cash"] for r in saved] == [50, 101, 70]
    assert [r["total_portfolio_value"] for r in saved] == [100, 151, 120]
    perf = client.get(f"/portfolios/{port}/performance", params={"start_date": DAYS[0], "end_date": DAYS[-1]})
    twr = perf.json()["data"]["time_weighted_return"]
    assert twr["return_decimal"] == pytest.approx(1.01 * (150 / 151) - 1)
    assert twr["source_transaction_ids"] == [deposit, withdrawal]
    first, second = inputs(client, port)["intervals"]
    assert [float(i["net_external_flow"]) for i in (first, second)] == [50, -30]
    assert [float(i["fees_base"]) for i in (first, second)] == [4, 1]
    assert [float(i["dividends_base"]) for i in (first, second)] == [6, 0]
    assert [float(i["taxes_base"]) for i in (first, second)] == [1, 0]
    # Recorded flows have no intraday timing. An available approximation must match the EOD convention.
    for item, expected in ((first, 0.01), (second, 150 / 151 - 1)):
        if item["portfolio_return"] is not None:
            assert item["portfolio_return"] == pytest.approx(expected)
        else:
            assert item["exclusions"]


def test_sale_and_replacement_preserve_opening_membership_without_survivorship(client, db):
    port = account(client)
    old, new = issuer(db, "TESTOLD"), issuer(db, "TESTNEW")
    trade(client, port, DAYS[0], "deposit", 100)
    trade(client, port, DAYS[0], "buy", 5, company=old, price=10)
    sale = trade(client, port, DAYS[1], "sell", 5, company=old, price=12, fees=1)
    buy = trade(client, port, DAYS[1], "buy", 10, company=new, price=8, fees=1)
    for company, dates, prices in [(old, DAYS[:2], [10, 12]), (new, DAYS[1:], [8, 9])]:
        for day, price in zip(dates, prices):
            close(db, company, day, price)
    # Old holding has no final quote after its actual exit. Never infer a sale from a missing quote.
    saved = capture(client, port)
    assert [r["total_portfolio_value"] for r in saved] == [100, 108, 118]
    report = inputs(client, port)
    first, second = report["intervals"]
    assert {a["ticker"] for a in first["opening_assets"] if a["company_id"]} == {old.ticker}
    assert {a["ticker"] for a in second["opening_assets"] if a["company_id"]} == {new.ticker}
    assert set(first["source_transaction_ids"]) >= {sale, buy}
    assert not report["dataset"]  # A changing membership cannot form a single rectangular asset matrix.
    assert first["portfolio_return"] == pytest.approx(0.08)
    assert second["portfolio_return"] == pytest.approx(118 / 108 - 1)


def test_no_terminal_quote_or_in_kind_transfer_is_invented(client, db):
    port, company = account(client), issuer(db)
    trade(client, port, DAYS[0], "deposit", 100)
    trade(client, port, DAYS[0], "buy", 5, company=company, price=10)
    for day in DAYS[:2]:
        close(db, company, day, 10)
    close(db, company, DAYS[-1], 1, provider="Mock Data")
    transfer = client.post("/portfolio-transactions", json={
        "portfolio_id": port, "transaction_type": "transfer_in", "ticker": company.ticker,
        "company_id": company.id, "quantity": 1, "currency": "USD", "transaction_date": DAYS[1].isoformat(),
    })
    assert transfer.status_code == 422
    capture(client, port)
    report = inputs(client, port)
    final = report["intervals"][-1]
    assert final["asset_returns"] is None and report["dataset"] is None
    assert final["exclusions"] and final["portfolio_return"] is None
    assert all(row["provider"] != "Mock Data" for row in report["price_sources"])


def test_foreign_stock_and_cash_need_each_boundary_fx(client, db):
    port, company = account(client), issuer(db, "TESTIN", "INR")
    trade(client, port, DAYS[0], "deposit", 1000, currency="INR")
    trade(client, port, DAYS[0], "buy", 5, company=company, price=100, currency="INR")
    for day, price in zip(DAYS, [100, 110, 120]):
        close(db, company, day, price)
    for day, rate in zip(DAYS[:2], ["0.01", "0.012"]):
        db.add(FxRateObservation(base_currency="INR", quote_currency="USD", rate=rate,
               provider_name="Synthetic Test FX", as_of_date=day, source_url="https://example.invalid/fx",
               source_timestamp=datetime.combine(day, time(12), UTC)))
    db.commit()
    capture(client, port)
    report = inputs(client, port)
    first, final = report["intervals"]
    assert {row["date"] for row in report["fx_sources"]} == {day.isoformat() for day in DAYS[:2]}
    assert sorted(first["asset_returns"].values()) == pytest.approx([0.2, 0.32])
    assert first["portfolio_return"] == pytest.approx(0.26)
    assert report["dataset"] is None and final["asset_returns"] is None
    assert final["portfolio_return"] is None and final["exclusions"]


@pytest.mark.parametrize("mismatch", ["provider", "symbol", "none"])
def test_benchmark_must_match_selected_provider_symbol_and_dates(client, db, mismatch):
    port, company, index = account(client), issuer(db, "TESTA"), issuer(db, "TESTIX")
    trade(client, port, DAYS[0], "deposit", 100)
    trade(client, port, DAYS[0], "buy", 1, company=company, price=50)
    post(client, "/portfolio-benchmarks", portfolio_id=port, benchmark_company_id=index.id,
         ticker=index.ticker, currency="USD", provider_name=TEST_SOURCE,
         provider_symbol="TESTIX.S", effective_from=DAYS[0].isoformat(), notes="Mock Data")
    for day, price in zip(DAYS, (100, 110, 99)):
        close(db, company, day, 50)
        close(db, index, day, price,
              provider="Other Synthetic Exchange" if mismatch == "provider" and day == DAYS[-1] else TEST_SOURCE,
              symbol="TESTIX.X" if mismatch == "symbol" and day == DAYS[-1] else "TESTIX.S")
    capture(client, port)
    result = inputs(client, port)
    if mismatch == "none":
        assert [r["return_decimal"] for r in result["benchmark_returns"]] == pytest.approx([0.1, -0.1])
        assert {r["provider"] for r in result["price_sources"] if r["ticker"] == index.ticker} == {TEST_SOURCE}
    else:
        assert result["benchmark_returns"] is None
        assert result["intervals"][-1]["benchmark_return"] is None
    assert result["report_returns"] is not None


def test_unfunded_opening_book_is_held_even_when_all_quotes_exist(client, db):
    port, company = account(client), issuer(db)
    trade(client, port, DAYS[0], "buy", 2, company=company, price=100)
    for day in DAYS:
        close(db, company, day, 120)
    saved = capture(client, port)
    assert all(s["calculation_status"] == "partial" for s in saved)
    result = inputs(client, port)
    assert result["dataset"] is None and result["report_returns"] is None
    assert "NEGATIVE_CASH_OR_MISSING_OPENING_FUNDING" in result["exclusions"]


def test_offsetting_transfers_still_disclose_unknown_intraday_timing(client, db):
    port, company = account(client), issuer(db)
    trade(client, port, DAYS[0], "deposit", 100)
    trade(client, port, DAYS[0], "buy", 5, company=company, price=10)
    deposit = trade(client, port, DAYS[1], "deposit", 10)
    withdrawal = trade(client, port, DAYS[1], "withdrawal", 10)
    for day in DAYS:
        close(db, company, day, 10)
    capture(client, port)
    first = inputs(client, port)["intervals"][0]
    assert float(first["net_external_flow"]) == 0
    assert set(first["source_transaction_ids"]) >= {deposit, withdrawal}
    assert first["portfolio_return"] == 0
    assert "EXTERNAL_FLOWS_ASSUMED_AT_INTERVAL_END" in first["exclusions"]


def test_repeat_keeps_original_capture_time_and_cutoff_for_performance(client, db):
    port, company = account(client), issuer(db)
    trade(client, port, DAYS[0], "deposit", 100)
    trade(client, port, DAYS[0], "buy", 5, company=company, price=10)
    for day in DAYS:
        close(db, company, day, 10)
    saved = capture(client, port)
    previous_cutoff = datetime.now(UTC)
    assert inputs(client, port, previous_cutoff)["report_returns"] is not None
    repeated = client.post(f"/portfolios/{port}/snapshots/capture", params={"as_of_date": DAYS[-1]})
    repeated.raise_for_status()
    refreshed = repeated.json()["data"]
    assert refreshed["id"] == saved[-1]["id"]
    assert refreshed["payload_json"] == saved[-1]["payload_json"]
    assert inputs(client, port, previous_cutoff)["report_returns"] is not None
    # A cutoff immediately before the final capture must still exclude it.
    from datetime import timedelta
    before = datetime.fromisoformat(refreshed["payload_json"]["captured_at"]) - timedelta(microseconds=1)
    result = inputs(client, port, before)
    assert result["dataset"] is not None
    assert result["report_returns"] is None
    assert result["intervals"][0]["portfolio_return"] == 0
    assert result["intervals"][1]["portfolio_return"] is None
    assert inputs(client, port)["report_returns"] is not None
