"""Reconcile the labeled USD example against its ledger and price records. Read-only PostgreSQL."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from math import isclose, sqrt
from statistics import covariance, stdev

from sqlalchemy import select, text

from app.api.routers import portfolios as routes
from app.db.session import SessionLocal
from app.models import DcfAssumptionSet, DcfOutput, MarketPrice, Portfolio, PortfolioBenchmarkConfig, PortfolioSnapshot, PortfolioTransaction, ValuationModel
from app.models.market_price import DAILY_PRICE_TYPES
from app.providers.calendars.exchange_calendar import get_exchange_schedule
from app.schemas.data_adapters import CalendarScheduleRequest

SAMPLE_NAME = "Technology Portfolio | Sample"
TICKERS = {"AAPL", "NVDA", "META", "GOOGL"}
FIRST = date(2026, 11, 6)
SECOND = date(2026, 11, 9)
MICRO = Decimal("0.000001")


class Checks:
    def __init__(self):
        self.count = 0
        self.failures = []

    def compare(self, label, actual, expected):
        self.count += 1
        if isinstance(expected, (float, Decimal)) and actual is not None:
            equal = isclose(float(actual), float(expected), rel_tol=1e-10, abs_tol=1.1e-6)
        else:
            equal = actual == expected
        if not equal:
            self.failures.append({"check": label, "actual": actual, "expected": expected})


def sample_ledger(db, portfolio_id, owner):
    portfolio = db.scalar(select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.user_id == owner))
    if (portfolio is None or portfolio.name != SAMPLE_NAME or portfolio.base_currency != "USD"
            or not (portfolio.description or "").startswith("Mock Data: hypothetical $45,800 portfolio")):
        raise ValueError("The requested owned portfolio is outside this labeled USD example.")
    rows = list(db.scalars(select(PortfolioTransaction).where(PortfolioTransaction.portfolio_id == portfolio_id)
                           .order_by(PortfolioTransaction.transaction_date, PortfolioTransaction.id)))
    deposits = [row for row in rows if row.transaction_type == "deposit"]
    buys = [row for row in rows if row.transaction_type == "buy"]
    if (len(deposits) != 1 or len(buys) != 4 or len(rows) != 5 or {r.ticker for r in buys} != TICKERS
            or any(r.currency != "USD" or r.transaction_date != FIRST or r.fees for r in rows)
            or deposits[0].quantity != 45800):
        raise ValueError("Activity differs from the supported four-buy, single-deposit USD example.")
    cash = Decimal(0)
    for row in rows:
        delta = row.quantity if row.transaction_type == "deposit" else -row.quantity * row.price
        cash = (cash + delta).quantize(MICRO, rounding=ROUND_HALF_UP)
    return rows, buys, deposits[0], cash


def price_ref(price):
    return {"id": price.id, "effective_date": price.as_of_date, "observed_at": price.observed_at,
            "source_timestamp": price.source_timestamp, "amount": price.price, "currency": price.currency,
            "provider": price.provider_name, "symbol": price.provider_symbol,
            "price_type": price.price_type, "adjustment": price.adjustment_state, "claim_type": price.claim_type}


def check_book(check, label, holdings, balances, market_value, nav, buys, cash, prices, *, replayed=True):
    by_ticker = {holding["ticker"]: holding for holding in holdings}
    check.compare(label + " holding identities", sorted(by_ticker), sorted(TICKERS))
    values = {}
    for trade in buys:
        row = by_ticker[trade.ticker]
        price = prices[trade.ticker]
        position = trade.quantity * price.price
        expected = {"quantity": trade.quantity, "market_price": price.price, "market_price_id": price.id,
                    "market_price_provider": price.provider_name, "market_price_as_of": price.as_of_date,
                    "currency": "USD", "company_id": trade.company_id, "market_value_base": position,
                    "total_cost_base": trade.price * trade.quantity, "market_fx_rate_to_base": Decimal(1),
                    "market_fx_observation_id": None}
        for key, value in expected.items():
            actual = row[key]
            if key == "market_price_as_of" and isinstance(actual, str):
                actual = date.fromisoformat(actual)
            check.compare(f"{label} {trade.ticker} {key}", actual, value)
        if replayed:
            check.compare(f"{label} {trade.ticker} source transaction", row["source_transaction_ids"], [trade.id])
        values[trade.ticker] = position
    total = sum(values.values())
    for ticker, value in values.items():
        check.compare(f"{label} {ticker} weight", by_ticker[ticker]["weight_percent"], value / total * 100)
    check.compare(label + " cash currencies", [row["currency"] for row in balances], ["USD"])
    for field, expected in {"value_base": cash, "amount": cash, "fx_rate_to_base": Decimal(1),
                            "fx_observation_id": None}.items():
        check.compare(f"{label} cash {field}", balances[0][field], expected)
    check.compare(label + " market value", market_value, total)
    check.compare(label + " NAV", nav, total + cash)
    return {"market_value_usd": total, "nav_usd": total + cash, "cash_usd": cash,
            "holding_value_usd": values, "price_ids": {ticker: price.id for ticker, price in sorted(prices.items())}}


def check_risk(check, label, day, result, buys, history, overview):
    series = {}
    references = {}
    point_values = {}
    intervals_over_week = set()
    by_ticker = {row["ticker"]: row for row in result["holdings"]}
    # Build an independent set of consecutive NASDAQ sessions from the pinned source calendar.
    lookback = day - timedelta(days=365)
    schedule = get_exchange_schedule(CalendarScheduleRequest(exchange="XNAS", start_date=lookback, end_date=day))
    sessions = [session.date for session in schedule.sessions]
    daily_intervals = set(zip(sessions, sessions[1:]))
    for trade in buys:
        points = [q for q in history[trade.ticker] if q.as_of_date <= day]
        current = points[-1]
        latest_daily = {q.as_of_date: q for q in points
                        if q.as_of_date >= day - timedelta(days=365) and q.price_type in DAILY_PRICE_TYPES}
        daily = list(latest_daily.values())
        history_bases = sorted({q.adjustment_state for q in daily})
        row = by_ticker[trade.ticker]
        point_values[trade.ticker] = trade.quantity * current.price
        check.compare(f"{label} {trade.ticker} risk market value", row["current_market_value_base"],
                      point_values[trade.ticker])
        check.compare(f"{label} {trade.ticker} risk price date", row["latest_market_price_as_of"], current.as_of_date)
        check.compare(f"{label} {trade.ticker} gap coverage", row["expected_return_decimal"], None)
        check.compare(f"{label} {trade.ticker} FX receipts", row["source_fx_observation_ids"], [])
        check.compare(f"{label} {trade.ticker} risk source IDs", sorted(row["source_market_price_ids"]),
                      sorted({q.id for q in daily} | {current.id}))
        if daily:
            check.compare(f"{label} {trade.ticker} historical price return", row["historical_return_decimal"],
                          float(daily[-1].price / daily[0].price - 1) if len(history_bases) == 1 else None)
        changes = {}
        excluded = []
        for left, right in zip(daily, daily[1:]):
            interval = (left.as_of_date, right.as_of_date)
            if (interval[1] - interval[0]).days > 7:
                intervals_over_week.add(interval)
            if interval not in daily_intervals or left.adjustment_state != right.adjustment_state:
                excluded.append({"start": interval[0], "end": interval[1],
                    "consecutive_trading_sessions": interval in daily_intervals,
                    "compatible_adjustment": left.adjustment_state == right.adjustment_state})
                continue
            changes[interval] = float(right.price / left.price - 1)
        check.compare(f"{label} {trade.ticker} eligible daily returns", row["observation_count"], len(changes))
        series[trade.ticker] = changes
        references[trade.ticker] = {"weight_price_id": current.id, "weight_price_date": current.as_of_date,
            "weight_price_observed_at": current.observed_at, "history_observations": row["observation_count"],
            "aligned_returns": row["aligned_observation_count"], "historical_price_return": row["historical_return_decimal"],
            "price_adjustment_bases": history_bases, "price_history_start": daily[0].as_of_date if daily else None,
            "excluded_intervals": excluded,
            "price_history_end": daily[-1].as_of_date if daily else None,
            "historical_price_input_sha256": hashlib.sha256(json.dumps([
                [q.id, q.as_of_date.isoformat(), str(q.price), q.currency, q.adjustment_state, q.provider_name]
                for q in daily], separators=(",", ":")).encode()).hexdigest(),
            "price_rows_first_observed_after_cutoff_date": sum(q.observed_at.date() > day for q in daily),
            "gap_output_id": row["source_dcf_output_id"], "gap_status": overview[trade.ticker]["valuation_status"]}
    eligible = {ticker: returns for ticker, returns in series.items() if len(returns) >= 20}
    common = sorted(set.intersection(*(set(returns) for returns in eligible.values()))) if eligible else []
    annualized = None
    if len(common) >= 20:
        total = sum(point_values[ticker] for ticker in eligible)
        weights = {ticker: float(point_values[ticker] / total) for ticker in eligible}
        portfolio_returns = [sum(weights[ticker] * changes[interval] for ticker, changes in eligible.items())
                             for interval in common]
        annualized = stdev(portfolio_returns) * sqrt(252)
        for ticker, changes in eligible.items():
            marginal = covariance([changes[interval] for interval in common], portfolio_returns) * 252 / annualized
            check.compare(f"{label} {ticker} marginal risk", by_ticker[ticker]["marginal_volatility"], marginal)
            check.compare(f"{label} {ticker} component risk", by_ticker[ticker]["component_risk"], weights[ticker] * marginal)
    check.compare(label + " fixed-position annualized volatility", result["portfolio_volatility_annualized"], annualized)
    check.compare(label + " portfolio gap", result["portfolio_expected_return_decimal"], None)
    check.compare(label + " gap coverage percent", result["expected_return_coverage_percent"], 0.)
    return {"market_inputs": references, "risk_status": result["risk_calculation_status"],
            "annualized_volatility": result["portfolio_volatility_annualized"], "independent_annualized_volatility": annualized,
            "aligned_intervals": len(common), "intervals_longer_than_seven_calendar_days": sorted(intervals_over_week),
            "valuation_gap_coverage_percent": result["expected_return_coverage_percent"],
            "source_dcf_output_ids": result["source_dcf_output_ids"]}


def twr_snapshot_ids(db, portfolio_id, start, end):
    return list(db.scalars(select(PortfolioSnapshot.id).where(
        PortfolioSnapshot.portfolio_id == portfolio_id,
        PortfolioSnapshot.snapshot_date.between(start, end),
        PortfolioSnapshot.calculation_status == "complete",
        PortfolioSnapshot.total_portfolio_value.is_not(None),
    ).order_by(PortfolioSnapshot.snapshot_date, PortfolioSnapshot.id)))


def check_period(check, p, owner, db, start, end, snapshots, books, deposit):
    performance = routes.get_portfolio_performance(p, start, end, db, owner).data
    twr, mwr = performance["time_weighted_return"], performance["money_weighted_return"]
    attribution = routes.get_portfolio_period_attribution(p, start, end, db, owner).data
    benchmark = routes.get_portfolio_opportunity_cost(p, start, end, db, owner).data
    label = f"{start}/{end}"
    check.compare(label + " TWR sources", twr.source_snapshot_ids, twr_snapshot_ids(db, p, start, end))
    check.compare(label + " benchmark status", benchmark["calculation_status"], "not_configured")
    check.compare(label + " benchmark opportunity cost", benchmark["opportunity_cost"], None)
    check.compare(label + " benchmark prices", benchmark["source_market_price_ids"], [])
    if start in snapshots and end in snapshots:
        left, right = snapshots[start], snapshots[end]
        # The single deposit predates this period's performance. There are no interior flows.
        check.compare(label + " TWR", twr.return_decimal, right.total_portfolio_value / left.total_portfolio_value - 1)
        annual = (float(right.total_portfolio_value / deposit.quantity) ** (365.25 / (end - deposit.transaction_date).days)) - 1
        check.compare(label + " MWR annualization", mwr.return_decimal, annual)
        check.compare(label + " MWR flow", mwr.source_transaction_ids, [deposit.id])
        check.compare(label + " MWR snapshot", mwr.source_snapshot_ids, [right.id])
        check.compare(label + " attribution snapshots", attribution["source_snapshot_ids"], [left.id, right.id])
        price_change = books[end]["market_value_usd"] - books[start]["market_value_usd"]
        for field in ("total_change", "price_movement"):
            check.compare(label + " " + field, attribution[field], price_change)
        for field in ("fx_impact", "position_change", "cash_change", "external_cash_flow", "internal_cash_change", "unexplained_change"):
            check.compare(label + " " + field, attribution[field], 0.)
        contributions = {r["ticker"]: r["total_contribution"] for r in attribution["holdings"]}
        for ticker in sorted(TICKERS):
            check.compare(label + " attribution " + ticker, contributions[ticker],
                          books[end]["holding_value_usd"][ticker] - books[start]["holding_value_usd"][ticker])
    else:
        check.compare(label + " missing-boundary TWR", twr.return_decimal, None)
        if end not in snapshots:
            check.compare(label + " missing-terminal MWR", mwr.return_decimal, None)
        check.compare(label + " missing-boundary attribution", attribution["total_change"], None)
        contributions = {}
    return {"start": start, "end": end, "snapshot_ids": attribution["source_snapshot_ids"],
            "twr_snapshot_ids": twr.source_snapshot_ids,
            "twr": twr.return_decimal, "annualized_mwr": mwr.return_decimal, "mwr_transaction_ids": mwr.source_transaction_ids,
            "attribution_usd": attribution["total_change"], "price_movement_usd": attribution["price_movement"],
            "residual_usd": attribution["unexplained_change"], "contributions_usd": contributions,
            "benchmark_status": benchmark["calculation_status"], "opportunity_cost": benchmark["opportunity_cost"]}


def reconcile(db, portfolio_id, user_id, market_date, as_of_date):
    if not SECOND < market_date < as_of_date:
        raise ValueError("Supply a later trading-date and review-date pair after the November reference snapshots.")
    check = Checks()
    owner = {"id": user_id}
    rows, buys, deposit, cash = sample_ledger(db, portfolio_id, user_id)
    cost = sum(r.quantity * r.price for r in buys)
    active_benchmark = db.scalar(select(PortfolioBenchmarkConfig.id).where(
        PortfolioBenchmarkConfig.portfolio_id == portfolio_id, PortfolioBenchmarkConfig.active.is_(True)))
    if active_benchmark:
        raise ValueError("The example now has an active benchmark. Its reference requires a separate comparison.")
    symbols = {r.company_id: r.ticker for r in buys}
    output_refs = list(db.execute(select(ValuationModel.company_id, ValuationModel.id, DcfAssumptionSet.id,
            DcfAssumptionSet.created_at, DcfOutput.id, DcfOutput.created_at, DcfOutput.model_quality_score,
            DcfOutput.warnings_json).select_from(ValuationModel).join(DcfAssumptionSet).join(DcfOutput)
            .where(ValuationModel.user_id == user_id, ValuationModel.company_id.in_(list(symbols)),
                   DcfAssumptionSet.scenario == "Base").order_by(DcfAssumptionSet.id, DcfOutput.id)))
    public_output_refs = {}
    history = defaultdict(list)
    prices_by_id = {}
    for price in db.scalars(select(MarketPrice).where(MarketPrice.company_id.in_(list(symbols)),
                MarketPrice.as_of_date <= as_of_date).order_by(MarketPrice.as_of_date, MarketPrice.id)):
        if price.currency != "USD" or price.ticker != symbols[price.company_id]:
            raise ValueError("A source falls outside the single-currency, issuer-matched reference.")
        history[price.ticker].append(price)
        prices_by_id[price.id] = price
    snapshots = {s.snapshot_date: s for s in db.scalars(select(PortfolioSnapshot).where(
        PortfolioSnapshot.portfolio_id == portfolio_id,
        PortfolioSnapshot.snapshot_date.in_([FIRST, SECOND, market_date, as_of_date]))).all()}
    if FIRST not in snapshots or SECOND not in snapshots:
        raise ValueError("The November reference snapshots are unavailable.")
    source_ids = set()
    snapshot_books = {}
    for day, snap in sorted(snapshots.items()):
        payload = snap.payload_json
        prices = {h["ticker"]: prices_by_id[h["market_price_id"]] for h in payload["holdings"]}
        check.compare(f"{day} snapshot completeness", snap.calculation_status, "complete")
        check.compare(f"{day} snapshot stored cost basis", snap.total_cost_basis, cost)
        check.compare(f"{day} snapshot stored cash", snap.total_cash, cash)
        check.compare(f"{day} snapshot ledger sources", sorted(payload["replay_basis"]["source_transaction_ids"]),
                      sorted(r.id for r in rows))
        for ticker, price in prices.items():
            check.compare(f"{day} snapshot price {ticker} eligible at capture",
                          price.as_of_date <= day and price.observed_at <= snap.created_at, True)
        source_ids.update(price.id for price in prices.values())
        book = check_book(check, f"snapshot {snap.id}", payload["holdings"], payload["cash_balances"],
                          snap.total_market_value, snap.total_portfolio_value, buys, cash, prices)
        snapshot_books[day] = {**book, "snapshot_id": snap.id, "captured_at": snap.created_at,
                               "stored_nav_usd": snap.total_portfolio_value, "stored_cost_basis_usd": snap.total_cost_basis}
    dated = {}
    dates = [FIRST, SECOND, market_date, as_of_date]
    for day in dates:
        label = str(day)
        val = routes.get_portfolio_valuation(portfolio_id, day, db, owner).data
        overview = {r["ticker"]: r for r in val["holdings"]}
        prices = {ticker: [q for q in history[ticker] if q.as_of_date <= day and q.price_type in DAILY_PRICE_TYPES][-1]
                  for ticker in sorted(TICKERS)}
        source_ids.update(p.id for p in prices.values())
        check.compare(label + " valued ledger IDs", sorted(val["replay_basis"]["source_transaction_ids"]), sorted(r.id for r in rows))
        check.compare(label + " ledger completeness", val["replay_basis"]["status"], "complete")
        check.compare(label + " cost basis", val["total_cost_basis"], cost)
        check.compare(label + " cash", val["total_cash_value"], cash)
        for r in overview.values():
            check.compare(f"{label} {r['ticker']} stale daily close", r["is_stale_price"],
                          (day - prices[r["ticker"]].as_of_date).days > 5)
            matches = [ref for ref in output_refs if ref[0] == r["company_id"] and
                       ref[3].date() <= day and ref[5].date() <= day]
            selected = matches[-1] if matches else None
            check.compare(label + " " + r["ticker"] + " owned Base output",
                          r["dcf_output_id"], selected[4] if selected else None)
            if selected:
                has_warnings = bool(selected[7])
                check.compare(label + " " + r["ticker"] + " model diagnostics present", has_warnings, True)
                public_output_refs[str(selected[4])] = {"ticker": r["ticker"], "model_id": selected[1],
                    "assumption_set_id": selected[2], "output_stored_at": selected[5],
                    "model_quality_score": selected[6], "warning_count": len(selected[7] or [])}
            check.compare(label + " " + r["ticker"] + " overview gap", r["expected_return"], None)
            check.compare(label + " " + r["ticker"] + " overview valuation withheld", r["intrinsic_value"], None)
        book = check_book(check, label, val["holdings"], val["cash_balances"], val["total_market_value"],
                          val["total_portfolio_value"], buys, cash, prices)
        risk = routes.get_portfolio_risk_return_comparison(portfolio_id, day, 365, 20, db, owner).data
        risk_ref = check_risk(check, label, day, risk, buys, history, overview)
        source_ids.update(r["weight_price_id"] for r in risk_ref["market_inputs"].values())
        dated[label] = {**book, "risk_and_valuation_gap": risk_ref,
                        "stale_close_tickers": sorted(ticker for ticker, r in overview.items() if r["is_stale_price"]),
                        "snapshot_minus_dated_nav_usd": snapshots[day].total_portfolio_value - book["nav_usd"] if day in snapshots else None}
    latest = None
    if as_of_date == date.today():
        raw = routes.get_portfolio_valuation(portfolio_id, None, db, owner).data
        prices = {ticker: history[ticker][-1] for ticker in TICKERS}
        book = check_book(check, "current declared", raw["holdings"], raw["cash_balances"], raw["total_market_value"],
                          raw["total_portfolio_value"], buys, cash, prices, replayed=False)
        source_ids.update(p.id for p in prices.values())
        latest = {**book, "as_of_date": as_of_date, "basis": raw["replay_basis"]["method"]}
    periods_to_check = [(FIRST, SECOND), (market_date, as_of_date)]
    if market_date in snapshots:
        periods_to_check.insert(1, (SECOND, market_date))
    periods = [check_period(check, portfolio_id, owner, db, a, b, snapshots, snapshot_books, deposit)
               for a, b in periods_to_check]
    return {"schema_version": 1, "scope": "Mock Data USD technology example. Four hypothetical purchases and one deposit.",
            "observed_at_utc": datetime.now(UTC), "portfolio_id": portfolio_id,
            "calendar_convention": "365.25-day annualized MWR. Fixed-position covariance uses 252 trading periods.",
            "ledger": [{"id": r.id, "type": r.transaction_type, "symbol": r.ticker, "quantity": r.quantity,
                        "price_usd": r.price, "effective_date": r.transaction_date, "recorded_at": r.created_at} for r in rows],
            "price_sources": {str(i): price_ref(prices_by_id[i]) for i in sorted(source_ids)},
            "saved_base_model_outputs": public_output_refs,
            "snapshots": {str(d): value for d, value in sorted(snapshot_books.items())},
            "effective_date_valuations": dated, "current_declared_valuation": latest, "periods": periods,
            "checks": check.count, "failures": check.failures, "passed": not check.failures,
            "limitations": ["Snapshots retain their captured price IDs. A dated valuation uses eligible closes available in storage at verification time.",
                            "Observed and recorded timestamps establish database availability. A blank source timestamp does not establish intraday market time.",
                            "Same-currency conversions use USD/USD identity. This example contains no cross-currency trades or broker-verified activity.",
                            "Annualized MWR over the three-day November period is highly sensitive to its short length."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--portfolio-id", required=True, type=int)
    parser.add_argument("--user-id", required=True)
    parser.add_argument("--market-date", required=True, type=date.fromisoformat)
    parser.add_argument("--as-of-date", required=True, type=date.fromisoformat)
    args = parser.parse_args()
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql":
            parser.error("Use the installed PostgreSQL example for read-only reconciliation.")
        db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))
        try:
            result = reconcile(db, args.portfolio_id, args.user_id, args.market_date, args.as_of_date)
        except ValueError as exc:
            print(json.dumps({"passed": False, "error": str(exc)}))
            return 2
    print(json.dumps(result, default=str, sort_keys=True, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
