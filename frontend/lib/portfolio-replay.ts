import type { PortfolioSnapshot, PortfolioValuationHolding } from "./api/portfolio";

/** Older snapshots can have a total without the individual price observations. */
export function savedSnapshotPrices(snapshot: Pick<PortfolioSnapshot, "payload_json"> | undefined) {
  const holdings = snapshot?.payload_json?.holdings;
  if (!Array.isArray(holdings)) return [];
  return holdings.flatMap((row: unknown) => {
    if (!row || typeof row !== "object" || !("ticker" in row) || typeof row.ticker !== "string") return [];
    const basis = "market_price_date_basis" in row ? row.market_price_date_basis : null;
    const dateBasis: PortfolioValuationHolding["market_price_date_basis"] =
      basis === "daily_observation" || basis === "provider_timestamp" || basis === "stored_date_only" ? basis : null;
    return [{
      ticker: row.ticker,
      market_price: "market_price" in row && typeof row.market_price === "number" && Number.isFinite(row.market_price) ? row.market_price : null,
      market_price_id: "market_price_id" in row && typeof row.market_price_id === "number" ? row.market_price_id : null,
      market_price_as_of: "market_price_as_of" in row && typeof row.market_price_as_of === "string" ? row.market_price_as_of : null,
      market_price_date_basis: dateBasis,
      market_price_provider: "market_price_provider" in row && typeof row.market_price_provider === "string" ? row.market_price_provider : null,
    }];
  });
}

export function snapshotReplayLabel(snapshot: Pick<PortfolioSnapshot, "payload_json">): string {
  const basis = snapshot.payload_json?.replay_basis;
  if (!basis || typeof basis !== "object" || !("method" in basis) || basis.method !== "recorded-portfolio-replay-v1") {
    return "Legacy history: replay unverified";
  }
  if ("status" in basis && basis.status === "complete" && "input_sha256" in basis && basis.input_sha256
    && "source_transaction_ids" in basis && Array.isArray(basis.source_transaction_ids) && basis.source_transaction_ids.length > 0) {
    return "Recorded activity reconciled";
  }
  return "Incomplete recorded history";
}
