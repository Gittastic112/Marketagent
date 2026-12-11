from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


class MarketEvidenceSource(BaseModel):
    title: str
    url: str
    public_on: date


class ReviewedMarketAction(BaseModel):
    action_type: Literal["split", "dividend"]
    ticker: str
    mic: str
    issuer_id: str
    security_id: str
    listing_id: str
    announcement_date: date
    public_on: date
    record_date: date
    ex_date: date | None = None
    effective_date: date | None = None
    distribution_date: date | None = None
    split_trading_date: date | None = None
    payment_date: date | None = None
    cash_amount: Decimal | None = None
    currency: str | None = None
    old_shares: int | None = None
    new_shares: int | None = None
    prior_price_multiplier: Decimal | None = None
    per_share_basis: str
    status: Literal["announced", "issuer_confirmed"] = "announced"
    sources: list[MarketEvidenceSource]


class MarketInterruption(BaseModel):
    mic: str
    session_date: date
    affected_scope: str
    quote_feed_loss_at: datetime
    all_symbols_halted_by: datetime
    general_resumption_at: datetime
    exception_note: str
    sources: list[MarketEvidenceSource]


class MarketEvidenceRead(BaseModel):
    mic: str
    ticker: str
    start_date: date
    end_date: date
    known_on: date
    coverage: Literal["reviewed_events", "no_reviewed_events"]
    actions: list[ReviewedMarketAction]
    interruptions: list[MarketInterruption]
    notes: list[str]
