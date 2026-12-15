"""Comparable observations for tracked companies only. Never writes a regime input."""
from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Company, MarketPrice
from app.models.market_price import CompanyMarketData
from app.schemas.market_activity import ActivityGroup, ActivityInputs, ActivityPreview, MarketActivity

ZONES = {"US": "America/New_York", "IN": "Asia/Kolkata"}
PROVIDERS = ("alpha_vantage", "alphavantage", "fmp", "massive", "nse_mcp", "yfinance_personal")


def preview_activity(data: ActivityInputs) -> ActivityPreview:
    return ActivityPreview(**data.model_dump(),
        put_call_ratio=data.puts / data.calls if data.calls else None,
        relative_volume=data.shares / data.prior_shares if data.prior_shares else None,
        spread_bps=20000 * (data.ask - data.bid) / (data.ask + data.bid) if data.bid else None,
        net_breadth_pct=100 * (data.advances - data.declines) / (data.advances + data.declines + data.unchanged)
        if data.advances is not None else None)


def _utc(value):
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _dated_volume(quote, close, cutoff):
    if (not quote or not quote.source_timestamp or quote.volume is None or quote.volume < 0
            or quote.price_type != "end_of_day" or quote.adjustment_state != "unadjusted"
            or quote.current_price != close.price or quote.currency != close.currency
            or quote.provider_name != close.provider_name or quote.provider_symbol != close.provider_symbol
            or _utc(quote.observed_at) > cutoff or _utc(quote.source_timestamp) > _utc(quote.observed_at)
            or _utc(quote.source_timestamp).astimezone(ZoneInfo(ZONES[close.market])).date() != close.as_of_date):
        return None
    return quote.volume


def _group(market, currency, members, rows, quotes, target, cutoff):
    dates = sorted(rows)[-2:]
    evidence = []
    if len(dates) == 2:
        for company_id, ticker in members.items():
            # A conflicting duplicate or several provider series require review.
            first, last = [rows[d].get(company_id, []) for d in dates]
            if len(first) != 1 or len(last) != 1:
                continue
            prev, close = first[0], last[0]
            if (prev.provider_name, prev.provider_symbol, prev.exchange) != (
                    close.provider_name, close.provider_symbol, close.exchange):
                continue
            quote = quotes.get(company_id)
            volume = _dated_volume(quote, close, cutoff)
            evidence.append(dict(company_id=company_id, ticker=ticker, price_ids=(prev.id, close.id),
                provider=close.provider_name, basis=close.adjustment_state, prices=(prev.price, close.price),
                observed_at=max(_utc(prev.observed_at), _utc(close.observed_at)), volume=volume,
                volume_timestamp=_utc(quote.source_timestamp) if volume is not None else None))
    priced = [e for e in evidence if e["volume"] is not None]
    up = sum(e["prices"][1] > e["prices"][0] for e in evidence)
    down = sum(e["prices"][1] < e["prices"][0] for e in evidence)
    return ActivityGroup(market=market, currency=currency, eligible=len(members), covered=len(evidence),
        volume_covered=len(priced), dates=dates, advances=up, declines=down, unchanged=len(evidence) - up - down,
        share_volume=sum(e["volume"] for e in priced) if priced else None,
        turnover_proxy=sum(e["volume"] * e["prices"][1] for e in priced) if priced else None,
        stale=bool(dates and (target - dates[-1]).days > 2), evidence=evidence)


def stored_activity(db: Session, target: date) -> MarketActivity:
    cutoff = min(datetime.now(UTC), datetime.combine(target, time.max, UTC))
    companies = select(Company.id, Company.ticker, Company.market, Company.currency).where(
        Company.active.is_(True), Company.market.in_(ZONES), Company.currency.is_not(None),
        Company.is_etf.is_(False), Company.primary_exchange.is_not(None))
    groups = defaultdict(dict)
    for company in db.execute(companies.order_by(Company.ticker, Company.id)):
        groups[company.market, company.currency][company.id] = company.ticker

    # Never combine a quote, private portfolio import or adjusted series with raw provider closes.
    p = MarketPrice
    prices = select(p).join(Company, Company.id == p.company_id).where(
        p.observed_at <= cutoff, p.as_of_date.between(target - timedelta(days=14), target),
        p.import_run_id.is_(None), p.price_type == "end_of_day", p.price > 0,
        p.claim_type == "Fact", p.adjustment_state == "unadjusted", p.provider_name.in_(PROVIDERS),
        p.provider_symbol.is_not(None), p.exchange == Company.primary_exchange,
        p.currency == Company.currency, p.market == Company.market, p.ticker == Company.local_symbol,
        Company.active.is_(True), Company.is_etf.is_(False), Company.market.in_(ZONES))
    history = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for price in db.scalars(prices):
        if price.source_timestamp and _utc(price.source_timestamp) > cutoff:
            continue
        history[price.market, price.currency][price.as_of_date][price.company_id].append(price)
    quotes = {q.company_id: q for q in db.scalars(select(CompanyMarketData).where(
        CompanyMarketData.volume.is_not(None), CompanyMarketData.observed_at <= cutoff))}
    return MarketActivity(as_of=target, groups=[_group(*key, members, history[key], quotes, target, cutoff)
                          for key, members in sorted(groups.items())])
