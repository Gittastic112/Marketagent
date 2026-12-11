"use client";

import Link from "next/link";
import {useEffect,useState,type CSSProperties} from "react";
import type {DcfAssumptionSet,ValuationModel} from "@/lib/api/valuation";
import type {ValuationVersionReceipt} from "@/lib/api/valuation-preview";
import {buildValuationOutputState,outputMoney} from "@/lib/valuation-output-state";
import {ModelSourcePane} from "./model-source-pane";
import {PublishedPeerComparison} from "./published-peer-comparison";

const layoutKey = "marketagent:model-research-widths:v1";
function WorkspacePanes({model,version,receipt}:{model:ValuationModel;version:DcfAssumptionSet;receipt?:ValuationVersionReceipt}) {
  const [widths,setWidths] = useState([30,50]);
  useEffect(() => {
    try {
      const saved:unknown = JSON.parse(localStorage.getItem(layoutKey) ?? "null");
      if (Array.isArray(saved) && saved.length === 2 && saved.every(v => Number.isInteger(v) && v>=20 && v<=65)) setWidths(saved);
    } catch { /* Default layout remains usable in private browsing. */ }
  },[]);
  function resize(index:number,value:number) {
    const next = [...widths];
    next[index] = value;
    setWidths(next);
    try {localStorage.setItem(layoutKey,JSON.stringify(next));} catch { /* Resizing still applies to the open page. */ }
  }
  const state = buildValuationOutputState(version,model.model_type);
  const style = {"--model-width":widths[0]+"fr","--peer-width":((100-widths[0])*widths[1]/100)+"fr",
    "--source-width":((100-widths[0])*(100-widths[1])/100)+"fr"} as CSSProperties;
  return <>
    <div className="model-pane-sizes">
      <label>Model pane width<input type="range" min={20} max={65} value={widths[0]} onChange={e => resize(0,Number(e.target.value))}/></label>
      <label>Peer share of remaining width<input type="range" min={20} max={65} value={widths[1]} onChange={e => resize(1,Number(e.target.value))}/></label>
    </div>
    <div className="model-research-panes" style={style}>
      <section aria-label="Selected model version"><h3>{model.name}</h3>
        <dl><dt>Saved model</dt><dd>#{model.id} · assumption set #{version.id}</dd>
          <dt>Valuation date</dt><dd>{receipt?.valuation_date ?? "Unavailable"}</dd>
          <dt>Value per share · Estimate</dt><dd>{outputMoney(state.output?.intrinsic_value_per_share,state)}</dd>
          <dt>Reason for version</dt><dd>{receipt?.reason ?? "Unavailable"}</dd></dl>
        {state.reasons.map(reason => <p key={reason}>{reason}</p>)}
      </section>
      <section aria-label="Saved model peer comparison"><h3>Peer comparison</h3>
        <PublishedPeerComparison modelId={model.id} assumptionSetId={version.id}/>
        <Link href={`/companies/${model.company_id}/valuation/peers`}>Open company peer sets</Link>
      </section>
      <ModelSourcePane companyId={model.company_id} receipt={receipt}/>
    </div>
  </>;
}

export function ModelResearchWorkspace(props:{model:ValuationModel;version:DcfAssumptionSet;receipt?:ValuationVersionReceipt}) {
  const [opened,setOpened] = useState(false);
  return <details className="panel panel-content model-research-workspace" onToggle={e => setOpened(e.currentTarget.open)}>
    <summary>Compare saved model, peers and sources</summary>
    {opened && <WorkspacePanes key={props.version.id} {...props}/>}
  </details>;
}
