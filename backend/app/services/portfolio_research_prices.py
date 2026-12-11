"""Exact-date, cutoff-aware close and FX observations for portfolio research."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import or_, select

from app.models import Company, FxRateObservation, MarketPrice
from app.providers.market_data.parsing import EXCHANGES
from app.schemas.portfolio_research import ResearchFxSource, ResearchPriceSource


def utc(value: datetime) -> datetime:
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def available_at(row):
    return max(utc(value) for value in (row.source_timestamp, row.observed_at, row.created_at,
                                        getattr(row, "updated_at", None)) if value is not None)


def sourced(row, cutoff):
    return (row.claim_type == "Fact" and row.source_timestamp is not None and row.observed_at is not None
            and available_at(row) <= cutoff and (row.source_url or row.import_run_id)
            and row.provider_name and "mock" not in row.provider_name.lower())


@dataclass(frozen=True)
class ResearchMark:
    value: Decimal
    price_id: int | None = None
    fx_id: int | None = None
    available: datetime | None = None
    basis: str = "cash"


class PortfolioMarketEvidence:
    def __init__(self, db, company_ids, currencies, base, start, end, cutoff):
        self.base = base
        self.companies = {r.id: r for r in db.scalars(select(Company).where(
            Company.id.in_(company_ids), Company.created_at <= cutoff, Company.updated_at <= cutoff))}
        self.prices = defaultdict(list)
        self.fx = defaultdict(list)
        self.price_sources = {}
        self.fx_sources = {}
        # Suppress unsupported bases and unresolved corrections before selecting a value.
        prices = db.scalars(select(MarketPrice).where(MarketPrice.company_id.in_(company_ids),
            MarketPrice.as_of_date.between(start, end), MarketPrice.observed_at <= cutoff,
            MarketPrice.price_type.in_(("close", "official_close", "end_of_day"))).order_by(MarketPrice.id))
        for row in prices:
            if not sourced(row, cutoff) or not row.price.is_finite() or row.price <= 0:
                continue
            if row.adjustment_state not in {"unadjusted", "not_applicable"}:
                continue
            if row.adjustment_state == "not_applicable" and row.price_type not in {"close", "official_close"}:
                continue
            self.prices[(row.company_id, row.as_of_date)].append(row)
        pairs = set(currencies) - {base}
        if pairs:
            rates = db.scalars(select(FxRateObservation).where(
                or_((FxRateObservation.base_currency.in_(pairs)) & (FxRateObservation.quote_currency == base),
                    (FxRateObservation.quote_currency.in_(pairs)) & (FxRateObservation.base_currency == base)),
                FxRateObservation.as_of_date.between(start, end), FxRateObservation.observed_at <= cutoff
            ).order_by(FxRateObservation.id))
            for row in rates:
                if not sourced(row, cutoff) or not row.rate.is_finite() or row.rate <= 0:
                    continue
                inverse = row.base_currency == base
                currency = row.quote_currency if inverse else row.base_currency
                self.fx[(currency, row.as_of_date)].append((1 / row.rate if inverse else row.rate, row))

    def cash_mark(self, currency: str, day: date) -> ResearchMark | None:
        if currency == self.base:
            return ResearchMark(Decimal(1))
        candidates = self.fx[(currency, day)]
        if len({rate for rate, _ in candidates}) != 1:
            return None
        rate, row = min(candidates, key=lambda item: (available_at(item[1]), item[1].id))
        self.fx_sources[row.id] = ResearchFxSource(id=row.id, base_currency=row.base_currency,
            quote_currency=row.quote_currency, date=day, rate=row.rate, provider=row.provider_name,
            source_url=row.source_url, source_timestamp=utc(row.source_timestamp), observed_at=utc(row.observed_at))
        return ResearchMark(rate, fx_id=row.id, available=available_at(row))

    def price_mark(self, company_id, ticker, currency, day, *, benchmark=None):
        company = self.companies.get(company_id)
        if not company or company.ticker.upper() != ticker or (company.currency or "").upper() != currency:
            return None
        mic = EXCHANGES.get((company.primary_exchange or company.exchange or "").upper())
        if not mic:
            return None
        candidates = [r for r in self.prices[(company_id, day)] if r.ticker.upper() == ticker
            and r.currency.upper() == currency and (not r.exchange or EXCHANGES.get(r.exchange.upper()) == mic)
            and (not r.market or r.market == company.market)
            and (not benchmark or (r.provider_name == benchmark.provider_name and r.provider_symbol == benchmark.provider_symbol))]
        if len({r.price for r in candidates}) != 1:
            return None
        row = min(candidates, key=lambda r: (available_at(r), r.id))
        fx = self.cash_mark(currency, day)
        if fx is None:
            return None
        self.price_sources[row.id] = ResearchPriceSource(id=row.id, company_id=company_id, ticker=ticker,
            date=day, price=row.price, currency=currency, provider=row.provider_name, provider_symbol=row.provider_symbol,
            price_type=row.price_type, source_url=row.source_url,
            source_timestamp=utc(row.source_timestamp), observed_at=utc(row.observed_at), adjustment_state=row.adjustment_state)
        available = max(available_at(row), utc(company.updated_at))
        return ResearchMark(row.price * fx.value, row.id, fx.fx_id,
                            max(available, fx.available) if fx.available else available, "raw")
