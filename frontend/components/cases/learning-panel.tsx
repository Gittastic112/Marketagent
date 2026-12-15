"use client";
import {useState} from "react";
import {CaseForm,Field,Select,number,text,type EditProps} from "./case-form";
import type {Scores,Snapshot} from "@/lib/api/cases";

const show=(n?:number|string|null)=>n==null?"Unknown":Number(n).toLocaleString(undefined,{maximumFractionDigits:6});

function Scorecard({scores}:{scores:Scores}){
  return <>
    <p>{scores.count} distinct results · {scores.better} closer than an unchanged baseline · {scores.intervals?scores.inside+" of "+scores.intervals+" within the forecast interval":"Interval coverage unavailable"}</p>
    {scores.rows.map((s,i)=><article key={i}>
      <strong>Claim #{s.claim} · {s.metric} · {s.end??"Period unset"} · {s.unit}</strong>
      <p>Target {show(s.target)} · {s.horizon!=null?s.horizon+" days":"Horizon unknown"}</p>
      {s.first&&<p>{s.first.claim} · First {show(s.first.value)} · {s.first.published} · {s.first.key} · Latest {show(s.latest?.value)} · {s.latest?.key}</p>}
      {s.hold?<p>Unscored · {s.hold}</p>:<p>Forecast minus actual {show(s.error)} · Absolute error {show(s.absolute_error)} · Unchanged baseline error {show(s.baseline_error)} · Interval {s.covered==null?"unset":s.covered?"covered":"missed"}</p>}
    </article>)}
  </>;
}

function Review({data}:{data:Snapshot}){
  const result=data.performance as {net:number|null;gross:number|null;residual:number|null;return_pct:number|null;
    relative_points:number|null;hold:string|null;gaps:string[]};
  const outcome=data.outcome as {currency:string}|null;
  return <>
    <h3>{String(data.basis)} · {String(data.start)} to {String(data.on)}</h3>
    <p>Original view · {String(data.original)}</p>
    <p>Reasoning {String(data.assessment)} · {String(data.reasoning)}</p>
    {result.hold?<p>{result.hold}</p>:<>
      <p>{outcome?.currency} · Gross change {show(result.gross)} · Net change {show(result.net)} · Unexplained price change {show(result.residual)}</p>
      <p>Return % {show(result.return_pct)} · Relative percentage points {show(result.relative_points)}</p></>}
    {result.gaps.map(g=><p key={g}>{g}</p>)}
    <strong>Lesson · {String(data.lesson)}</strong>
    <Scorecard scores={data.forecast_scores as Scores}/>
  </>;
}

const fields=[["opening","Opening value"],["ending","Closing value"],["flows","Net contributions"],["distributions","Income paid out"],
  ["costs","Costs paid separately"],["operating","Operating change"],["repricing","Repricing"],["benchmark_return","Benchmark total return %"]];

export function LearningPanel(props:EditProps&{today:string}){
  const {item,today}=props;
  const [decision,setDecision]=useState("");
  const [include,setInclude]=useState(false);
  const decisions=item.history.filter(d=>d.kind==="decision").reverse();
  const selected=decisions.find(d=>String(d.revision)===decision);
  return <details>
    <summary>Review outcomes · {item.scores.count} scored</summary>
    <h3>Business predictions</h3>
    <p>First comparable formal disclosure against the original target. Related reports count once. Changes in price are separate.</p>
    <Scorecard scores={item.scores}/>
    <h3>Review a decision</h3>
    {decisions.length?<CaseForm {...props} label="checkpoint" render={data=><Review data={data}/>} build={f=>({
      kind:"checkpoint",decision:Number(decision),on:text(f,"on"),assessment:text(f,"assessment"),
      reasoning:text(f,"reasoning"),lesson:text(f,"lesson"),outcome:include?{currency:text(f,"currency"),source:text(f,"source"),
        benchmark:text(f,"benchmark"),...Object.fromEntries(fields.map(([key])=>[key,number(f,key)]))}:null
    })}>
      <label className="field">Decision to review<select required value={decision} onChange={e=>setDecision(e.target.value)}>
        <option value="">Choose…</option>{decisions.map(d=><option key={d.revision} value={d.revision}>#{d.revision} · {d.choice} · {d.recorded.slice(0,10)}</option>)}
      </select></label>
      {selected&&<p>Original reasoning · {selected.reason}</p>}
      <Field name="on" type="date" label="Checkpoint date" value={today} min={selected?.recorded.slice(0,10)} max={today}/>
      <Select name="assessment" label="Business evidence" options={[["supported","Supported"],["weakened","Weakened"],["mixed","Mixed"],["uncertain","Uncertain"]]}/>
      <Field name="reasoning" label="What changed in the evidence?"/>
      <Field name="lesson" label="One lesson for next time"/>
      <label><input type="checkbox" className="case-toggle" checked={include} onChange={e=>setInclude(e.target.checked)}/> Add a financial outcome</label>
      {include&&<>
        <p>Use cumulative amounts since the original decision in one currency. Exclude separately entered payouts and costs from closing value. Leave unsupported components blank. Passes and watches are hypothetical.</p>
        <div className="case-grid">
          <Field label="Outcome currency" name="currency" value={item.current.portfolio?.base_currency??item.current.listing?.currency??undefined}/>
          <Field label="Outcome source and basis" name="source"/>
          {fields.map(([key,label],i)=><Field key={key} name={key} label={label} type="number" optional={i>=4}/>)}
          <Field name="benchmark" label="Benchmark and period basis" optional/>
        </div>
      </>}
    </CaseForm>:<p>Save a decision first.</p>}
    {item.history.filter(d=>d.kind==="checkpoint").reverse().map(d=><details key={d.revision}>
      <summary>Checkpoint #{d.revision} · {String(d.on)} · {String(d.assessment)}</summary>
      <Review data={d}/><details><summary>Inputs and receipts</summary><pre>{JSON.stringify(d,null,2)}</pre></details>
    </details>)}
    <h3>Was the research useful?</h3>
    <p>Use <a href="/daily-brief">Daily Brief</a> to review optional ratings, corrections and ranking comparisons. Financial outcomes never train the relevance model.</p>
  </details>;
}
