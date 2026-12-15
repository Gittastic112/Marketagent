import {useState} from "react";
import {CaseForm,Field,Select,Sources,type EditProps,number,text,Details} from "./case-form";
import type {Entry} from "@/lib/api/cases";

export function activeClaims(history:Entry[]){
  const removed=new Set(history.filter(r=>r.kind==="claim").map(r=>r.supersedes));
  return history.filter(r=>r.kind==="claim"&&!removed.has(r.revision));
}
export function ClaimPanel(props:EditProps){
  const {item,desk}=props;
  const [key,setKey]=useState("");
  const basis=desk?.evidence.find(c=>c.key===key);
  const claims=activeClaims(item.history);
  return <details><summary>Business and claims · {claims.length} active</summary>
    <p>State a testable view. A forecast miss alone cannot disprove a business claim.</p>
    <div className="case-grid"><section><h2>Define a test</h2>
      <CaseForm {...props} label="claim" build={f=>({
        kind:"claim",supersedes:number(f,"supersedes"),low:number(f,"low"),high:number(f,"high"),target:number(f,"target"),
        ...Object.fromEntries(["business","thesis","counter","alternative","peers","driver","metric","period","unit","expires","implied",
          "support","contrary","inconclusive","baseline","comparison","segment"].map(k=>[k,text(f,k)]))
      })} render={d=><p>{String(d.thesis)} · {String(d.baseline_value)} → {String(d.target)} {String(d.unit)} · {String(d.independent_groups)} source groups</p>}>
        <Select name="supersedes" label="Revise a claim (optional)" optional options={claims.map(c=>[String(c.revision),String(c.thesis)])}/>
        <Field name="business" label="How does the business earn money?"/>
        <Field name="segment" label="Segment or division (optional)" optional/>
        <Field name="peers" label="Peers included, excluded and why"/>
        <Field name="thesis" label="My view"/>
        <Field name="alternative" label="Competing explanation"/>
        <Field name="implied" label="Inferred price expectation (optional)" optional/>
        <Select name="driver" label="Business driver" options={["revenue","cost","reinvestment","competition","tax","dilution"].map(x=>[x,x])}/>
        <Sources name="baseline" onPick={setKey} label="Baseline disclosure" desk={desk} facts/>
        <Sources name="comparison" label="Earlier comparable period (optional)" desk={desk} facts optional/>
        <Field key={"metric"+key} value={basis?.metric} name="metric" label="Metric code"/><Field key={"unit"+key} value={basis?.unit} name="unit" label="Exact reporting unit"/>
        <Select key={"period"+key} value={basis?.period} name="period" label="Reporting period" options={[["annual","Annual"],["quarterly","Quarterly"],["six_months","Six months"],["nine_months","Nine months"]]}/>
        <Field name="target" label="Predicted value" type="number"/>
        <Field name="low" label="Lower bound (optional)" type="number" optional/>
        <Field name="high" label="Upper bound (optional)" type="number" optional/>
        <Field name="expires" type="date" label="Test expiry"/>
        <Field name="counter" label="What would disprove the claim?"/>
        <Sources desk={desk} name="support" label="Supporting passage" optional/>
        <Sources desk={desk} name="contrary" label="Contrary passage" optional/>
        <Sources desk={desk} name="inconclusive" label="Inconclusive passage" optional/>
      </CaseForm></section>
      <section><h2>Evidence and objections</h2>
        <p>Guidance and consensus unavailable unless separately documented. Repeated passages share a group.</p>
        {item.history.filter(h=>h.kind==="claim").reverse().map(c=><article key={c.revision}>
          <strong>#{c.revision} · {claims.includes(c)?"Active":"Superseded"} · {String(c.thesis)}</strong>
          {item.claim_changes.some(x=>x.revision===c.revision)&&<p role="alert">Source changed or unavailable. Recheck this claim.</p>}
          <p>{String(c.business)} · {String(c.segment??"Company")} · {String(c.driver)}</p>
          <p>{String(c.metric)} · FY{String(c.fiscal_year)} · {String(c.baseline_value)} → {String(c.target)} {String(c.unit)} · {String(c.expires)}</p>
          <p>Alternative · {String(c.alternative)} · Counterevidence test · {String(c.counter)}</p>
          <p>Inferred expectation · {String(c.implied??"Unavailable")} · Peer basis · {String(c.peers)}</p>
          {(!c.support||!c.contrary)&&<p>Evidence incomplete. Check both sides.</p>}
          <Details data={c} company={item.company_id}/>
        </article>)}
      </section></div>
  </details>;
}
