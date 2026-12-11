"""Independent Decimal reconciliation of the hypothetical Sample. No DB or network access.

Pass an exported /portfolios/{id}/research-inputs response to verify the retrospective
three-session Sample against the frozen hypothetical ledger and original closing CSV files.
"""

import argparse
import csv
import hashlib
import json
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


DATES = ("2026-12-03", "2026-12-04", "2026-12-07")
PRECISION = Decimal("0.000001")
TICKERS = {"AAPL", "GOOGL", "META", "NVDA"}


def calculate(reviews):
    historical = json.loads((reviews / "example-portfolio-reconciliation-20261206.json").read_text())
    book = historical["installed_friday_reconciliation"]["ledger"]
    if len(book) != 5 or [t["type"] for t in book] != ["deposit", "buy", "buy", "buy", "buy"]:
        raise ValueError("Unexpected Sample ledger")
    cash = Decimal(0)
    quantity = {}
    for t in book:
        q, price = Decimal(t["quantity"]), Decimal(t["price_usd"])
        if t["type"] == "buy":
            quantity[t["symbol"]] = q
        delta = q if t["type"] == "deposit" else -q * price
        cash = (cash + delta).quantize(PRECISION, rounding=ROUND_HALF_UP)
    if set(quantity) != TICKERS or cash != Decimal("0.000594"):
        raise ValueError("Sample shares or cash changed")
    valuations, intervals = [], []
    for day in DATES:
        path = reviews / ("example-portfolio-closes-" + day.replace("-", "") + ".csv")
        rows = list(csv.DictReader(path.read_text().splitlines()))
        if (len(rows) != 4 or {r["ticker"] for r in rows} != TICKERS or any(
            (r["currency"], r["as_of_date"], r["price_type"]) != ("USD", day, "close") for r in rows
        )):
            raise ValueError("Unexpected date, listing, currency or price basis in " + path.name)
        prices = {r["ticker"]: Decimal(r["price"]) for r in rows}
        values = {ticker: q * prices[ticker] for ticker, q in quantity.items()}
        values["CASH"] = cash
        nav = sum(values.values())
        if valuations:
            start = valuations[-1]
            returns = {ticker: p / start["close_usd"][ticker] - 1 for ticker, p in prices.items()}
            returns["CASH"] = Decimal(0)
            intervals.append({
                "start_date": start["date"], "end_date": day,
                "asset_returns": returns, "portfolio_return": nav / start["nav_usd"] - 1,
                "opening_weights": {ticker: v / start["nav_usd"] for ticker, v in start["values_usd"].items()},
            })
        valuations.append({"date": day, "close_usd": prices, "values_usd": values, "nav_usd": nav,
                           "csv_sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    return {"valuations": valuations, "intervals": intervals, "cash_usd": cash,
            "cumulative_return": valuations[-1]["nav_usd"] / valuations[0]["nav_usd"] - 1}


def check(reviews, response):
    reference = calculate(reviews)
    if "sources" in response:
        for source in response["sources"]:
            path = reviews / Path(source["path"]).name
            if hashlib.sha256(path.read_bytes()).hexdigest() != source["sha256"]:
                raise ValueError("Archived file changed: " + path.name)
    ledger = response.get("setup", {}).get("ledger", [])
    response = response.get("research_inputs", response)
    r = response.get("data", response)
    unsigned = {k: v for k, v in r.items() if k != "input_sha256"}
    canonical = json.dumps(unsigned, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if hashlib.sha256(canonical).hexdigest() != r["input_sha256"]:
        raise ValueError("Source hash does not match the archived response")
    if r["origin"] != "sample" or not r["dataset"] or r["benchmark_returns"] is not None:
        raise ValueError("Expected the original Sample with available price research inputs and no selected benchmark")
    if len(r["intervals"]) != 2 or len(r["report_returns"] or []) != 2 or len(r["windows"]) != 1:
        raise ValueError("Two dated return intervals required")
    if len(set(r["source_transaction_ids"])) != 5:
        raise ValueError("Expected the five original ledger records")
    if ledger and r["source_transaction_ids"] != [row["id"] for row in ledger]:
        raise ValueError("Transaction IDs differ from the frozen ledger")
    matrix = r["dataset"]
    if matrix["return_basis"] != "price_return" or matrix["base_currency"] != "USD" or len(matrix["observations"]) != 2:
        raise ValueError("Expected two unadjusted USD price intervals")

    def compare(label, actual, target, tol):
        if actual is None or abs(Decimal(str(actual)) - target) > Decimal(tol):
            raise ValueError(f"{label} differs: {actual} vs {target}")

    sources = {(x["date"], x["ticker"]): x for x in r["price_sources"]}
    if len(sources) != 12 or len(r["price_sources"]) != 12:
        raise ValueError("Twelve unique source rows required")
    for day in DATES:
        path = reviews / ("example-portfolio-closes-" + day.replace("-", "") + ".csv")
        for price in csv.DictReader(path.read_text().splitlines()):
            saved = sources[day, price["ticker"]]
            compare("stored close", saved["price"], Decimal(price["price"]), "0")
            if (saved["currency"], saved["provider"], saved["provider_symbol"], saved["source_url"], saved["price_type"]) != (
                price["currency"], price["provider_name"], price["provider_symbol"], price["source_url"], price["price_type"]
            ):
                raise ValueError("Quote source, listing, currency or attribution changed")
            if datetime.fromisoformat(saved["source_timestamp"]) != datetime.fromisoformat(price["source_timestamp"]):
                raise ValueError("Quote session timestamp changed")
            if datetime.fromisoformat(saved["observed_at"]) > datetime.fromisoformat(r["known_at"]):
                raise ValueError("Quote was observed after the selected cutoff")
    for i, (item, expected) in enumerate(zip(r["intervals"], reference["intervals"])):
        if (item["start_date"], item["end_date"], item["knowledge_basis"]) != (
            expected["start_date"], expected["end_date"], "retrospective"
        ):
            raise ValueError("Unexpected dates or availability basis")
        if (item["membership_basis"] != "reconciled_opening_snapshot" or item["nav_basis"] != "reconciled_snapshots"
                or item["opening_activity_count"] != 5 or item["closing_activity_count"] != 5
                or item["interval_transaction_ids"] or item["source_transaction_ids"]):
            raise ValueError("The interval does not reconcile to five preceding records with no new activity")
        asset_map = {a["key"]: a["ticker"] if a["company_id"] is not None else a["key"] for a in item["opening_assets"]}
        if set(asset_map.values()) != TICKERS | {"CASH"}:
            raise ValueError("Missing cash or unexpected security in opening book")
        for asset in item["opening_assets"]:
            compare("opening weight", asset["weight"], expected["opening_weights"][asset_map[asset["key"]]], "0.0000000001")
        for key, value in item["asset_returns"].items():
            compare("asset return", value, expected["asset_returns"][asset_map[key]], "0.0000000001")
            compare("matrix return", matrix["observations"][i]["returns"][key], expected["asset_returns"][asset_map[key]], "0.0000000001")
        if set(item["asset_returns"]) != set(asset_map) or set(matrix["observations"][i]["returns"]) != set(asset_map):
            raise ValueError("Asset return series differs from the opening membership")
        if i == 0:
            if set(r["windows"][0]["opening_weights"]) != set(asset_map):
                raise ValueError("Window weights have incomplete membership")
            for key, value in r["windows"][0]["opening_weights"].items():
                compare("window weight", value, expected["opening_weights"][asset_map[key]], "0.0000000001")
        for name in ("net_external_flow", "fees_base", "dividends_base", "taxes_base"):
            compare(name, item[name], Decimal(0), "0")
        for name in ("opening_cash_base", "closing_cash_base"):
            compare(name, item[name], reference["cash_usd"], "0")
        compare("NAV start", item["start_nav"], reference["valuations"][i]["nav_usd"], "0.000001")
        compare("NAV end", item["end_nav"], reference["valuations"][i + 1]["nav_usd"], "0.000001")
        compare("portfolio return", item["portfolio_return"], expected["portfolio_return"], "0.0000000001")
        compare("reported return", r["report_returns"][i]["return_decimal"], expected["portfolio_return"], "0.0000000001")
    return reference


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviews", type=Path, default=Path(__file__).resolve().parents[2] / "data" / "reviews")
    parser.add_argument("--response", type=Path, help="Verify an exported historical inputs response")
    args = parser.parse_args()
    result = check(args.reviews, json.loads(args.response.read_text())) if args.response else calculate(args.reviews)
    print(json.dumps(result, default=str, indent=2))
