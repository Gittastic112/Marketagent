"use client";

import Link from "next/link";
import { useRef, useState, useTransition } from "react";
import { useRouter } from "next/navigation";
import { receiptUrl, receiptHistory, recordEarnings, type EarningsReport, type EarningsHolding, type EarningsDraft } from "@/lib/api/earnings";

const words = (s:string) => s.replaceAll("_"," ");
const time = (s:string|null) => s ? new Date(s).toLocaleString("en-US",{timeZone:"America/New_York",dateStyle:"medium",timeStyle:"short"})+" ET" : "Unavailable";
const usd = (n:number) => n.toLocaleString("en-US",{style:"currency",currency:"USD",maximumFractionDigits:0});
const figures = (values:Record<string,number>) => Object.entries(values).map(([key,n])=>words(key)+" "+usd(n)).join(" · ");
const button = "rounded-md border px-3 py-1.5 text-sm font-medium disabled:opacity-50";
const field = "block rounded-md border bg-background p-2 max-w-full";

function DraftSnapshot({draft: d}: {draft: EarningsDraft}) {
  return <>
    <p>#{d.id} · {time(d.cutoff)} · {words(d.coverage.state)} · {d.coverage.reason}</p>
    <p>{d.unread.join(", ")||"No new periods"} · {words(d.verdict.verdict)} · {d.verdict.reason}</p>
    <p>{d.unresolved.length} unresolved · Expected filing {d.coverage.expected??"unknown"}</p>
    {d.events.map(e=><p key={e.period}>{e.period} · {words(e.status)} · {figures(e.figures)} · Receipts {e.ids.join(", ")}</p>)}
  </>;
}

export function EarningsMonitor({report}:{report:EarningsReport|null}) {
  return <section className="rounded-xl border bg-card p-4 space-y-3" aria-label="Earnings monitor">
    <h2 className="font-semibold text-lg">Earnings monitor</h2>
    {!report ? <p role="alert">Coverage unavailable. Reload to retry.</p> : <>
      <p className="text-sm text-muted-foreground">Held companies · {time(report.as_of)} · {report.scheduled ? "Recurring checks selected for "+report.companies.filter(row=>row.automation.enabled).length+" holdings." : "Manual checks only."} Source summaries and calculations stay separate from reviewed facts.</p>
      {!report.companies.length && <p>No matched company holdings in this view. Check your portfolio links.</p>}
      {report.companies.map(item=><Holding key={item.id} item={item}/>)}
    </>}
  </section>;
}

function Holding({item}:{item:EarningsHolding}) {
  const router=useRouter();
  const [pending,start]=useTransition();
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState("");
  const guard=useRef(false);
  const c=item.coverage, claim=item.claim, rule=claim?.rule, plan=item.automation;
  async function save(action:string, extra:Record<string,unknown>={}) {
    if(guard.current || pending) return;
    guard.current=true; setBusy(true); setNotice("");
    try {
      const res=await recordEarnings(item.id,{action,...extra});
      setNotice(action==="automation" ? "Preferences saved. Refresh status to verify the next check." :
        action==="check" ? "Queued check #"+res.id+". Refresh to see progress." :
        action==="retained" ? "Linked "+res.id+" new stored quarterly reports. Coverage still requires a check." :
        action==="draft" ? "Saved earnings draft #"+res.id+"." : "Recorded. Thesis and model unchanged.");
      start(()=>router.refresh());
    } catch(error) {
      setNotice(error instanceof Error ? error.message : "Request unavailable. Reload before retrying.");
    } finally {guard.current=false;setBusy(false);}
  }
  return <details className="border-t pt-3 text-sm" aria-label={item.ticker+" earnings"}>
    <summary className="cursor-pointer">
      <strong className="inline-block min-w-20">{item.ticker}</strong>
      <span className="badge badge-outline">{words(c.state)}</span>
      <span className="ml-4">{item.unread.length} changed periods · {item.unresolved.length} open sources</span>
      {plan.mode !== "off" && <span className="ml-4 font-medium">{plan.enabled ?
        plan.state === "paused" ? "Checks paused" : plan.state === "retry" ? "Retry planned" : plan.due ? "Check due" : "Recurring checks" :
        "Automatic drafts"}</span>}
      <span className="float-right text-muted-foreground">Last valid check · {time(c.last_valid)}</span>
    </summary>
    <fieldset disabled={busy || pending} className="space-y-4 py-3">
      <div className="flex flex-wrap gap-4">
        {item.holdings.map(h=><Link key={h.id} className="underline" href={"/portfolio/"+h.id}>{h.name}</Link>)}
        <Link className="underline" href={"/companies/"+item.id+"/filings"}>Manual quarterly sources</Link>
        <Link className="underline" href={"/companies/"+item.id+"/thesis"}>Open thesis</Link>
        <Link className="underline" href={"/companies/"+item.id+"/valuation"}>Model inputs</Link>
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div className="space-y-2">
          <h3 className="font-semibold">Coverage</h3>
          <p>{c.sources}</p><p>{c.reason} {c.stale && "No recent valid coverage."}</p>
          <p>Last attempt · {time(c.last_attempt)} {c.run_id && " · Run #"+c.run_id}</p>
          <p>Next permitted check · {time(c.next_check)}</p>
          <div className="flex flex-wrap gap-2">
            <button className={button} disabled={!c.permitted} onClick={()=>save("check")}>{c.retryable?"Retry SEC check":"Queue SEC check"}</button>
            <button className={button} onClick={()=>save("retained")}>Link stored 10-Qs</button>
            <button className={button} onClick={()=>start(()=>router.refresh())}>Refresh status</button>
          </div>
          <form key={"plan-"+plan.version} className="space-y-2 rounded-lg border p-3" onSubmit={e=>{
            e.preventDefault();
            const mode=new FormData(e.currentTarget).get("mode");
            if(mode!==plan.mode) void save("automation",{mode,version:plan.version});
          }}>
            <label className="font-semibold">Earnings automation for {item.ticker}
              <select name="mode" className={field} defaultValue={plan.mode}>
                <option value="off">Off</option>
                <option value="draft">Draft after a manual check</option>
                <option value="check" disabled={!plan.can_enable}>Recurring SEC checks</option>
                <option value="check_and_draft" disabled={!plan.can_enable}>Recurring SEC checks and drafts</option>
              </select>
            </label>
            {plan.enabled && plan.state==="paused" && <p role="alert">Automatic checks paused. Verify the issuer and provider, then run a manual check. Reconfirm if the issuer changed.</p>}
            {plan.enabled && plan.next_at && <p>{plan.retry?"Retry":"Next automatic check"} · {time(plan.next_at)}
              {plan.due && " · due now. Check the source worker if this persists."}</p>}
            {plan.state==="pending" && <p>Check pending. An in-progress request can finish after you turn checks off.</p>}
            {!plan.can_enable && !plan.enabled && <p>Complete one successful manual SEC check for this issuer to unlock recurring checks.</p>}
            <p>While held, check from 7 am ET on supported US trading days when the laptop and worker are running.
              Each check sends the public issuer ID and filing requests to the SEC. One retry after 30 minutes for temporary failures.
              Automatic drafts require a new filing or a change in tracked evidence. A file hash change alone stays in the timeline. Drafts never mark evidence read or change assumptions.</p>
            <button className={button}>Save automation</button>
          </form>
          <form key={item.calendar_version} className="flex items-end gap-2" onSubmit={e=>{
            e.preventDefault();const expected=new FormData(e.currentTarget).get("expected");
            void save("calendar",{expected:expected||null,version:item.calendar_version});
          }}>
            <label>Expected filing · User Assumption<input className={field} name="expected" type="date" defaultValue={c.expected??""}/></label>
            <button className={button}>Save date</button>
          </form>
        </div>
        <div className="space-y-2">
          <h3 className="font-semibold">Since last read · {time(item.last_read)}</h3>
          {item.unread.length ? <p>Updated periods · {item.unread.join(", ")}</p> : <p>No unread mapped periods. {c.reason}</p>}
          <p>Next filing · {c.expected??"Date unknown"} {c.lag_days>0 && " · "+c.lag_days+" days past expectation"}</p>
          <p>Unresolved receipts · {item.unresolved.map(id=>"#"+id).join(", ")||"None recorded"}</p>
          {item.unresolved.length>0 && <p className="text-muted-foreground">See the filing timeline for gaps. A successful check can still leave individual figures unavailable.</p>}
          <div className="flex flex-wrap gap-2">
            <button className={button} disabled={!!item.draft_id} onClick={()=>save("draft",{fingerprint:item.fingerprint})}>{item.draft_id?"Saved draft #"+item.draft_id:"Save earnings draft"}</button>
            <button className={button} onClick={()=>save("read",{fingerprint:item.fingerprint})}>Mark earnings read</button>
          </div>
          <p className="text-muted-foreground">Reading does not approve any source. A check sends only the public issuer identifier and SEC request details.</p>
          <p role="status">{busy||pending?"Updating…":notice}</p>
        </div>
      </div>
      {!!item.drafts?.length && <details><summary className="cursor-pointer font-medium">Saved earnings drafts · {item.drafts.length}</summary>
        {item.drafts.map(d=><div className="my-2 border-l pl-3" key={d.id}>
          <DraftSnapshot draft={d} />
          {!!d.repeats?.length && <details className="my-2">
            <summary className="cursor-pointer">Repeated automatic drafts · {d.repeats.length}</summary>
            <p className="text-muted-foreground">These saved copies used the same tracked filing fields. Their original conflict labels are shown for reference.</p>
            {d.repeats.map(copy=><div className="my-2 border-l pl-3" key={copy.id}><DraftSnapshot draft={copy} /></div>)}
          </details>}
        </div>)}
      </details>}
      {item.events.map(event=><article key={event.period} className="rounded-lg border p-3 space-y-1">
        <h3 className="font-semibold">Quarter ended {event.period} · {words(event.status)} {event.withdrawn && "· Guidance needs review"}</h3>
        <p>Reported GAAP USD · {figures(event.figures)||"No comparable figures"}</p>
        {!!Object.keys(event.changes).length && <p>Amendment change · {figures(event.changes)}</p>}
        <p>Receipts {event.ids.map(id=>"#"+id).join(", ")}</p>
      </article>)}
      <details>
        <summary className="cursor-pointer font-medium">Filing timeline · {item.timeline.length} receipts</summary>
        {!item.timeline.length && <p>Link stored filings or queue a check to add evidence.</p>}
        {item.timeline.slice().reverse().map(r=><article key={r.id} className="py-2 border-b space-y-1">
          <p>#{r.id} · {r.form} · {r.kind} · {r.period||"Period unverified"} · {receiptUrl(r.url) ?
            <a href={r.url} className="underline" target="_blank" rel="noreferrer">{r.part}</a>:"Unsupported source"}</p>
          {r.same_fields_as && <p className="font-medium">Tracked fields match receipt #{r.same_fields_as}. File hash changed.</p>}
          {(r.reprocessed_from || r.reprocessed_by) && <p className="font-medium">{receiptHistory(r)}</p>}
          <p>Filed {r.filed} · Release {r.release||"Unknown"} · Accepted {time(r.accepted)} · Linked {time(r.seen)}{r.run_id && " · Run #"+r.run_id}</p>
          <p>{r.reprocessed_by && "Original issue · "}{r.issue||figures(r.figures)||"Reference only"} {r.missing && " · Missing "+r.missing.map(words).join(", ")}</p>
          <p className="text-xs break-all text-muted-foreground">{r.accession} · SHA-256 {r.digest}</p>
        </article>)}
      </details>
      <div className="border-t pt-3 space-y-1">
        <h3 className="font-semibold">Claim test · {words(item.verdict.verdict)}</h3>
        <p>{item.verdict.reason} {item.verdict.driver && "Related model input · "+item.verdict.driver}</p>
        {item.verdict.passages.map(p=><p key={p.period}>{p.period} · {p.side} · {usd(p.actual)} · Receipts {p.ids.join(", ")}</p>)}
        {claim && <p>Last decision · {claim.action} · {claim.reason}</p>}
      </div>
      <details>
        <summary className="cursor-pointer font-medium">Review claim · {item.history.length} versions</summary>
        <form key={item.version} className="flex flex-wrap items-end gap-3 py-3" onSubmit={e=>{
          e.preventDefault();
          const form=new FormData(e.currentTarget);
          const action=(e.nativeEvent as SubmitEvent).submitter?.getAttribute("value")||"revise";
          void save(action,{version:item.version,reason:form.get("reason"),rule:action==="revise"?{
            metric:form.get("metric"),threshold:Number(form.get("threshold")),window:Number(form.get("window")),
            expires:form.get("expires"),direction:form.get("direction"),requirement:form.get("requirement")
          }:undefined});
        }}>
          <label>GAAP metric<select name="metric" className={field} defaultValue={rule?.metric}>
            {["revenue","cost","gross_profit","net_income"].map(m=><option key={m} value={m}>{words(m)}</option>)}
          </select></label>
          <label>Threshold rule<select name="direction" className={field} defaultValue={rule?.direction}>
            <option value="at_least">At least</option><option value="at_most">At most</option></select></label>
          <label>USD<input className={field} name="threshold" type="number" required defaultValue={rule?.threshold}/></label>
          <label>Quarters<select className={field} name="window" defaultValue={rule?.window??2}>
            <option value="2">Two consecutive</option><option value="1">One</option></select></label>
          <label>Required source<select name="requirement" defaultValue={rule?.requirement} className={field}>
            <option value="formal">Formal filing</option><option value="release_or_formal">Release or filing</option></select></label>
          <label>Expiry<input className={field} name="expires" type="date" required defaultValue={rule?.expires}/></label>
          <label>Reason<input className={field} name="reason" required maxLength={300}/></label>
          <button className={button} value="revise">{claim?"Revise claim":"Create claim"}</button>
          {claim && claim.action!=="retire" && <><button className={button} value="retain">Keep existing rule</button>
            <button className={button} value="retire">Retire claim</button></>}
        </form>
        {item.history.map((h,i)=><p key={i}>{time(h.created_at)} · {h.action} · {words(h.rule.metric)} {words(h.rule.direction)} {usd(h.rule.threshold)} · {h.reason}</p>)}
      </details>
    </fieldset>
  </details>;
}
