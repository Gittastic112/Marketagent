import { ErrorState, PageHeader, Panel } from "@/components/page";
import { serverFetchApiResponse } from "@/lib/server-api";
import { DataStateNotices } from "@/components/ui/data-states";
import { RegimeInputForm } from "@/components/portfolio/RegimeInputForm";
import { FredMacroRegimePanel } from "@/components/portfolio/fred-macro-regime-panel";
import type { MarketRegimeMacroProviderRead, MarketRegimeScoreRead } from "@/lib/api";
import Link from "next/link";
import { MarketActivityPanel } from "@/components/portfolio/market-activity";
import type { MarketActivity } from "@/lib/api/market-activity";
import { sourceLink } from "@/lib/source-link";

export const dynamic = "force-dynamic";

export default async function MarketRegimePage({searchParams}: {searchParams:Promise<{as_of?:string}>}) {
  const { as_of: asOf } = await searchParams;
  const dateControl = <form method="get" className="form-grid">
    <label>Market context as of<input type="date" name="as_of" defaultValue={asOf} required /></label>
    <button type="submit">View dated market context</button>
    {asOf && <Link href="/portfolio/regime">Return to current market context</Link>}
  </form>;
  try {
    const [regimeRes, macroProviderRes, activityRes] = await Promise.all([
      serverFetchApiResponse<MarketRegimeScoreRead>(asOf ? `/market-regime/current?as_of=${encodeURIComponent(asOf)}` : "/market-regime/current"),
      asOf ? null : serverFetchApiResponse<MarketRegimeMacroProviderRead>("/market-regime/providers/fred/macro/preview"),
      serverFetchApiResponse<MarketActivity>(asOf ? `/market-regime/activity?as_of=${encodeURIComponent(asOf)}` : "/market-regime/activity"),
    ]);
    const score = regimeRes.data;
    if (!score) {
      return (
        <>
          <PageHeader eyebrow="Portfolio" title="Market Regime" />
          {dateControl}
          <DataStateNotices metas={[regimeRes.meta]} unavailableMessage="Market Regime is unavailable. No score is being shown." />
          <ErrorState message="Could not load Market Regime data." />
        </>
      );
    }

    return (
      <>
        <PageHeader
          eyebrow="Portfolio"
          title="Market Regime"
          status="Macro & Liquidity conditions"
          description="Automatic options, liquidity, volume and breadth feeds are not available yet for the weighted score. It uses dated inputs and stored FRED observations when available."
          badge={<span className="badge badge-outline">{score.mode}</span>}
        />

        {dateControl}
        {asOf && <p>Market context as of {score.score_date}. Missing historical inputs stay excluded.</p>}
        <DataStateNotices
          metas={[regimeRes.meta]}
          mockMessage="Market Regime data is simulated or incomplete. Please provide metric inputs."
        />

        <MarketActivityPanel key={score.score_date} cutoff={score.score_date}
          report={["success", "partial"].includes(activityRes.meta.status) ? activityRes.data : null} />

        <div className="regime-layout">

          {/* Left Column: Readiness Score */}
          <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
            <Panel title="Market context score">
              <div style={{ display: "flex", flexDirection: "column", alignItems: "center", padding: "2rem 0" }}>
                <div style={{
                  width: "140px",
                  height: "140px",
                  borderRadius: "50%",
                  border: "12px solid var(--warning)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontSize: "3rem",
                  fontWeight: 700,
                  color: "var(--text-primary)"
                }}>
                  {score.calculation_status === "blocked" ? "N/A" : Math.round(score.overall_score)}
                </div>
                <div style={{ marginTop: "1rem", fontWeight: 600, color: "var(--warning)", fontSize: "1.2rem" }}>
                  {score.mode}
                </div>
                <p style={{ textAlign: "center", color: "var(--text-secondary)", fontSize: "0.9rem", marginTop: "0.5rem" }}>
                  Confidence: {score.confidence}
                </p>
              </div>
            </Panel>

          <Panel title="Regime Data State">
             <div className="brief-list">
               <div className="brief-item">
                 <strong>Mode:</strong> <span>{score.mode}</span>
               </div>
               <div className="brief-item">
                 <strong>Confidence:</strong> <span>{score.confidence}</span>
               </div>
               <div className="brief-item">
                 <strong>Provider-backed modules:</strong> <span>{score.live_modules.length > 0 ? score.live_modules.join(", ") : "None"}</span>
               </div>
               <div className="brief-item">
                 <strong>Manual modules:</strong> <span>{score.manual_modules.length > 0 ? score.manual_modules.join(", ") : "None"}</span>
               </div>
             </div>
          </Panel>
        </div>

        {/* Right Column: Drivers & Evidence */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>

          <Panel title="Market Drivers (Modules)">
             <div className="table-wrap">
               <table>
                 <thead>
                   <tr>
                     <th>Metric Module</th>
                     <th>Weight</th>
                     <th>Value</th>
                   </tr>
                 </thead>
                 <tbody>
                   <tr>
                     <td>Options</td>
                     <td>30%</td>
                     <td>{score.options_score !== null ? score.options_score.toFixed(2) : <span style={{color: 'var(--warning)'}}>Missing</span>}</td>
                   </tr>
                   <tr>
                     <td>Liquidity</td>
                     <td>25%</td>
                     <td>{score.liquidity_score !== null ? score.liquidity_score.toFixed(2) : <span style={{color: 'var(--warning)'}}>Missing</span>}</td>
                   </tr>
                   <tr>
                     <td>Volume</td>
                     <td>15%</td>
                     <td>{score.volume_score !== null ? score.volume_score.toFixed(2) : <span style={{color: 'var(--warning)'}}>Missing</span>}</td>
                   </tr>
                   <tr>
                     <td>Breadth</td>
                     <td>15%</td>
                     <td>{score.breadth_score !== null ? score.breadth_score.toFixed(2) : <span style={{color: 'var(--warning)'}}>Missing</span>}</td>
                   </tr>
                   <tr>
                     <td>Macro</td>
                     <td>15%</td>
                     <td>{score.macro_score !== null ? score.macro_score.toFixed(2) : <span style={{color: 'var(--warning)'}}>Missing</span>}</td>
                   </tr>
                 </tbody>
               </table>
             </div>
             {score.warnings && score.warnings.map((w: string, i: number) => (
               <div key={i} style={{ color: "var(--warning)", fontSize: "0.85rem", marginTop: "1rem" }}>
                 ⚠️ {w}
               </div>
             ))}
             <div style={{ color: "var(--text-secondary)", fontSize: "0.85rem", marginTop: "1rem" }}>
               Calculation: {score.formula}
             </div>
             {score.blockers.map((blocker) => (
               <div key={blocker} style={{ color: "var(--danger)", fontSize: "0.85rem", marginTop: "0.5rem" }}>Blocked: {blocker}</div>
             ))}
          </Panel>

          <Panel title="Input Evidence & Freshness">
            {score.input_sources.length === 0 ? (
              <p style={{ color: "var(--text-secondary)" }}>No regime inputs are recorded.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Module</th><th>Type</th><th>Source</th><th>Record</th><th>As Of</th><th>Freshness</th><th>Method</th></tr></thead>
                  <tbody>
                    {score.input_sources.map((source) => (
                      <tr key={source.input_id}>
                        <td>{source.metric_name}</td>
                        <td>{source.claim_type}</td>
                        <td>{sourceLink(source.source_url) ? <a href={source.source_url!} rel="noreferrer" target="_blank">{source.source_name}</a> : source.source_name}</td>
                        <td>{source.source_record_id ? `${source.source_record_type} #${source.source_record_id}` : source.evidence_state.replaceAll("_", " ")}</td>
                        <td>{source.as_of_date}</td>
                        <td>{source.age_days} days old, limit {source.freshness_threshold_days}</td>
                        <td>{source.methodology}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>

          {!asOf && <Panel title="Submit Metric Data">
             <RegimeInputForm />
          </Panel>}

          {macroProviderRes && <FredMacroRegimePanel
            meta={macroProviderRes.meta}
            preview={macroProviderRes.data}
          />}
        </div>
      </div>
    </>
  );
  } catch (error: any) {
    return (
      <>
        <PageHeader eyebrow="Portfolio" title="Market Regime" />
        {dateControl}
        <ErrorState message={`Could not load Market Regime data. ${error?.message || error}`} />
      </>
    );
  }
}
