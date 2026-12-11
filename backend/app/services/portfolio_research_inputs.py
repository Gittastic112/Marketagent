"""Build research inputs from the accessible owner's recorded book and dated public observations."""
from bisect import bisect_right
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import select

from app.models import Portfolio, PortfolioBenchmarkConfig, PortfolioSnapshot, PortfolioTransaction
from app.providers.calendars.exchange_calendar import SUPPORTED, get_exchange_schedule
from app.providers.market_data.parsing import EXCHANGES
from app.schemas.portfolio_research import (
    OpeningResearchAsset, PortfolioResearchInputs, PortfolioResearchInterval, PortfolioResearchWindow,
)
from app.schemas.research_lab import ReportObservation, ResearchAsset, ResearchDataset, ReturnObservation
from app.schemas.data_adapters import CalendarScheduleRequest
from app.services.market_data.base import MarketDataProviderError
from app.services.market_data.risk_sessions import is_daily_interval, session_dates
from app.services.portfolio_replay import MAX_TRANSACTIONS, PRECISION, _book, activity_prefix_hashes, snapshot_replay_is_verified
from app.services.portfolio_research_prices import PortfolioMarketEvidence, utc

ZERO = Decimal(0)
MAX_DAYS = 730


@lru_cache(maxsize=32)
def _session_closes(mic, year):
    _, earliest, latest = SUPPORTED[mic]
    start, end = max(earliest, date(year, 1, 1)), min(latest, date(year, 12, 31))
    if start > end:
        return {}
    try:
        schedule = get_exchange_schedule(CalendarScheduleRequest(exchange=mic, start_date=start, end_date=end))
    except MarketDataProviderError:
        return {}
    return {s.date: s.closes_at for s in schedule.sessions}


def _company_mic(market, company_id):
    company = market.companies.get(company_id)
    return EXCHANGES.get((company.primary_exchange or company.exchange or "").upper()) if company else None


def _mark(asset, market, day):
    if asset.company_id is None:
        return market.cash_mark(asset.currency, day)
    return market.price_mark(asset.company_id, asset.ticker, asset.currency, day)


def _members(book, market):
    positions, cash, _, _ = book
    rows = [OpeningResearchAsset(key=f"COMPANY{r.company_id}", ticker=r.ticker,
        company_id=r.company_id, mic=_company_mic(market, r.company_id), currency=r.currency, quantity=r.quantity)
        for r in positions.values() if r.quantity > 0]
    for currency, amount in cash.items():
        if amount:
            rows.append(OpeningResearchAsset(key="CASH" if currency == market.base else f"CASH.{currency}",
                ticker=currency, currency=currency, quantity=amount))
    return sorted(rows, key=lambda row: row.key)


def _book_value(rows, marks):
    if not rows:
        return ZERO, ZERO
    if not all(marks[a.key] for a in rows):
        return None, None
    for asset in rows:
        asset.value_base = asset.quantity * marks[asset.key].value
    total = sum((a.value_base for a in rows), ZERO)
    if total <= 0:
        return None, None
    for asset in rows:
        asset.weight = float(asset.value_base / total)
    return total, sum((a.value_base for a in rows if a.company_id is None), ZERO)


def _activity(day_records, market):
    amounts = dict(flow=ZERO, fees=ZERO, dividends=ZERO, taxes=ZERO)
    fx_ids = set()
    for tx in day_records:
        if not (tx.fees or tx.transaction_type in {"deposit", "withdrawal", "fee", "tax", "dividend"}):
            continue
        fx = market.cash_mark(tx.currency.upper(), tx.transaction_date)
        if not fx:
            return None, fx_ids
        if fx.fx_id:
            fx_ids.add(fx.fx_id)
        quantity, fee = tx.quantity * fx.value, tx.fees * fx.value
        amounts["fees"] += fee
        kind = tx.transaction_type
        if kind in {"deposit", "withdrawal"}:
            amounts["flow"] += quantity if kind == "deposit" else -quantity
        elif kind in {"fee", "dividend", "tax"}:
            amounts[{"fee": "fees", "dividend": "dividends", "tax": "taxes"}[kind]] += quantity
    return amounts, fx_ids


def _benchmark(config, start, end, known_at, market):
    if not config or not config.active or config.effective_from > start:
        return None, [], "BENCHMARK_NOT_CONFIGURED_FOR_INTERVAL"
    if max(utc(config.created_at), utc(config.updated_at)) > known_at:
        return None, [], "BENCHMARK_VERSION_UNAVAILABLE_AT_CUTOFF"
    if not config.benchmark_company_id or not config.provider_name or not config.provider_symbol:
        return None, [], "BENCHMARK_SERIES_UNVERIFIED"
    mic = _company_mic(market, config.benchmark_company_id)
    marks = [market.price_mark(config.benchmark_company_id, config.ticker, config.currency, day, benchmark=config)
             for day in (start, end)]
    if not all(marks) or marks[0].basis != marks[1].basis or mic not in SUPPORTED or not is_daily_interval(mic, start, end):
        return None, [], "BENCHMARK_EXACT_DATED_PRICES_UNAVAILABLE"
    close = _session_closes(mic, start.year).get(start)
    selected_later = close is None or max(utc(config.created_at), utc(config.updated_at)) > close
    return (float(marks[1].value / marks[0].value - 1), marks,
            "BENCHMARK_SELECTED_RETROSPECTIVELY" if selected_later else None)


def _snapshot_time(snapshot):
    if snapshot:
        try:
            value = datetime.fromisoformat(snapshot.payload_json["captured_at"])
            return utc(value) if value.tzinfo else None
        except (KeyError, TypeError, ValueError):
            return None


def _snapshot_agrees(snapshot, ledger_hash, total, base, known_at):
    if not snapshot or total is None or snapshot.base_currency != base or snapshot.calculation_status != "complete":
        return False
    if not snapshot_replay_is_verified(snapshot) or snapshot.total_portfolio_value is None:
        return False
    captured = _snapshot_time(snapshot)
    if captured is None or captured > known_at:
        return False
    basis = snapshot.payload_json["replay_basis"]
    return (basis["input_sha256"] == ledger_hash
            and abs(total - snapshot.total_portfolio_value) <= PRECISION)


def _interval(start, end, *, records, dates, books, timestamps, fingerprints, market, snapshots, benchmark, known_at):
    left, right = bisect_right(dates, start), bisect_right(dates, end)
    flows = records[left:right]
    before = [a.model_copy() for a in books[left][0]]
    after = [a.model_copy() for a in books[right][0]]
    first = {a.key: _mark(a, market, start) for a in before}
    last = {a.key: _mark(a, market, end) for a in [*before, *after]}
    start_nav, start_cash = _book_value(before, first)
    end_nav, end_cash = _book_value(after, last)
    amounts, fx_ids = _activity(flows, market)
    errors = books[left][1] | books[right][1]
    if not before:
        errors.add("NO_RECORDED_OPENING_POSITIONS")
    if any(a.company_id and a.mic is None for a in [*before, *after]):
        errors.add("LISTING_AT_CUTOFF_UNVERIFIED")
    if start_nav is None or end_nav is None or any(not last[a.key] for a in before):
        errors.add("EXACT_PRICE_OR_FX_UNAVAILABLE_OR_CONFLICTING")
    if not amounts:
        errors.add("ACTIVITY_FX_UNAVAILABLE")
    venues = {a.mic for a in before if a.company_id is not None}
    if not venues or any(mic not in SUPPORTED or not is_daily_interval(mic, start, end) for mic in venues):
        errors.add("DAILY_TRADING_INTERVAL_UNVERIFIED")
    if len({a.key for a in before}) != len(before) or len(before) > 40:
        errors.add("UNIVERSE_IDENTITY_OR_SIZE_UNSUPPORTED")
    # A corrected transaction does not retain the superseded value in the ledger.
    if any(tx.transaction_type in {"split", "bonus"} for tx in flows):
        errors.add("SHARE_ACTION_ADJUSTMENT_UNRECONCILED")
    # An exact capture with a changed ledger fingerprint invalidates its claim.
    snap1, snap2 = snapshots.get(start), snapshots.get(end)
    for snap, boundary in ((snap1, left), (snap2, right)):
        if snap and (not snapshot_replay_is_verified(snap)
                     or snap.payload_json["replay_basis"]["input_sha256"] != fingerprints.get(boundary)):
            errors.add("SNAPSHOT_ACTIVITY_UNVERIFIED")
    latest = [timestamps[left-1]] if left else []
    latest.extend(m.available for m in first.values() if m and m.available)
    opening_time = max(latest, default=None)
    returns = None
    if not errors:
        returns = {a.key: float(last[a.key].value / first[a.key].value - 1) for a in before}
        if any(not -1 <= value <= 100 for value in returns.values()):
            returns = None
            errors.add("RETURN_OUTSIDE_RESEARCH_CONTRACT")
    nav = None
    opening_snapshot_agrees = _snapshot_agrees(snap1, fingerprints.get(left), start_nav, market.base, known_at)
    verified_snapshots = opening_snapshot_agrees and _snapshot_agrees(snap2, fingerprints.get(right), end_nav, market.base, known_at)
    if opening_snapshot_agrees and opening_time is not None:
        opening_time = max(opening_time, _snapshot_time(snap1))
    else:
        errors.add("OPENING_MEMBERSHIP_FROM_RECORDED_ACTIVITY_ONLY")
    closes = [_session_closes(mic, start.year).get(start) for mic in venues if mic in SUPPORTED]
    retrospective = (not opening_snapshot_agrees or opening_time is None or len(closes) != len(venues)
                     or not closes or not all(closes) or opening_time > min(closes))
    # A split excludes a raw price return; reconciling total NAV independently still works.
    nav_errors = errors - {"SHARE_ACTION_ADJUSTMENT_UNRECONCILED", "EXACT_PRICE_OR_FX_UNAVAILABLE_OR_CONFLICTING",
                           "DAILY_TRADING_INTERVAL_UNVERIFIED", "RETURN_OUTSIDE_RESEARCH_CONTRACT",
                           "OPENING_MEMBERSHIP_FROM_RECORDED_ACTIVITY_ONLY"}
    if verified_snapshots and not nav_errors and amounts is not None and snap1.total_portfolio_value > 0:
        value = (snap2.total_portfolio_value - amounts["flow"]) / snap1.total_portfolio_value - 1
        if -1 <= value <= 100:
            nav = float(value)
    if nav is None:
        errors.add("RECONCILED_ACCOUNT_NAV_UNAVAILABLE")
    if {r.key for r in before} != {r.key for r in after}:
        errors.add("MEMBERSHIP_CHANGED_AT_CLOSE")
    if any(tx.quantity != 0 and tx.transaction_type in {"deposit","withdrawal"} for tx in flows):
        errors.add("EXTERNAL_FLOWS_ASSUMED_AT_INTERVAL_END")
    bench, bmarks, berror = _benchmark(benchmark, start, end, known_at, market)
    if berror:
        errors.add(berror)
    marks = [m for m in (*first.values(), *last.values(), *bmarks) if m]
    fx_ids.update(m.fx_id for m in marks if m.fx_id)
    return PortfolioResearchInterval(start_date=start, end_date=end, opening_assets=before,
        membership_basis="reconciled_opening_snapshot" if opening_snapshot_agrees else "recorded_activity_only",
        opening_known_at=opening_time, knowledge_basis="retrospective" if retrospective else "as_recorded",
        start_nav=start_nav, end_nav=end_nav, opening_cash_base=start_cash, closing_cash_base=end_cash,
        net_external_flow=amounts["flow"] if amounts else None, fees_base=amounts["fees"] if amounts else None,
        dividends_base=amounts["dividends"] if amounts else None, taxes_base=amounts["taxes"] if amounts else None,
        asset_returns=returns, portfolio_return=nav, benchmark_return=bench, benchmark_config_id=benchmark.id if bench is not None else None,
        nav_basis="reconciled_snapshots" if nav is not None else "unavailable",
        source_snapshot_ids=[s.id for s in (snap1, snap2) if s], source_transaction_ids=[r.id for r in flows],
        opening_activity_count=left, closing_activity_count=right,
        interval_transaction_ids=[r.id for r in flows],
        source_market_price_ids=sorted({m.price_id for m in marks if m.price_id}), source_fx_observation_ids=sorted(fx_ids),
        exclusions=sorted(errors))


def _windows(intervals, base, label):
    groups = []
    for row in intervals:
        if row.asset_returns is None:
            continue
        if not groups or groups[-1][-1].end_date != row.start_date or groups[-1][-1].asset_returns.keys() != row.asset_returns.keys():
            groups.append([])
        groups[-1].append(row)
    result = []
    for group in groups:
        if len(group) < 2:
            continue
        first = group[0]
        dataset = ResearchDataset(base_currency=base, return_basis="price_return", source_label=label,
            assets=[ResearchAsset(key=a.key, ticker=a.ticker, currency=base) for a in first.opening_assets],
            observations=[ReturnObservation(start_date=r.start_date,end_date=r.end_date,returns=r.asset_returns) for r in group])
        result.append(PortfolioResearchWindow(start_date=first.start_date, end_date=group[-1].end_date, dataset=dataset,
            opening_weights={a.key:a.weight for a in first.opening_assets}, opening_known_at=first.opening_known_at,
            knowledge_basis=first.knowledge_basis))
    return result


def _finish(result):
    result.input_sha256 = result.compute_input_sha256()
    return result


def build_portfolio_research_inputs(db, portfolio_id: int, user_id: str, start_date: date, end_date: date,
                                    known_at: datetime) -> PortfolioResearchInputs:
    portfolio = db.scalar(select(Portfolio).where(Portfolio.id == portfolio_id, Portfolio.user_id == user_id))
    if portfolio is None:
        raise HTTPException(404, "Portfolio not found")
    if not 0 < (end_date - start_date).days <= MAX_DAYS or known_at.tzinfo is None:
        raise HTTPException(422, "Use an ordered window of up to 730 days and a cutoff with a time zone.")
    known_at = utc(known_at)
    if known_at > datetime.now(UTC):
        raise HTTPException(422, "The knowledge cutoff cannot be in the future.")
    labels = f"{portfolio.name} {portfolio.description or ''}".lower()
    origin = "sample" if "mock data" in labels or "| sample" in labels else "owned"
    result = PortfolioResearchInputs(portfolio_id=portfolio.id, base_currency=portfolio.base_currency,
        start_date=start_date, end_date=end_date, known_at=known_at, origin=origin, status="unavailable",
        notes=["Asset returns use exact-session closing prices in the account currency. Cash earns zero local interest; foreign cash changes with FX.",
               "Account returns use reconciled saved NAV and recorded fees, taxes and dividends. Deposits and withdrawals assume end-of-interval timing.",
               "Opening weights describe recorded holdings. A later source is retrospective. Ledger-only membership has no reconciled opening snapshot.",
               "The ordered account activity IDs are shared across intervals. The opening and closing activity counts identify the applicable prefixes."])
    if utc(portfolio.updated_at) > known_at:
        result.exclusions = ["PORTFOLIO_VERSION_UNAVAILABLE_AT_CUTOFF"]
        return _finish(result)
    records = list(db.scalars(select(PortfolioTransaction).where(PortfolioTransaction.portfolio_id == portfolio.id,
        PortfolioTransaction.transaction_date <= end_date, PortfolioTransaction.created_at <= known_at)
        .order_by(PortfolioTransaction.transaction_date, PortfolioTransaction.id).limit(MAX_TRANSACTIONS+1)))
    if len(records) > MAX_TRANSACTIONS or not records:
        result.exclusions = ["ACTIVITY_LIMIT_EXCEEDED" if records else "NO_RECORDED_ACTIVITY_AT_CUTOFF"]
        return _finish(result)
    if any(utc(r.updated_at) > known_at for r in records):
        result.exclusions = ["PRIOR_ACTIVITY_VERSION_UNAVAILABLE"]
        return _finish(result)
    result.source_transaction_ids = [r.id for r in records]
    benchmark = db.scalar(select(PortfolioBenchmarkConfig).where(PortfolioBenchmarkConfig.portfolio_id == portfolio.id,
        PortfolioBenchmarkConfig.created_at <= known_at))
    ids = {r.company_id for r in records if r.company_id}
    currencies = {r.currency for r in records}
    if benchmark:
        ids.add(benchmark.benchmark_company_id)
        currencies.add(benchmark.currency)
    market = PortfolioMarketEvidence(db, ids, currencies, portfolio.base_currency, start_date, end_date, known_at)
    snapshots = {s.snapshot_date:s for s in db.scalars(select(PortfolioSnapshot).where(
        PortfolioSnapshot.portfolio_id == portfolio.id, PortfolioSnapshot.snapshot_date.between(start_date, end_date),
        PortfolioSnapshot.created_at <= known_at))}
    dates = [r.transaction_date for r in records]
    timestamps = []
    for row in records:
        updated = utc(row.updated_at)
        timestamps.append(max(timestamps[-1], updated) if timestamps else updated)
    fingerprints = activity_prefix_hashes(records, {bisect_right(dates, day) for day in snapshots}) if snapshots else {}
    boundaries = {start_date, end_date, *snapshots}
    # Active venue membership at each session prevents a later holding from introducing past venue dates.
    books = {}
    prior_prefix, running_book = 0, None
    for offset in range((end_date - start_date).days + 1):
        day = start_date + timedelta(days=offset)
        prefix = bisect_right(dates, day)
        if prefix not in books:
            running_book = _book(records[prior_prefix:prefix], starting_book=running_book)
            books[prefix] = (_members(running_book, market), set(running_book[2]))
            prior_prefix = prefix
        venues = {asset.mic for asset in books[prefix][0] if asset.company_id is not None}
        if any(day in session_dates(mic, day.year) for mic in venues if mic in SUPPORTED):
            boundaries.add(day)
    bounds = sorted(boundaries)
    for start, end in zip(bounds, bounds[1:]):
        result.intervals.append(_interval(start, end, records=records, dates=dates, books=books,
                                          timestamps=timestamps, fingerprints=fingerprints, market=market,
                                          snapshots=snapshots, benchmark=benchmark, known_at=known_at))
    label = ("Mock Data portfolio with sourced prices" if origin == "sample" else "Owner-recorded portfolio with sourced prices")
    result.windows = _windows(result.intervals, result.base_currency, label)
    if len(result.windows) == 1 and (result.windows[0].start_date, result.windows[0].end_date) == (start_date, end_date):
        result.dataset = result.windows[0].dataset
    for target, field in (("report_returns","portfolio_return"), ("benchmark_returns","benchmark_return")):
        if len(result.intervals) >= 2 and all(getattr(r,field) is not None
                and "DAILY_TRADING_INTERVAL_UNVERIFIED" not in r.exclusions for r in result.intervals):
            setattr(result,target,[ReportObservation(date=r.end_date,return_decimal=getattr(r,field)) for r in result.intervals])
    result.price_sources = sorted(market.price_sources.values(), key=lambda x:x.id)
    result.fx_sources = sorted(market.fx_sources.values(), key=lambda x:x.id)
    result.exclusions = sorted({reason for r in result.intervals for reason in r.exclusions})
    if not result.dataset:
        result.exclusions.append("FULL_CONTIGUOUS_FIXED_UNIVERSE_UNAVAILABLE")
    has_values = any(r.asset_returns is not None or r.portfolio_return is not None for r in result.intervals)
    result.status = "complete" if result.dataset and result.report_returns else "partial" if has_values else "unavailable"
    return _finish(result)
