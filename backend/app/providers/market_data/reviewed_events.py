"""Selected first-party market notices at their public information dates."""
from datetime import date
from decimal import Decimal

from app.schemas.market_evidence import MarketEvidenceRead, MarketEvidenceSource, MarketInterruption, ReviewedMarketAction


def _source(title, url, day):
    return MarketEvidenceSource(title=title, url=url, public_on=date.fromisoformat(day))


NVDA_8K = _source("NVIDIA May 22 Form 8-K, Item 8.01", "https://www.sec.gov/Archives/edgar/data/1045810/000104581024000113/nvda-20240522.htm", "2024-05-22")
NVDA_EFFECTIVE = _source("NVIDIA June 7 Form 8-K, certificate amendment", "https://www.sec.gov/Archives/edgar/data/1045810/000104581024000144/nvda-20240607.htm", "2024-06-07")
NVDA_FAQ = _source("NVIDIA June 11 split FAQ, dividend timetable on page 2", "https://s201.q4cdn.com/141608511/files/doc_downloads/2024/06/nvidia-2024-stock-split_faq_investors.pdf#page=2", "2024-06-11")
INFY_Q2 = _source("Infosys October 16 board outcome filed with NSE, page 1", "https://nsearchives.nseindia.com/corporate/Infosys_16102025160458_BM_Outcome_Oct162025.pdf#page=1", "2025-10-16")
INFY_PAID = _source("Infosys January 14 board filing, dividend payment", "https://nsearchives.nseindia.com/corporate/Infosys_14012026160405_BM_Outcome_January142026.pdf#page=24", "2026-01-14")
INFY_NSE = _source("NSE Bhavcopy, captured INFY dividend record", "https://mcp.nseindia.in/bhavcopy/cm/mcp", "2026-11-17")
NASDAQ_HALT = _source("Nasdaq Equity Trader Alert 2013-77, August 22 postmortem", "https://www.nasdaqtrader.com/TraderNews.aspx?id=ETA2013-77", "2013-08-23")


def _nvidia(known_on):
    if known_on < NVDA_8K.public_on:
        return []
    equity = dict(ticker="NVDA", mic="XNAS", issuer_id="cik-0001045810", security_id="cik-0001045810-common",
                  listing_id="cik-0001045810-common-XNAS", announcement_date=NVDA_8K.public_on)
    split_sources = [NVDA_8K] + ([NVDA_EFFECTIVE] if known_on >= NVDA_EFFECTIVE.public_on else [])
    # Filed ratio converts pre-split per-share amounts to the June 10 share basis.
    ratio = Decimal(1) / 10
    split = ReviewedMarketAction(**equity, action_type="split", public_on=split_sources[-1].public_on,
        record_date="2024-06-06", distribution_date="2024-06-07",
        effective_date="2024-06-07" if known_on >= NVDA_EFFECTIVE.public_on else None,
        split_trading_date="2024-06-10", old_shares=1, new_shares=10, prior_price_multiplier=ratio,
        per_share_basis="One existing common share becomes ten. The price multiplier applies to a pre-split raw price only.",
        sources=split_sources, status="issuer_confirmed" if len(split_sources) == 2 else "announced")
    dividend_sources = [NVDA_8K] + ([NVDA_FAQ] if known_on >= NVDA_FAQ.public_on else [])
    cash = ReviewedMarketAction(**equity, action_type="dividend", public_on=dividend_sources[-1].public_on,
        record_date="2024-06-11", payment_date="2024-06-28", ex_date="2024-06-11" if len(dividend_sources) == 2 else None,
        cash_amount=Decimal("0.10") * ratio, currency="USD", per_share_basis="Post-split common share, equivalent to USD 0.10 per pre-split share.",
        sources=dividend_sources)
    return [split, cash]


def _infosys(known_on):
    if known_on < INFY_Q2.public_on:
        return []
    sources = [source for source in (INFY_Q2, INFY_PAID, INFY_NSE) if source.public_on <= known_on]
    return [ReviewedMarketAction(action_type="dividend", ticker="INFY", mic="XNSE", issuer_id="cik-0001067491",
        security_id="cik-0001067491-equity", listing_id="cik-0001067491-equity-XNSE", announcement_date=INFY_Q2.public_on,
        public_on=sources[-1].public_on, record_date="2025-10-27", payment_date="2025-11-07",
        ex_date="2025-10-27" if INFY_NSE in sources else None, cash_amount=Decimal("23"), currency="INR",
        per_share_basis="Indian ordinary equity share. ADS cash distributions require their own evidence.",
        status="issuer_confirmed" if INFY_PAID in sources else "announced", sources=sources)]


def market_evidence(mic: str, ticker: str, start_date: date, end_date: date, known_on: date) -> MarketEvidenceRead:
    mic, ticker = mic.upper(), ticker.strip().upper()
    issuers = {("XNAS", "NVDA"): _nvidia, ("XNSE", "INFY"): _infosys}
    issuer = issuers.get((mic, ticker))
    actions = []
    for action in issuer(known_on) if issuer else []:
        dates = (action.announcement_date, action.ex_date, action.record_date, action.distribution_date,
                 action.effective_date, action.split_trading_date, action.payment_date)
        if any(day and start_date <= day <= end_date for day in dates):
            actions.append(action)
    interruptions = []
    halt_day = date(2013, 8, 22)
    if mic == "XNAS" and start_date <= halt_day <= end_date and known_on >= NASDAQ_HALT.public_on:
        interruptions.append(MarketInterruption(mic=mic, session_date=halt_day, affected_scope="Nasdaq-listed Tape C equities",
            quote_feed_loss_at="2013-08-22T12:03:00-04:00", all_symbols_halted_by="2013-08-22T12:23:00-04:00",
            general_resumption_at="2013-08-22T15:25:00-04:00", sources=[NASDAQ_HALT],
            exception_note="AAME reopened at 15:00 New York for observation. The remaining symbols entered a quote-only period at 15:10."))
    return MarketEvidenceRead(mic=mic, ticker=ticker, start_date=start_date, end_date=end_date, known_on=known_on,
        coverage="reviewed_events" if actions or interruptions else "no_reviewed_events", actions=actions, interruptions=interruptions,
        notes=["Selected issuer notices and venue events. An empty result leaves coverage unknown.",
               "Dates use the local market calendar. A notice qualifies when any disclosed action date falls in the requested range.",
               "Payment dates do not establish a portfolio cash receipt. Venue events do not establish a specific symbol's trades or close."])
