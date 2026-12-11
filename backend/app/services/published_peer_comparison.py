"""Dated P/E from reported annual diluted EPS and the same listing's closing price."""

from datetime import UTC, date, datetime
from decimal import Decimal
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import select

from app.models import Company, MarketPrice
from app.providers.calendars.exchange_calendar import get_exchange_schedule
from app.providers.market_data.parsing import EXCHANGES
from app.schemas.data_adapters import CalendarScheduleRequest
from app.services.market_data.base import MarketDataProviderError
from app.services.peer_diagnostics import calculate_peer_aggregates
from app.services.saved_relative_inputs import load_saved_relative_inputs

REFERENCE = Path(__file__).resolve().parents[1] / "providers/peers/published_multiples.json"


@lru_cache(maxsize=1)
def reference_catalog():
    return json.loads(REFERENCE.read_bytes())


def comparison_digest(value):
    return sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def _listing_matches(company, listing):
    if (
        company.ticker.upper(),
        (company.market or "").upper(),
        EXCHANGES.get((company.primary_exchange or company.exchange or "").upper()),
        (company.local_symbol or company.ticker).upper(),
    ) != (listing["symbol"], "US", listing["mic"], listing["symbol"]):
        return False
    cik = company.cik or (
        company.regulatory_id if (company.regulatory_id_type or "").upper() == "CIK" else None
    )
    if cik:
        return str(cik).zfill(10) == listing["cik"]
    return company.name.strip().casefold() == listing["name"].casefold()


def _one_value(rows):
    if not rows:
        return None
    values = {Decimal(str(r["value"])) for r in rows}
    if len(values) != 1:
        return None
    value = values.pop()
    return value if value.is_finite() and value > 0 else None


def _utc(timestamp):
    return timestamp.astimezone(UTC) if timestamp.tzinfo else timestamp.replace(tzinfo=UTC)


def _row(listing, catalog, period, currency, day, saved_at, local_prices):
    symbol = listing["symbol"]
    row = {
        "symbol": symbol,
        "name": listing["name"],
        "share_class": listing["share_class"],
        "mic": listing["mic"],
        "earnings": [],
        "closes": [],
        "multiple": None,
        "reasons": [],
    }
    eligible_facts = []
    for fact in catalog["earnings"]:
        if fact["symbol"] != symbol or fact["published_on"] > day or fact["cik"] != listing["cik"]:
            continue
        row["earnings"].append(fact)
        if (fact["period_start"], fact["period_end"], fact["period_type"]) != (*period, "annual"):
            continue
        if (fact["accounting_basis"], fact["scope"], fact["definition"]) != (
            "US GAAP",
            "consolidated",
            "reported_diluted_eps",
        ):
            continue
        if (fact["currency"], fact["unit"], fact["share_class"]) == (
            currency,
            f"{currency}/share",
            listing["share_class"],
        ):
            eligible_facts.append(fact)
    eps = _one_value(eligible_facts)
    if not row["earnings"]:
        row["reasons"].append("No published filing for the selected issuer and date.")
    elif not any(
        (f["period_start"], f["period_end"], f["period_type"]) == (*period, "annual") for f in row["earnings"]
    ):
        row["reasons"].append("Fiscal dates differ from the target annual period.")
    elif eps is None:
        row["reasons"].append(
            "Missing, nonpositive or conflicting diluted EPS on the required accounting, currency and share basis."
        )
    if any(quote.get("superseded") and quote["symbol"] == symbol for quote in local_prices):
        row["reasons"].append("An earlier local quote version cannot be verified at the saved cutoff.")
    priced = [
        quote
        for quote in [*catalog["closes"], *local_prices]
        if not quote.get("superseded")
        and quote["symbol"] == symbol
        and (
            quote["date"],
            quote["mic"],
            quote["currency"],
            quote["unit"],
            quote["share_class"],
            quote["basis"],
        )
        == (day, listing["mic"], currency, f"{currency}/share", listing["share_class"], "regular_close")
        and datetime.fromisoformat(quote["source_time"]) <= saved_at
    ]
    row["closes"] = priced
    close = _one_value(priced)
    if close is None:
        row["reasons"].append(
            "No single positive, sourced closing price for this listing on the valuation date."
        )
    if not row["reasons"]:
        row["multiple"] = float(close / eps)
    return row


@lru_cache(maxsize=128)
def _session_close(mic, day):
    try:
        result = get_exchange_schedule(CalendarScheduleRequest(exchange=mic, start_date=day, end_date=day))
    except MarketDataProviderError:
        return None
    return result.sessions[0].closes_at if result.sessions else None


def _local_prices(db, catalog, day, saved_at):
    result = []
    window = catalog["price_basis"]
    if not window["from"] <= day <= window["through"]:
        return result
    listings = {r["symbol"]: r for r in catalog["listings"]}
    query = (
        select(MarketPrice, Company)
        .join(Company, Company.id == MarketPrice.company_id)
        .where(
            MarketPrice.as_of_date == date.fromisoformat(day),
            MarketPrice.ticker.in_(listings),
            MarketPrice.price_type.in_(("close", "official_close")),
            MarketPrice.claim_type == "Fact",
            MarketPrice.source_timestamp.is_not(None),
            MarketPrice.source_timestamp <= saved_at,
            MarketPrice.observed_at <= saved_at,
            MarketPrice.created_at <= saved_at,
        )
        .order_by(MarketPrice.id)
    )
    for price, company in db.execute(query):
        listing = listings[price.ticker]
        if (
            not _listing_matches(company, listing)
            or not price.source_url
            or not price.source_url.startswith(("https://", "http://"))
        ):
            continue
        if (
            (price.provider_symbol or "").upper() != listing["symbol"]
            or not price.provider_name
            or "mock" in price.provider_name.casefold()
        ):
            continue
        if price.exchange and EXCHANGES.get(price.exchange.upper()) != listing["mic"]:
            continue
        if price.market and price.market != company.market:
            continue
        if price.adjustment_state not in ("not_applicable", "unadjusted"):
            continue
        source_time = _utc(price.source_timestamp)
        if source_time != _session_close(listing["mic"], price.as_of_date):
            continue
        if _utc(price.updated_at) > saved_at or _utc(company.updated_at) > saved_at:
            result.append({"symbol": price.ticker, "superseded": True})
            continue
        result.append(
            {
                "id": price.id,
                "symbol": price.ticker,
                "mic": listing["mic"],
                "currency": price.currency,
                "unit": f"{price.currency}/share",
                "share_class": listing["share_class"],
                "basis": "regular_close",
                "date": day,
                "source_time": source_time.isoformat(),
                "value": str(price.price),
                "url": price.source_url,
            }
        )
    return result


def compare_published_peers(db, *, model_id, assumption_id, user_id):
    basis = load_saved_relative_inputs(db, assumption_id=assumption_id, user_id=user_id)
    if basis["modelId"] != model_id:
        raise HTTPException(404, "Assumption set not found for this model")
    company = db.get(Company, basis["companyId"])
    catalog = reference_catalog()
    digest = comparison_digest(catalog)
    day = basis.get("valuationDate")
    result = {
        "model_id": model_id,
        "assumption_set_id": assumption_id,
        "valuation_date": day,
        "status": "held",
        "target": None,
        "peers": [],
        "eligible_count": 0,
        "required_count": 3,
        "median_pe": None,
        "period_start": None,
        "period_end": None,
        "reasons": [],
        "source_sha256": digest,
        "reviewed_at": catalog["reviewed_at"],
        "selection": catalog["selection"],
        "saved_at": basis["savedAt"],
        "claim_type": "Calculation",
    }
    if not day or not basis["savedAt"]:
        result["reasons"].append("The selected saved version has no dated valuation receipt.")
        return result
    saved_at = _utc(datetime.fromisoformat(basis["savedAt"]))
    if company and _utc(company.updated_at) > saved_at:
        result["reasons"].append("The target listing was edited after the selected version was saved.")
        return result
    if not company or not (
        target := next((r for r in catalog["listings"] if _listing_matches(company, r)), None)
    ):
        result["reasons"].append("The target listing has no matching published peer reference.")
        return result
    if basis["currency"] != "USD":
        result["reasons"].append("The saved cash-flow currency does not match the USD/share source basis.")
        return result
    candidates = [
        r
        for r in catalog["earnings"]
        if r["cik"] == target["cik"]
        and r["symbol"] == target["symbol"]
        and r["period_type"] == "annual"
        and r["published_on"] <= day
    ]
    if not candidates:
        result["reasons"].append("No annual target statement had been published by the valuation date.")
        return result
    last_end = max(r["period_end"] for r in candidates)
    periods = {(r["period_start"], r["period_end"]) for r in candidates if r["period_end"] == last_end}
    if len(periods) != 1:
        result["reasons"].append("The target statement has conflicting fiscal boundaries.")
        return result
    period = periods.pop()
    result["period_start"], result["period_end"] = period
    local = _local_prices(db, catalog, day, saved_at)
    for listing in catalog["listings"]:
        row = _row(listing, catalog, period, basis["currency"], day, saved_at, local)
        if listing["symbol"] == target["symbol"]:
            result["target"] = row
        else:
            result["peers"].append(row)
    inputs = [{"identifier": row["symbol"], "multiples": {"pe": row["multiple"]}} for row in result["peers"]]
    agg = calculate_peer_aggregates(inputs)["methods"]["pe"]
    result["eligible_count"], result["required_count"] = agg["eligibleCount"], agg["requiredCount"]
    if not result["target"]["multiple"]:
        result["reasons"].append("The target lacks a qualifying price and diluted EPS pair.")
    if agg["multiple"] is None:
        result["reasons"].append("Three eligible peers are required for the median.")
    if not result["reasons"]:
        result.update(status="available", median_pe=agg["multiple"])
    return result
