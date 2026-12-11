import { Panel } from "@/components/page";
import { formatCurrency, formatDataLabel, formatNumber } from "@/lib/formatting";
import type { PortfolioSnapshot, PortfolioValuation, PortfolioValuationHolding } from "@/lib/api/portfolio";
import { savedSnapshotPrices } from "@/lib/portfolio-replay";
import { portfolioPriceDateLabel } from "@/lib/market-price-provenance";

type PriceEvidence = Pick<PortfolioValuationHolding, "ticker" | "market_price" | "market_price_as_of" | "market_price_provider" | "market_price_id" | "market_price_date_basis">;

function PriceRows({ rows }: { rows: PriceEvidence[] }) {
  return rows.length ? <details>
    <summary>Price observations ({rows.length})</summary>
    <ul>{rows.map((row, index) => <li key={row.ticker + "-" + index}>
      <strong>{row.ticker}</strong> · {row.market_price == null ? "Price unavailable" : formatNumber(row.market_price, 6)}
      {" · "}{row.market_price_as_of ? <>{row.market_price_as_of} · {portfolioPriceDateLabel(row.market_price_date_basis)}</> : "Date unavailable"}
      {row.market_price_provider && <> · {formatDataLabel(row.market_price_provider)}</>}
      {row.market_price_id != null && <> · #{row.market_price_id}</>}
    </li>)}</ul>
  </details> : <p className="muted">Individual price observations are unavailable.</p>;
}

export function PeriodEndValues({ endDate, snapshot, replay, replayFailed, baseCurrency }: {
  endDate: string; snapshot?: PortfolioSnapshot; replay: PortfolioValuation | null; replayFailed: boolean; baseCurrency: string;
}) {
  return <Panel title="Period-end values">
    <p>Period returns use the saved snapshot. Dated replay reconstructs recorded activity with eligible daily prices on or before {endDate}.</p>
    <div className="metric-grid">
      <section aria-label="Saved snapshot value">
        <h3>Saved snapshot · {endDate}</h3>
        <p><strong>{snapshot?.total_portfolio_value == null ? "Not available" : formatCurrency(snapshot.total_portfolio_value, snapshot.base_currency || baseCurrency)}</strong></p>
        {snapshot ? <PriceRows rows={savedSnapshotPrices(snapshot)} /> : <p>No snapshot was saved on this date.</p>}
      </section>
      <section aria-label="Dated replay value">
        <h3>Dated replay · {endDate}</h3>
        <p><strong>{replay?.total_portfolio_value == null ? "Not available" : formatCurrency(replay.total_portfolio_value, replay.base_currency)}</strong></p>
        {replayFailed ? <p role="alert">The dated replay could not be loaded.</p> : replay && <>
          <PriceRows rows={replay.holdings} />
          {replay.replay_basis?.blockers.map(reason => <p key={reason} className="basis-note">{formatDataLabel(reason)}</p>)}
        </>}
      </section>
    </div>
  </Panel>;
}
