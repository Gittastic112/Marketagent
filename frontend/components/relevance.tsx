"use client";

import {useEffect,useRef,useState,useTransition} from "react";
import {useRouter} from "next/navigation";
import type {BriefFocus} from "@/lib/api/daily-brief";
import {recordRelevance,type RelevanceDecision,type AttentionEvaluation,type RankingComparison} from "@/lib/api/relevance";

const label=(v:string)=>v.replaceAll("_"," ");
const style="rounded-md border bg-background px-2 py-1 text-xs disabled:opacity-50";

export function RateEvent({eventId,alertId,decision,portfolio,exposure}:{eventId:number;alertId?:number;
    decision?:RelevanceDecision;portfolio?:string;exposure?:number}) {
  const [saving,setSaving]=useState(false);
  const [notice,setNotice]=useState("");
  const guard=useRef(false);
  const [pending,start]=useTransition();
  const router=useRouter();
  async function rate(action:string){
    if(guard.current||pending)return;
    guard.current=true;setSaving(true);
    try {
      await recordRelevance({action,event_id:eventId,alert_id:alertId,portfolio_id:portfolio?Number(portfolio):undefined,exposure_id:exposure});
      setNotice(action==="withdraw"?"Rating withdrawn.":"Recorded locally.");
      start(()=>router.refresh());
    } catch {setNotice("Rating unavailable. Refresh and retry.");}
    finally {guard.current=false;setSaving(false);}
  }
  return <fieldset aria-label="Event relevance" className="my-2 text-xs" disabled={saving||pending}>
    {decision?.rating && <p>Latest · {label(decision.rating)} · {decision.rated_at?.slice(0,10)}</p>}
    <div className="flex gap-1 flex-wrap mt-1">
      {["useful","not_useful","duplicate","wrong_source","withdraw"].map(action=>
        <button className={style} key={action} type="button" aria-pressed={decision?.rating===action}
          onClick={()=>rate(action)}>{action==="withdraw"?"Undo rating":label(action)}</button>)}
    </div>
    <span role="status">{notice}</span>
  </fieldset>;
}

function Comparison({review,portfolio}:{review:RankingComparison;portfolio?:string}) {
  const [showAll,setShowAll]=useState(false);
  const [notice,setNotice]=useState("");
  const next=review.items.find(item=>!item.judged);
  return <details className="space-y-2 rounded-md border p-3">
    <summary className="cursor-pointer">Comparison from {review.cutoff.slice(0,10)} · {review.remaining} of {review.items.length} remaining</summary>
    <p>Randomized order · expires {new Date(review.expires).toLocaleString()}. Judge usefulness independently.
      A correction or an unanswered item leaves this set unscored.</p>
    <button className={style} type="button" onClick={async()=>{
      try{
        await recordRelevance({action:"assisted",exposure_id:review.id,portfolio_id:portfolio?Number(portfolio):undefined});
        window.location.reload();
      }catch{setNotice("Could not exclude trial. Retry.")}
    }}>Exclude this assisted trial</button>
    <p>Excludes this comparison and linked ratings from learning and qualification. This cannot be undone.</p>
    {notice&&<p role="alert">{notice}</p>}
    <button className={style} type="button" onClick={()=>setShowAll(!showAll)}>
      {showAll?"Return to next item":"Show all and edit ratings"}
    </button>
    {!next && <p role="status">All judgments recorded. You can still correct them before expiry.</p>}
    {(showAll?review.items:next?[next]:[]).map(item=><article key={item.id} className="border-t py-2 break-words">
      <a href={item.href} target="_blank" rel="noopener noreferrer" className="underline">{item.ticker} · {item.title} ↗</a>
      <RateEvent eventId={item.id} exposure={review.id} portfolio={portfolio} decision={item}/>
    </article>)}
  </details>;
}

export function LearningPanel({report,portfolio,visible}:{report:BriefFocus;portfolio?:string;visible:number[]}) {
  const stats=report.evaluation as unknown as AttentionEvaluation;
  const router=useRouter();
  const [error,setError]=useState("");
  const [loaded,setLoaded]=useState<{key:string;rows:RankingComparison[]}|null>(null);
  const [pending,start]=useTransition();
  const ids=visible.join(",");
  const key=[portfolio,report.as_of,ids].join(":");
  const comparisons=loaded?.key===key?loaded.rows:stats.comparisons??[];
  useEffect(()=>{
    let valid=true;
    setError("");
    if(!ids) return;
    recordRelevance({action:"expose",portfolio_id:portfolio?Number(portfolio):undefined,shown:ids.split(",").map(Number)})
      .then(result=>{if(valid)setLoaded({key,rows:result.comparisons??[]});})
      .catch(()=>{if(valid)setError("Display could not be recorded. This comparison is ineligible.");});
    return ()=>{valid=false;};
  },[ids,portfolio,key]);
  async function setOrder(action:string) {
    setError("");
    try {
      await recordRelevance({action});
      start(()=>router.refresh());
    } catch {setError("Order unchanged. Refresh and check eligibility.");}
  }
  const losses=[...new Set([...(stats.current_miss_ids??[]),...(stats.miss_ids??[])])];
  return <details className="my-2 space-y-2">
    <summary className="cursor-pointer">{report.personalized?"Personalized order":"Standard order"} · {report.training_count} rated events</summary>
    <p>Local relevance only · {report.method} · {stats.feature_version}. Uses the last explicit decision per event in 180 days, up to 500 per source group. Only useful and not useful train the model.</p>
    <p>Duplicate, wrong source and false positive flag corrections. Undo withdraws the rating. No rating is neutral. Financial review and priority scores stay unchanged.</p>
    <p>Mock Data labels · {report.mock_training_count}. Eligible after holding out related stories · {stats.fitting_count??0}. {stats.reason}</p>
    <p>{stats.days??0} complete genuine days · {stats.judged??0} events · {stats.incomplete??0} incomplete days · {stats.missing??0} missing judgments · {stats.protected_misses??0} protected misses.</p>
    <p>{stats.assisted??0} assisted trials excluded · {stats.sparse??0} displays with fewer than six independent training examples.
      Corrections count changed or withdrawn ratings and source flags among reviewed top-five items. Missing feedback is unknown. No investment return is inferred.</p>
    {stats.needed && <div className="rounded-md border p-3 space-y-1">
      <strong>Before personal ranking can qualify</strong>
      <p>{stats.needed.days} more complete days · {stats.needed.events} more distinct events.
        Within that total, at least {stats.needed.useful} more useful and {stats.needed.not_useful} more not useful.</p>
      <p>Rate honestly. There is no target mix for a single day. The model must still beat both alternatives with no lost protected items.</p>
      {!!stats.invalidated && <p>{stats.invalidated} comparison sets excluded because scope or evidence changed.</p>}
    </div>}
    {comparisons.map(row=><Comparison key={row.id} review={row} portfolio={portfolio}/>)}
    {!comparisons.length && <p>No randomized comparison available in this view. Only independent, unrated genuine events qualify.</p>}
    {!!losses.length && <p>Review protected items · {losses.map(id=>"#"+id).join(", ")}</p>}
    {stats.averages && <table className="w-full text-left"><thead><tr><th>Order</th><th>Useful / 5</th><th>Corrections / reviewed</th><th>Model gain · 95% interval</th></tr></thead>
      <tbody>{["standard","simple","learned"].map(key=>{
        const interval=stats.bounds?.[key];
        return <tr key={key}><td>{key==="simple"?"Event type":key}</td><td>{stats.averages[key]?.toFixed(2)??"Unknown"}</td>
          <td>{stats.corrections?.[key]?.reviewed?stats.corrections[key].changed+" / "+stats.corrections[key].reviewed:"Unknown"}</td>
          <td>{interval?.lower!=null?interval.lower.toFixed(2)+" to "+interval.upper?.toFixed(2):"Insufficient days"}</td></tr>;
      })}</tbody></table>}
    <p>Comparison at {stats.cutoff?.slice(0,19)} UTC. Company, type, speed and headline words affect only the proposed order. Priority, holdings and thesis tiers are protected.</p>
    <ul>{report.events.filter(r=>r.proposed_rank!==r.default_rank).slice(0,6).map(r=>
      <li key={r.id}>{r.ticker} · Standard {r.default_rank} · Type {r.type_rank} · Proposed {r.proposed_rank} · {r.effect||"Other items moved"}</li>)}</ul>
    <div className="flex gap-2 flex-wrap">
      <button className={style} disabled={pending||!stats.can_enable||report.personalized} onClick={()=>setOrder("enable")}>Enable learned order</button>
      <button className={style} disabled={pending} onClick={()=>setOrder("standard")}>Restore standard order</button>
      <button className={style} disabled={pending} onClick={()=>setOrder("reset")}>Reset training history</button>
    </div>
    <p>Reset starts a new training window. Earlier decisions remain in the local history.</p>
    {error && <p role="alert">{error}</p>}
  </details>;
}
